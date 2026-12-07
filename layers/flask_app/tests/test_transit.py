"""Livraisons Y-Shops obligatoirement confiées à Y-Transit (commune du référentiel national + adresse complète)."""
import hashlib
import hmac
import json
import time

import pytest

from conftest import login
from yshops.db import Session
from yshops.models import Order, TransitMission
from yshops.services import orders, products, transit
from yshops.utils import DomainError


def _product(shop, u):
    p = products.create(shop, u, {"name": "Sac en wax", "price": 5000, "stock_quantity": 5, "track_stock": "1",
                                  "description": "Sac cousu main en tissu wax, doublé et solide."})
    p.images = ["x.png"]
    assert products.publish(shop, u, p)[0]
    Session.commit()
    return p


def _form(p, **extra):
    data = {"product_id": p.id, "quantity": 1, "customer_name": "Awa", "customer_phone": "+221770001122",
            "accept_policies": "1", "delivery_mode": "delivery"}
    data.update(extra)
    return data


def test_shop_location_required(app, make_user):
    from yshops.services import shops
    u = make_user()
    with pytest.raises(DomainError):
        shops.create_shop(u, {"name": "Sans commune", "kind": "boutique", "description": "Une boutique sans lieu.",
                              "address": "Rue 1, Médina"}, {}, "http://test")
    with pytest.raises(DomainError):  # commune incohérente avec le département
        shops.create_shop(u, {"name": "Incohérente", "kind": "boutique", "description": "Une boutique mal placée.",
                              "region": "Dakar", "department": "Pikine", "commune_code": "DAK-MEDINA",
                              "address": "Rue 1, Médina"}, {}, "http://test")


def test_delivery_through_ytransit(app, make_user, make_shop, monkeypatch):
    u = make_user()
    shop = make_shop(u)
    p = _product(shop, u)
    with app.test_request_context("/"):
        with pytest.raises(DomainError):  # Y-Transit non raccordé : pas de livraison
            orders.place(shop, _form(p, region="Dakar", department="Pikine", commune_code="PIK-MBAO",
                                            address="Cité Mbao, villa 12"))
    app.config.update(YTRANSIT_URL="http://transit.test", YTRANSIT_API_KEY="k", YTRANSIT_WEBHOOK_SECRET="s" * 32)
    calls = []

    def fake(method, path, payload=None, idempotency_key=None):
        calls.append((method, path, payload, idempotency_key))
        return {"id": "dlv_1", "number": "YT-1", "status": "requested", "pickup_code": "1234", "fee": "1500"}
    monkeypatch.setattr(transit, "_call", fake)
    with app.test_request_context("/"):
        with pytest.raises(DomainError):  # adresse incomplète
            orders.place(shop, _form(p, region="Dakar", department="Pikine", commune_code="PIK-MBAO",
                                            address="Mbao"))
        order = orders.place(shop, _form(p, region="Dakar", department="Pikine", commune_code="PIK-MBAO",
                                                address="Cité Mbao, villa 12"))
        Session.commit()
        orders.update_status(shop, u, "owner", order, "confirm")
        Session.commit()
    m = Session.query(TransitMission).one()
    assert m.external_id == "dlv_1" and m.pickup_code == "1234" and str(m.fee) == "1500.00"
    payload = calls[-1][2]
    assert payload["pickup"]["commune_code"] == "DAK-MEDINA" and payload["dropoff"]["commune_code"] == "PIK-MBAO"
    assert "lat" not in payload["dropoff"] and calls[-1][3] == f"yshops-{order.id}"
    # Webhook signé : livraison effectuée, doublon ignoré, mauvaise signature refusée.
    client = app.test_client()
    body = json.dumps({"id": "evt_1", "type": "delivery.completed",
                       "data": {"delivery": {"id": "dlv_1", "status": "delivered"}}}).encode()
    ts = int(time.time())
    sig = hmac.new(b"s" * 32, f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    r = client.post("/api/v1/webhooks/ytransit", data=body, headers={"X-YTransit-Signature": f"t={ts},v1={sig}"})
    assert r.status_code == 200 and r.get_json()["data"]["result"] == "applied"
    r = client.post("/api/v1/webhooks/ytransit", data=body, headers={"X-YTransit-Signature": f"t={ts},v1={sig}"})
    assert r.get_json()["data"]["result"] == "duplicate"
    assert client.post("/api/v1/webhooks/ytransit", data=body,
                       headers={"X-YTransit-Signature": f"t={ts},v1=0"}).status_code == 403
    Session.expire_all()
    assert Session.query(TransitMission).one().status == "delivered"
    login(client, u)
    assert client.get(f"/dashboard/boutiques/{shop.id}/commandes").status_code == 200
    assert Session.get(Order, order.id).commune_code == "PIK-MBAO"
