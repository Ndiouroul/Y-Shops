"""Données de démonstration (APP_ENV=development ou SEED_DEMO=true).

Compte : demo / Demo2026!  (aucun email n'est envoyé)
"""
from datetime import timedelta
from html import escape

from flask import current_app
from sqlalchemy import select
from werkzeug.security import generate_password_hash

from .db import Session
from .models import User
from .services import accounting, packages, products, shops, storage
from .utils import utcnow

DEMO_SHOPS = [
    {
        "form": {"name": "Maison Teranga", "kind": "boutique", "region": "Dakar", "department": "Dakar", "commune_code": "DAK-DAKARPLATEAU", "address": "Marché Sandaga, Plateau",
                 "phone": "+221770000001", "whatsapp": "+221770000001", "tagline": "Tissus, wax et créations artisanales",
                 "description": "Boutique familiale de tissus wax, bazin et accessoires faits main. Conseils de couture et livraison dans Dakar."},
        "theme": {"primary": "#b45309", "accent": "#15803d", "surface": "tinted", "radius": "round"},
        "products": [
            ("Wax hollandais 6 yards", 18000, 12, "#b45309", "Tissu wax 100 % coton, motifs traditionnels, idéal pour tenues de cérémonie et boubous."),
            ("Bazin riche teinté", 25000, 6, "#7c2d12", "Bazin riche de qualité supérieure, teinture artisanale réalisée à Dakar, brillance durable."),
            ("Sac en raphia tressé", 9500, 15, "#15803d", "Sac à main tressé à la main par des artisanes de Thiès, finitions en cuir véritable."),
        ],
    },
    {
        "form": {"name": "Tech Dakar", "kind": "revendeur", "region": "Dakar", "department": "Dakar", "commune_code": "DAK-DAKARPLATEAU", "address": "Avenue Lamine Guèye, Plateau",
                 "phone": "+221770000002", "tagline": "Smartphones, accessoires et réparations",
                 "description": "Revendeur agréé de smartphones et accessoires. Garantie six mois et service après-vente en boutique."},
        "theme": {"primary": "#1d4ed8", "accent": "#38bdf8", "surface": "dark", "radius": "soft"},
        "products": [
            ("Écouteurs sans fil Pro", 15000, 20, "#1d4ed8", "Écouteurs Bluetooth 5.3 avec réduction de bruit, autonomie de 24 heures avec le boîtier."),
            ("Chargeur rapide 30 W", 7000, 40, "#0f172a", "Chargeur USB-C Power Delivery 30 W compatible avec la plupart des smartphones récents."),
            ("Coque antichoc", 3500, 3, "#0284c7", "Coque transparente renforcée aux angles, protège des chutes jusqu'à deux mètres."),
        ],
    },
]


def _placeholder(name, color):
    initials = "".join(w[0] for w in name.split()[:2]).upper()
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{color}"/><stop offset="1" stop-color="#0b1f4d"/></linearGradient></defs>
<rect width="600" height="600" fill="url(#g)"/><circle cx="470" cy="120" r="160" fill="#fff" opacity=".08"/>
<text x="300" y="330" font-family="Arial, sans-serif" font-size="150" font-weight="700" fill="#fff" text-anchor="middle">{escape(initials)}</text>
<text x="300" y="420" font-family="Arial, sans-serif" font-size="30" fill="#fff" opacity=".85" text-anchor="middle">{escape(name)}</text></svg>"""
    return svg.encode()


def seed_demo():
    if Session.scalar(select(User).where(User.pseudo == "demo")):
        return
    user = User(email="demo@yshops.local", pseudo="demo", first_name="Awa", last_name="Diop", phone="+221770000000",
                phone_verified=True, password_hash=generate_password_hash("Demo2026!"), email_verified_at=utcnow())
    Session.add(user)
    Session.flush()
    now = utcnow()
    for kind, tier_no in (("local", None), ("online", 3)):
        sub = packages.create_subscription(user, kind, tier_no)
        sub.status, sub.starts_at = "active", now
        sub.expires_at, sub.grace_until = now + timedelta(days=30), now + timedelta(days=31)
    Session.flush()
    base = current_app.config.get("PUBLIC_BASE_URL") or "http://localhost:5006"
    for spec in DEMO_SHOPS:
        shop = shops.create_shop(user, spec["form"], None, base)
        shop.theme = {**spec["theme"]}
        shop.policies = {"delivery": "Livraison dans Dakar sous 24 h (1 500 FCFA). Retrait gratuit en boutique.",
                         "refund": "Remboursement sous 7 jours pour tout article non utilisé, sur présentation du reçu.",
                         "returns": "Retours acceptés sous 7 jours dans l'emballage d'origine."}
        cats = shops.categories(shop.id)
        for name, price, stock, color, desc in spec["products"]:
            p = products.create(shop, user, {"name": name, "price": price, "cost_price": int(price * 0.6), "description": desc,
                                             "stock_quantity": stock, "track_stock": "1", "category_id": cats[0].id}, None)
            p.images = [storage.put_bytes(f"products/{shop.id}/{p.id}/demo.svg", _placeholder(name, color), "image/svg+xml")]
            products.publish(shop, user, p)
        first = products.list_for_shop(shop.id, "published")[-1]
        accounting.record_sale(shop, user, "owner", [{"product_id": first.id, "quantity": 2}], "cash", customer_name="Client comptoir")
        accounting.record_sale(shop, user, "owner", [{"product_id": first.id, "quantity": 1}], "credit", customer_name="Moussa Ndiaye")
        accounting.record_expense(shop, user, "Électricité", 4500, "cash", "énergie")
    Session.flush()
