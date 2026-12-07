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


def test_expired_signup_link_can_be_resent(app, monkeypatch):
    """Lien de confirmation expiré ou jamais reçu : un nouveau lien part à l'adresse de la demande."""
    from datetime import timedelta
    from yshops.models import SignupRequest
    from yshops.utils import utcnow
    sent = []
    monkeypatch.setattr("yshops.services.auth.mailer.send_email",
                        lambda to, subject, tpl, **ctx: sent.append((to, ctx.get("link"))))
    client = app.test_client()
    with app.test_request_context("/"):
        req, raw = auth_service.request_signup("lent@example.com", "lent", "merchant", "http://test")
    req.expires_at = utcnow() - timedelta(hours=1)
    Session.commit()
    page = client.get(f"/inscription/confirmation/{raw}")
    assert page.status_code == 400 and b"nouveau-lien" in page.data
    assert client.post(f"/inscription/confirmation/{raw}/nouveau-lien").status_code in (302, 303)
    assert sent[-1][0] == "lent@example.com"
    new = sent[-1][1].rsplit("/", 1)[-1]
    assert client.get(f"/inscription/confirmation/{new}").status_code == 200
    n = len(sent)
    client.post("/inscription/renvoyer", data={"email": "lent@example.com"})
    assert len(sent) == n  # moins de 2 minutes : pas de rafale
    assert client.get("/inscription/renvoyer").status_code == 200


def test_structured_purchase_invoice_and_fifo_lots(app, make_user, make_shop, monkeypatch):
    """Facture vide → fournisseur, produit (cartons de 24, prix d'achat et de vente), pièce → enregistrement ;
    deux achats à prix différents : le plus ancien lot est vendu d'abord, puis son prix laisse place au suivant."""
    import io
    from yshops.models import Purchase, StockLot
    from yshops.services import accounting
    monkeypatch.setattr("yshops.services.packages.has_local_management", lambda uid: True)
    u = make_user()
    shop = make_shop(u, "Boutique Achats")
    p = products.create(shop, u, {"name": "Pot de miel", "price": 0, "stock_quantity": 0, "track_stock": "1",
                                  "description": "Miel de Casamance en pot de verre."})
    Session.commit()
    client = app.test_client()
    login(client, u)
    r = client.post(f"/dashboard/boutiques/{shop.id}/achats", data={"form": "new"})
    assert r.status_code in (302, 303)
    inv = Session.query(Purchase).filter_by(shop_id=shop.id, status="draft").one()
    page = client.get(r.headers["Location"]).get_data(as_text=True)
    assert "Ajouter fournisseur" in page and "Ajouter produit" in page
    base = f"/dashboard/boutiques/{shop.id}/achats/{inv.id}"
    client.post(base, data={"action": "supplier", "name": "Coopérative du miel"})
    client.post(base, data={"action": "line", "product_id": p.id, "purchase_unit": "Carton", "pack_count": "2",
                            "qty_per_unit": "24", "sale_unit": "pot", "price_per_unit": "24000", "sale_price": "1500"})
    client.post(base, data={"action": "document", "document": (io.BytesIO(b"%PDF-1.4 facture"), "facture.pdf")},
                content_type="multipart/form-data")
    client.post(base, data={"action": "validate", "amount_paid": "30000", "method": "cash"})
    Session.expire_all()
    assert inv.status == "validated" and inv.supplier and inv.invoice_files and inv.event_id
    assert p.stock_quantity == 48 and p.price == 1500 and p.sale_unit == "pot" and p.cost_price == 1000
    # Deuxième facture, prix différents : le lot est gardé à part.
    inv2 = accounting.new_invoice(shop, u)
    accounting.invoice_supplier(shop, inv2, {"supplier_id": inv.supplier_id})
    accounting.invoice_add_line(shop, inv2, {"product_id": p.id, "purchase_unit": "Carton", "pack_count": "1",
                                             "qty_per_unit": "24", "sale_unit": "pot", "price_per_unit": "28800",
                                             "sale_price": "1800"})
    accounting.invoice_validate(shop, u, inv2, "", "cash")
    Session.commit()
    assert p.price == 1500  # le stock le plus ancien se vend d'abord
    sale, _ = accounting.record_sale(shop, u, "owner", [{"product_id": p.id, "quantity": 50}], "cash")
    assert sale.subtotal == 48 * 1500 + 2 * 1800
    assert p.price == 1800 and p.cost_price == 1200  # 1er lot épuisé : prix du lot suivant
    assert [l.remaining for l in Session.query(StockLot).filter_by(product_id=p.id).order_by(StockLot.received_at)] == [0, 22]
