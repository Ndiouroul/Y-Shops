"""Relations Y-Shops projetées dans ArangoDB (pile de données Cons : PostgreSQL + ArangoDB + SeaweedFS).

PostgreSQL reste la source de vérité ; ArangoDB reçoit une **projection des relations** entre entités (boutique,
propriétaire, gérant, vendeur, produit, catégorie, abonnement, commande, fournisseur, partage, vote), réconciliée
par le worker (socle.graph) et reconstructible à tout moment (`rebuild`). Seuls des identifiants et des attributs
non sensibles sont copiés : jamais d'e-mail, de téléphone, de nom de personne, d'adresse ni de secret ; les votes
de visiteurs anonymes ne sont pas projetés.
"""
from ..db import Session
from ..models import (
    Category, Order, Product, Rating, Reaction, SharedListing,
    ShareRequest, Shop, ShopMember, Subscription, Supplier, User)
from ..socle import graph as g
from ..socle.graph import Edge as E, Vertex as V

GRAPH = "yshops"

VERTICES = [
    V("users", User, ("account_type", "status")),
    V("shops", Shop, ("kind", "slug", "name", "city", "status")),
    V("categories", Category, ("name", "slug")),
    V("products", Product, ("name", "brand", "status")),
    V("subscriptions", Subscription, ("kind", "tier", "name", "status", "starts_at", "expires_at")),
    V("orders", Order, ("number", "status", "delivery_mode", "created_at")),
    V("suppliers", Supplier, ("name",)),
    V("shares", ShareRequest, ("status", "created_at")),
]

EDGES = [
    E("owns", Shop, "users", "owner_id", "shops", "id", ()),
    E("member_of", ShopMember, "users", "user_id", "shops", "shop_id", ("role", "status", "expires_at")),
    E("category_of", Category, "categories", "id", "shops", "shop_id", ()),
    E("sells", Product, "shops", "shop_id", "products", "id", ()),
    E("in_category", Product, "products", "id", "categories", "category_id", ()),
    E("subscribed", Subscription, "users", "user_id", "subscriptions", "id", ()),
    E("ordered_from", Order, "orders", "id", "shops", "shop_id", ()),
    E("ordered_product", Order, "orders", "id", "products", "product_id", ("quantity",)),
    E("placed", Order, "users", "customer_user_id", "orders", "id", ()),
    E("supplies", Supplier, "suppliers", "id", "shops", "shop_id", ()),
    E("supplier_is_shop", Supplier, "suppliers", "id", "shops", "linked_shop_id", ()),
    E("shares_from", ShareRequest, "shares", "id", "shops", "from_shop_id", ()),
    E("shares_to", ShareRequest, "shares", "id", "shops", "to_shop_id", ()),
    E("listed_in", SharedListing, "products", "product_id", "shops", "shop_id", ("active",)),
    E("voted", Rating, "users", "voter_user_id", "shops", "shop_id", ("score",)),
    E("reacted", Reaction, "users", "voter_user_id", "shops", "shop_id", ("kind",)),
]


def sync():
    return g.scheduled(Session, GRAPH, VERTICES, EDGES)


def rebuild():
    return g.rebuild(Session, GRAPH, VERTICES, EDGES)


def stats():
    return g.stats(VERTICES, EDGES)


def neighbors(collection, key, depth=1):
    return g.neighbors(GRAPH, f"{collection}/{g.key(key)}", depth)


def export(dest_dir):
    return g.export(dest_dir, VERTICES, EDGES)
