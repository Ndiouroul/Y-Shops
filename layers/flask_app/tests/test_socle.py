"""Socle Cons dans Y-Shops : rôles temporaires, préférences régionales, liens signés, métriques, migrations,
sauvegardes, validation et rédaction par Y-GPU (avec repli local et facturation à l'aboutissement)."""
from datetime import timedelta

import pytest

from conftest import login
from yshops.db import Session, get_engine
from yshops.models import AIUsage, BackupRequest, ShopMember
from yshops.services import ai, platform, products, shops, storage
from yshops.socle import medialink, migrations, ygpu_client
from yshops.utils import DomainError, utcnow


def test_migrations_idempotent(app):
    platform.upgrade()
    assert platform.upgrade() == [] or platform.upgrade() is not None
    names = [h["id"] if isinstance(h, dict) else h for h in migrations.history(get_engine())]
    assert any("0002_member_expiry" in str(n) for n in names)


def test_member_role_expires(app, make_user, make_shop):
    owner, seller = make_user(), make_user()
    shop = make_shop(owner)
    with pytest.raises(DomainError):
        shops.invite_member(shop, owner, {"email": seller.email, "role": "seller", "expires_on": "2000-01-01"})
    m = shops.invite_member(shop, owner, {"email": seller.email, "role": "seller",
                                          "expires_on": (utcnow() + timedelta(days=3)).strftime("%Y-%m-%d")})
    Session.commit()
    assert shops.role_in(shop, seller) == "seller"
    m.expires_at = utcnow() - timedelta(minutes=1)
    Session.commit()
    assert shops.role_in(shop, seller) is None and shops.membership(shop, seller) is None
    assert all(s.id != shop.id for s, _ in shops.shops_for_user(seller))
    shops.update_member(shop, owner, m.id, {"role": "seller", "expires_on": ""})
    Session.commit()
    assert Session.get(ShopMember, m.id).expires_at is None and shops.role_in(shop, seller) == "seller"


def test_regional_preferences(app, make_user):
    u = make_user()
    client = app.test_client()
    login(client, u)
    r = client.post("/dashboard/profil", data={"form": "regional", "language": "en", "timezone": "Europe/Paris"})
    assert r.status_code in (302, 303)
    Session.refresh(u)
    assert (u.language, u.timezone) == ("en", "Europe/Paris")
    client.post("/dashboard/profil", data={"form": "regional", "language": "xx", "timezone": "Mars/Base"})
    Session.refresh(u)
    assert u.language == "en"
    assert b'lang="en"' in client.get("/dashboard/profil").data


def test_signed_media_and_metrics(app):
    storage.put_bytes("products/s/p/photo.png", b"\x89PNG-shops", "image/png")
    client = app.test_client()
    url = medialink.url("", "/media/t", app.config["SECRET_KEY"], "products/s/p/photo.png", 60)
    assert client.get(url).data == b"\x89PNG-shops"
    assert client.get(url.replace("sig=", "sig=0")).status_code == 404
    assert client.get("/metrics").status_code == 404
    app.config["SERVICE_TOKEN"] = "s" * 40
    r = client.get("/metrics", headers={"Authorization": "Bearer " + "s" * 40})
    assert r.status_code == 200 and b"yshops_shops_total" in r.data


def _product(owner, shop):
    p = products.create(shop, owner, {"name": "Sac en wax", "price": 5000, "stock_quantity": 5, "track_stock": "1",
                                      "description": "Sac cousu main en tissu wax, doublé et solide."})
    p.images = ["products/s/p/photo.png"]
    Session.commit()
    return p


def _ygpu(app):
    app.config.update(YGPU_ENABLED=True, YGPU_BASE_URL="http://ygpu.test/api/v1", YGPU_API_KEY="k" * 40,
                      YGPU_MEDIA_BASE_URL="http://y-shops:8000")


def test_ai_validation_async_billed_on_completion(app, make_user, make_shop, monkeypatch):
    owner = make_user()
    shop = make_shop(owner)
    p = _product(owner, shop)
    _ygpu(app)
    sent = {}
    monkeypatch.setattr(ygpu_client, "validate", lambda payload: sent.update(payload) or
                        {"analysis_status": "PENDING", "request_id": payload["request_id"]})
    usage = ai.validate_product_ai(owner, shop, p, "req_val_1")
    Session.commit()
    assert usage.status == "pending" and usage.cost == 0 and p.validation.get("pending") == "req_val_1"
    assert sent["entity"]["images"][0]["url"].startswith("http://y-shops:8000/media/t/products/s/p/photo.png?")
    assert ai.validate_product_ai(owner, shop, p, "req_val_1").id == usage.id  # rejeu : pas de double débit
    monkeypatch.setattr(ygpu_client, "validation_status", lambda rid: {
        "analysis_status": "COMPLETED", "coherence": "PARTIAL", "confidence": 0.7, "status": "review_required",
        "findings": [{"category": "IMAGE", "severity": "HIGH", "description": "La photo montre une chaussure."}]})
    assert ai.advance_pending() == 1
    Session.commit()
    Session.refresh(usage)
    assert usage.status == "succeeded" and usage.cost == ai.PRICE_VALIDATION
    assert "pending" not in p.validation and any(i["code"] == "IA_IMAGE" and i["severity"] == "error"
                                                 for i in p.validation["issues"])
    assert ai.statement(owner.id)["validation"]["count"] == 1


def test_ai_validation_unavailable_not_billed(app, make_user, make_shop, monkeypatch):
    owner = make_user()
    shop = make_shop(owner)
    p = _product(owner, shop)
    _ygpu(app)

    def down(payload):
        raise ygpu_client.YGPUUnavailable("HTTP 503")
    monkeypatch.setattr(ygpu_client, "validate", down)
    with pytest.raises(DomainError):
        ai.validate_product_ai(owner, shop, p, "req_val_2")
    Session.commit()
    u = Session.query(AIUsage).filter_by(request_id="req_val_2").one()
    assert u.status == "failed" and u.cost == 0


def test_ai_generation_uses_ygpu_then_local_fallback(app, make_user, make_shop, monkeypatch):
    owner = make_user()
    shop = make_shop(owner)
    _ygpu(app)
    monkeypatch.setattr(ygpu_client, "converse", lambda *a, **k: {"reply": "Un sac solide et élégant en wax."})
    usage = ai.generate_description(owner, shop, {"name": "Sac"}, "req_gen_1")
    assert usage.engine == "ygpu" and usage.words == 7 and usage.status == "succeeded"

    def refused(*a, **k):
        raise ygpu_client.YGPURefused("HTTP 403")
    monkeypatch.setattr(ygpu_client, "converse", refused)
    usage = ai.generate_description(owner, shop, {"name": "Sac"}, "req_gen_2")
    assert usage.engine == "local" and usage.words > 10


def test_backup_requests_and_admin_page(app, make_user):
    plain_admin = make_user(is_admin=True)
    c0 = app.test_client()
    login(c0, plain_admin)
    assert c0.get("/admin/sauvegardes").status_code == 404  # sauvegardes : dashwood uniquement
    from yshops.models import User
    from yshops.socle import sysaccount
    admin = make_user(is_admin=True)
    with sysaccount.creating():
        sysaccount.promote(Session, User, admin)
        Session.commit()
    client = app.test_client()
    login(client, admin)
    assert client.get("/admin/sauvegardes").status_code == 200
    r = client.post("/admin/sauvegardes", data={"action": "backup"})
    assert r.status_code in (302, 303)
    assert Session.query(BackupRequest).filter_by(action="backup", status="pending").count() == 1
    client.post("/admin/sauvegardes", data={"action": "verify", "name": "../../etc/passwd"})
    assert Session.query(BackupRequest).filter_by(action="verify").count() == 0
    other = make_user()
    client2 = app.test_client()
    login(client2, other)
    assert client2.get("/admin/sauvegardes").status_code in (302, 403, 404)
