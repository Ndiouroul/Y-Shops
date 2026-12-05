"""Parcours complets via HTTP."""
import json

from conftest import login
from yshops import create_app
from yshops.db import Session
from yshops.models import Order, Sale, Subscription, User
from yshops.services import auth as auth_service
from yshops.services import packages, products


def test_signup_flow(app):
    client = app.test_client()
    r = client.post("/inscription", data={"email": "nouveau@example.com", "pseudo": "nouveau", "account_type": "merchant"})
    assert r.status_code == 200 and "nouveau@example.com".encode() in r.data
    with app.test_request_context("/"):
        _, raw = auth_service.request_signup("autre@example.com", "autre", "merchant", "http://test")
    Session.commit()
    r = client.post(f"/inscription/confirmation/{raw}", data={"first_name": "Fatou", "last_name": "Sall",
                    "phone": "+221771112233", "password": "Motdepasse1", "password2": "Motdepasse1"})
    assert r.status_code in (302, 303)
    assert Session.query(User).filter_by(pseudo="autre").one().email_verified_at
    # Le lien n'est utilisable qu'une fois
    assert client.get(f"/inscription/confirmation/{raw}").status_code == 400


def test_login_rate_limited(app, make_user):
    u = make_user()
    client = app.test_client()
    codes = [client.post("/connexion", data={"identifier": u.pseudo, "password": "mauvais"}).status_code for _ in range(15)]
    assert codes[-1] == 429 or any(c == 429 for c in codes)


def test_order_and_pos_and_subscription(app, make_user, make_shop):
    u = make_user()
    shop = make_shop(u, "Boutique Parcours")
    p = products.create(shop, u, {"name": "Sac en wax", "price": 5000, "stock_quantity": 5, "track_stock": "1",
                                  "description": "Sac cousu main en tissu wax, doublé et solide."})
    p.images = ["x.png"]
    assert products.publish(shop, u, p)[0]
    Session.commit()

    visitor = app.test_client()
    r = visitor.post(f"/boutique/{shop.slug}/commander", data={"product_id": p.id, "quantity": 2,
                     "customer_name": "Moussa", "customer_phone": "+221770001122", "accept_policies": "1"})
    assert r.status_code == 200
    assert Session.query(Order).filter_by(shop_id=shop.id).count() == 1

    client = app.test_client()
    login(client, u)
    # Caisse refusée sans gestion locale
    items = json.dumps([{"product_id": p.id, "quantity": 1}])
    r = client.post(f"/dashboard/boutiques/{shop.id}/caisse", data={"items": items, "payment_method": "cash"})
    assert Session.query(Sale).count() == 0

    # Souscription gestion locale via le paiement simulé
    r = client.post("/dashboard/abonnements/souscrire", data={"kind": "local"})
    assert r.status_code in (302, 303)
    ref = r.headers["Location"].rstrip("/").split("/")[-2]
    loc = r.headers["Location"]
    r = client.post(f"/dashboard/paiement/{ref}/simuler", data={"outcome": "success", "method": "Wave (simulé)"})
    assert r.status_code in (302, 303), (loc, r.data[:400])
    assert packages.has_local_management(u.id)

    r = client.post(f"/dashboard/boutiques/{shop.id}/caisse",
                    data={"items": items, "payment_method": "cash", "idempotency_key": "pos-1"})
    client.post(f"/dashboard/boutiques/{shop.id}/caisse",
                data={"items": items, "payment_method": "cash", "idempotency_key": "pos-1"})
    assert Session.query(Sale).count() == 1


def test_other_user_cannot_pay_foreign_payment(app, make_user):
    a, b = make_user(), make_user()
    ca, cb = app.test_client(), app.test_client()
    login(ca, a)
    login(cb, b)
    r = ca.post("/dashboard/abonnements/souscrire", data={"kind": "online", "tier": 2})
    ref = r.headers["Location"].rstrip("/").split("/")[-2]
    r = cb.post(f"/dashboard/paiement/{ref}/simuler", data={"outcome": "success"})
    assert r.status_code in (302, 403, 404)
    assert cb.get(f"/dashboard/paiement/{ref}/simuler").status_code == 404
    assert not Session.query(Subscription).filter_by(user_id=a.id, status="active").count()


def test_csrf_enforced_when_enabled(tmp_path, make_user):
    app = create_app(TESTING=True, SECRET_KEY="c" * 40, STORAGE_PATH=str(tmp_path / "c"),
                     DATABASE_URL=f"sqlite:///{tmp_path}/c.sqlite3", SEED_DEMO=False, ADMIN_USER="")
    r = app.test_client().post("/connexion", data={"identifier": "x", "password": "y"})
    assert r.status_code in (302, 400)
    assert b"csrf" in r.data.lower() or r.status_code == 302
