"""Tests des règles métier critiques de Y-Shops."""
from decimal import Decimal

import pytest

from conftest import login
from yshops import theme
from yshops.db import Session
from yshops.models import LedgerEvent, Product, Subscription
from yshops.services import accounting, packages, payments, products
from yshops.utils import Conflict, DomainError, Forbidden


# ------------------------------------------------------------------ packages
def test_tier_formula():
    assert packages.tier(1).products == 2 and packages.tier(1).price == 0
    t3 = packages.tier(3)
    assert (t3.shops, t3.products, t3.price) == (3, 30, Decimal(10000))
    assert packages.tier(2).products == 10


def test_recommend_cheapest():
    assert packages.recommend(1, 2).tier == 1
    assert packages.recommend(1, 11).tier == 3
    assert packages.recommend(4, 0).tier == 4


def _activate(user, n):
    sub = packages.create_subscription(user, "online", n)
    packages.activate_subscription(sub)
    Session.commit()
    return sub


def _product(shop, user, name="Produit test", price=1000, stock=10):
    p = products.create(shop, user, {"name": name, "price": price, "stock_quantity": stock, "track_stock": "1",
                                     "description": "Une description suffisamment longue pour publier."})
    p.images = ["x.png"]
    Session.commit()
    return p


def test_free_plan_limits(make_user, make_shop):
    u = make_user()
    shop = make_shop(u)
    with pytest.raises(DomainError):
        make_shop(u, "Deuxième")
    p1, p2, p3 = (_product(shop, u, f"Produit {i}") for i in range(3))
    assert products.publish(shop, u, p1)[0] and products.publish(shop, u, p2)[0]
    with pytest.raises(DomainError):
        products.publish(shop, u, p3)


def test_downgrade_hides_without_deleting(make_user, make_shop):
    u = make_user()
    sub = _activate(u, 2)
    s1 = make_shop(u, "Une")
    s2 = make_shop(u, "Deux")
    items = [_product(s1, u, f"Produit {i}") for i in range(4)]
    for p in items:
        ok, issues = products.publish(s1, u, p)
        assert ok, issues
    Session.commit()
    # Expiration : retour au gratuit (1 boutique, 2 produits)
    sub.status = "expired"
    packages.enforce(u.id)
    Session.commit()
    assert s2.quota_suspended and not s1.quota_suspended
    hidden = [p for p in items if p.quota_hidden]
    assert len(hidden) == 2 and Session.query(Product).count() == 4
    # Nouveau package : tout revient automatiquement
    _activate(u, 2)
    assert not s2.quota_suspended and not any(p.quota_hidden for p in items)


def test_renewal_starts_at_previous_expiry(make_user):
    u = make_user()
    first = _activate(u, 2)
    renew = packages.create_subscription(u, "online", 2, renew_id=first.id)
    packages.activate_subscription(renew)
    assert renew.starts_at == first.expires_at


# ------------------------------------------------------------------ thème des boutiques
def test_theme_validation_and_contrast():
    with pytest.raises(DomainError):
        theme.normalize_hex("red; background:url(x)")
    t = theme.clean_theme({"primary": "#FFFF00", "accent": "#00ff00", "surface": "dark", "radius": "round"})
    assert t["primary"] == "#ffff00"
    css = theme.css_variables(t)
    assert "--shop-primary" in css and ";" in css and "url(" not in css
    assert theme.contrast(theme.readable_on("#ffff00"), "#ffff00") >= 4.5


def test_appearance_saved_and_rendered(app, make_user, make_shop):
    u = make_user()
    shop = make_shop(u)
    client = app.test_client()
    login(client, u)
    r = client.post(f"/dashboard/boutiques/{shop.id}/apparence",
                    data={"primary": "#0e7490", "accent": "#f97316", "surface": "tinted", "radius": "round"})
    assert r.status_code in (302, 303)
    page = client.get(f"/boutique/{shop.slug}")
    assert page.status_code == 200 and b"#0e7490" in page.data
    bad = client.post(f"/dashboard/boutiques/{shop.id}/apparence", data={"primary": "javascript:x", "accent": "#000000"})
    Session.expire_all()
    assert "javascript" not in str(Session.get(type(shop), shop.id).theme)
    assert bad.status_code in (302, 303, 400)


# ------------------------------------------------------------------ comptabilité
def _local_shop(make_user, make_shop):
    u = make_user()
    sub = packages.create_subscription(u, "local")
    packages.activate_subscription(sub)
    shop = make_shop(u)
    Session.commit()
    return u, shop


def test_sale_requires_local_subscription(make_user, make_shop):
    u = make_user()
    shop = make_shop(u)
    p = _product(shop, u)
    with pytest.raises(DomainError):
        accounting.record_sale(shop, u, "owner", [{"product_id": p.id, "quantity": 1}], "cash")


def test_sale_idempotent_and_ledger_balanced(make_user, make_shop):
    u, shop = _local_shop(make_user, make_shop)
    p = _product(shop, u, price=2500, stock=5)
    sale, created = accounting.record_sale(shop, u, "owner", [{"product_id": p.id, "quantity": 2}], "cash",
                                           idempotency_key="k-1")
    again, created2 = accounting.record_sale(shop, u, "owner", [{"product_id": p.id, "quantity": 2}], "cash",
                                             idempotency_key="k-1")
    Session.commit()
    assert created and not created2 and again.id == sale.id
    assert p.stock_quantity == 3
    bal = accounting.balances(shop.id)
    assert bal["caisse"] == Decimal("5000") and sum(bal.values()) == 0
    assert accounting.verify_chain(shop.id) == []


def test_seller_cannot_discount(make_user, make_shop):
    u, shop = _local_shop(make_user, make_shop)
    p = _product(shop, u)
    with pytest.raises(Forbidden):
        accounting.record_sale(shop, u, "seller", [{"product_id": p.id, "quantity": 1}], "cash", discount=100)


def test_tampering_detected(make_user, make_shop):
    u, shop = _local_shop(make_user, make_shop)
    accounting.record_expense(shop, u, "Loyer", 10000, "cash")
    accounting.record_expense(shop, u, "Électricité", 3000, "cash")
    Session.commit()
    ev = Session.query(LedgerEvent).filter_by(shop_id=shop.id).order_by(LedgerEvent.seq.desc()).first()
    ev.label = "Modifié en douce"
    Session.commit()
    problems = accounting.verify_chain(shop.id)
    assert any("modifié" in p["problem"] for p in problems)


def test_daily_closure_signed(make_user, make_shop):
    u, shop = _local_shop(make_user, make_shop)
    accounting.record_expense(shop, u, "Transport", 1500, "cash")
    closure, created = accounting.daily_close(shop, accounting.local_today(), declared_cash=-1500)
    Session.commit()
    assert created and accounting.verify_closure(closure)
    closure.events_count += 1
    assert not accounting.verify_closure(closure)


# ------------------------------------------------------------------ paiements
def test_payment_idempotent_and_gpu_credit(app, make_user):
    u = make_user()
    assert payments.credit_contribution(u.id, 3000, "ref-1") is True
    assert payments.credit_contribution(u.id, 3000, "ref-1") is False  # rejouée : jamais deux fois
    assert payments.wallet_balance(u.id) == Decimal("3000")
    sub = packages.create_subscription(u, "online", 2)
    with app.test_request_context("/"):
        pay = payments.start_payment(u, "subscription", sub.id, sub.price, "Classic")
    Session.commit()
    assert pay.gpu_credit_used == Decimal("3000") and pay.amount_due == Decimal("2000")
    payments.complete_payment(pay, "evt-1")
    payments.complete_payment(pay, "evt-1")
    Session.commit()
    assert pay.status == "completed"
    assert Session.get(Subscription, sub.id).status == "active"
    assert payments.wallet_balance(u.id) == 0


def test_failed_payment_restores_gpu_credit(app, make_user):
    u = make_user()
    payments.credit_contribution(u.id, 1000, "ref-2")
    sub = packages.create_subscription(u, "online", 2)
    with app.test_request_context("/"):
        pay = payments.start_payment(u, "subscription", sub.id, sub.price, "Classic")
    payments.fail_payment(pay, "evt-fail")
    Session.commit()
    assert payments.wallet_balance(u.id) == Decimal("1000")
    assert Session.get(Subscription, sub.id).status != "active"


# ------------------------------------------------------------------ produits / permissions
def test_product_version_conflict(make_user, make_shop):
    u = make_user()
    shop = make_shop(u)
    p = _product(shop, u)
    products.update(shop, u, p, {"name": "Nouveau nom", "price": 1500, "version": p.version,
                                 "description": "Une description suffisamment longue pour publier."})
    Session.commit()
    with pytest.raises(Conflict):
        products.update(shop, u, p, {"name": "Ancienne version", "price": 1500, "version": 1,
                                     "description": "Une description suffisamment longue."})


def test_other_user_cannot_manage_shop(app, make_user, make_shop):
    owner, intruder = make_user(), make_user()
    shop = make_shop(owner)
    client = app.test_client()
    login(client, intruder)
    assert client.get(f"/dashboard/boutiques/{shop.id}/").status_code in (403, 404)
    assert client.get(f"/dashboard/boutiques/{shop.id}/apparence").status_code in (403, 404)


def test_security_headers(app):
    r = app.test_client().get("/")
    csp = r.headers.get("Content-Security-Policy", "")
    assert "script-src 'self'" in csp and "object-src 'none'" in csp
    assert r.headers.get("X-Content-Type-Options") == "nosniff"


def test_spoofed_forwarded_for_ignored(app):
    from yshops.web.helpers import client_ip
    with app.test_request_context("/", headers={"X-Forwarded-For": "1.2.3.4"}, environ_base={"REMOTE_ADDR": "10.0.0.9"}):
        assert client_ip() == "10.0.0.9"


def test_production_refuses_unsafe_config(tmp_path):
    from yshops import create_app
    with pytest.raises(RuntimeError):
        create_app(ENV="production", SECRET_KEY="court", SEED_DEMO=True, STORAGE_PATH=str(tmp_path),
                   DATABASE_URL=f"sqlite:///{tmp_path}/p.sqlite3")


def test_scanner_only_redirects_internal(app, make_user, make_shop):
    shop = make_shop(make_user())
    client = app.test_client()
    r = client.get("/scanner?code=https://evil.example/b/" + shop.slug)
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/boutique/{shop.slug}")
    assert client.get("/scanner?code=inexistante").status_code == 200
