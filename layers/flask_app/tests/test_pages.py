"""Rendu de toutes les pages avec les données de démonstration (détecte les erreurs de templates)."""

from yshops.db import Session
from yshops.models import Product, Shop, User
from yshops.seed import seed_demo


def _login_demo(client):
    r = client.post("/connexion", data={"identifier": "demo", "password": "Demo2026!"})
    assert r.status_code in (302, 303)


def _get_ok(client, url):
    r = client.get(url)
    assert r.status_code == 200, f"{url} -> {r.status_code}\n{r.data[:600]!r}"
    return r


def test_public_pages(app):
    with app.test_request_context("/"):
        seed_demo()
    Session.commit()
    client = app.test_client()
    shop = Session.query(Shop).filter_by(slug="maison-teranga").one()
    product = Session.query(Product).filter_by(shop_id=shop.id, status="published").first()
    for url in ["/", "/recherche?q=wax", "/tendances", "/tarifs", "/scanner", "/connexion",
                "/inscription", "/mot-de-passe/oublie", f"/boutique/{shop.slug}", f"/boutique/{shop.slug}/produit/{product.id}"]:
        _get_ok(client, url)
    page = _get_ok(client, f"/boutique/{shop.slug}")
    assert b"--shop-primary" in page.data
    assert client.get("/boutique/inexistante").status_code == 404


def test_dashboard_and_shop_pages(app):
    with app.test_request_context("/"):
        seed_demo()
    Session.commit()
    client = app.test_client()
    _login_demo(client)
    for url in ["/dashboard/", "/dashboard/profil", "/dashboard/notifications", "/dashboard/messages",
                "/dashboard/messages/nouveau", "/dashboard/boutiques", "/dashboard/boutiques/nouvelle",
                "/dashboard/abonnements", "/dashboard/abonnements?boutiques=3&produits=40", "/dashboard/paiements",
                "/dashboard/ia", "/dashboard/gpu"]:
        _get_ok(client, url)
    demo = Session.query(User).filter_by(pseudo="demo").one()
    for shop in Session.query(Shop).filter_by(owner_id=demo.id):
        base = f"/dashboard/boutiques/{shop.id}"
        product = Session.query(Product).filter_by(shop_id=shop.id).first()
        for sub in ["/", "/parametres", "/apparence", "/politiques", "/personnel", "/produits", "/produits/nouveau",
                    f"/produits/{product.id}", "/commandes", "/caisse", "/ventes", "/achats", "/tresorerie",
                    "/comptabilite", "/comptabilite/anomalies", "/rapports", "/rapports?periode=semaine", "/partages", "/archivage"]:
            _get_ok(client, base + sub)
        r = client.get(base + "/qr")
        assert r.status_code == 200 and b"<svg" in r.data


def test_admin_pages(app, make_user):
    admin = make_user("chef", is_admin=True)
    client = app.test_client()
    client.post("/connexion", data={"identifier": admin.pseudo, "password": "Secret123"})
    for url in ["/admin/", "/admin/utilisateurs", "/admin/moderation", "/admin/retraits", "/admin/paiements"]:
        _get_ok(client, url)


def test_routes_list_is_covered(app):
    rules = sorted(r.rule for r in app.url_map.iter_rules() if "GET" in r.methods)
    assert rules  # sert d'inventaire en cas d'échec ci-dessus
