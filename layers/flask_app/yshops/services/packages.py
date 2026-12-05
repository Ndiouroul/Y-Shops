"""Packages, capacités cumulées, expiration et retour au package gratuit.

Règles (README §3 et §4) :
- Palier payant N >= 2 : N boutiques, 5·N·(N-1) produits, 5 000·(N-1) FCFA / 30 jours.
- Palier 1 « Découverte » gratuit : 1 boutique, 2 produits.
- Les packages actifs se cumulent ; chacun garde ses propres dates.
- À l'expiration : 24 h de délai, puis retour au gratuit (sélection chronologique),
  sans jamais supprimer de données.
"""
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select

from ..db import Session
from ..models import Product, SharedListing, Shop, Subscription, User
from ..utils import DomainError, NotFound, utcnow
from .common import audit, emit

PERIOD = timedelta(days=30)
GRACE = timedelta(hours=24)
LOCAL_PRICE = Decimal("10000")
MAX_TIER = 30
TIER_NAMES = {1: "Découverte", 2: "Classic", 3: "Extra", 4: "Premium", 5: "Supérieur",
              6: "Gold", 7: "Diamond", 8: "Elite"}
COUNTED_SHOP_STATUSES = ("active", "hidden", "pending")


@dataclass(frozen=True)
class Tier:
    tier: int
    name: str
    shops: int
    products: int
    price: Decimal

    @property
    def per_shop(self):
        return 2 if self.tier == 1 else 5 * (self.tier - 1)


def tier(n):
    n = int(n)
    if n < 1 or n > MAX_TIER:
        raise DomainError("Palier inexistant.")
    if n == 1:
        return Tier(1, TIER_NAMES[1], 1, 2, Decimal("0"))
    return Tier(n, TIER_NAMES.get(n, f"Palier {n}"), n, 5 * n * (n - 1), Decimal(5000 * (n - 1)))


def catalog(up_to=8):
    return [tier(n) for n in range(1, up_to + 1)]


def recommend(shops, products):
    """Package le moins coûteux couvrant le besoin (boutiques et produits)."""
    shops, products = max(1, int(shops or 1)), max(0, int(products or 0))
    for n in range(1, MAX_TIER + 1):
        t = tier(n)
        if t.shops >= shops and t.products >= products:
            return t
    raise DomainError("Besoin supérieur au plus grand palier : combinez plusieurs packages.")


# ------------------------------------------------------------------ capacités
@dataclass
class Capacity:
    shops: int
    products: int
    used_shops: int
    used_products: int
    packages: list
    has_local: bool

    @property
    def free_shops(self):
        return max(0, self.shops - self.used_shops)

    @property
    def free_products(self):
        return max(0, self.products - self.used_products)

    @property
    def is_free_plan(self):
        return not self.packages


def active_subscriptions(user_id, kind=None, at=None):
    at = at or utcnow()
    q = select(Subscription).where(Subscription.user_id == user_id, Subscription.status == "active",
                                   Subscription.starts_at <= at, Subscription.grace_until > at)
    if kind:
        q = q.where(Subscription.kind == kind)
    return Session.scalars(q.order_by(Subscription.expires_at)).all()


def has_local_management(user_id):
    return bool(active_subscriptions(user_id, "local"))


def _owner_shops(user_id):
    return Session.scalars(select(Shop).where(Shop.owner_id == user_id).order_by(Shop.created_at, Shop.id)).all()


def capacity(user_id):
    online = active_subscriptions(user_id, "online")
    if online:
        shops_cap = sum(s.shops_quota for s in online)
        products_cap = sum(s.products_quota for s in online)
    else:
        free = tier(1)
        shops_cap, products_cap = free.shops, free.products
    shops = _owner_shops(user_id)
    shop_ids = [s.id for s in shops]
    used_shops = sum(1 for s in shops if s.status in COUNTED_SHOP_STATUSES and not s.quota_suspended)
    used_products = 0
    if shop_ids:
        used_products = len(Session.scalars(select(Product.id).where(
            Product.shop_id.in_(shop_ids), Product.status == "published", Product.quota_hidden.is_(False))).all())
        used_products += len(Session.scalars(select(SharedListing.id).where(
            SharedListing.shop_id.in_(shop_ids), SharedListing.active.is_(True),
            SharedListing.quota_hidden.is_(False))).all())
    return Capacity(shops_cap, products_cap, used_shops, used_products, online,
                    bool(active_subscriptions(user_id, "local")))


def check_can_add_shop(user_id):
    cap = capacity(user_id)
    if cap.free_shops < 1:
        raise DomainError(f"Capacité atteinte : votre formule autorise {cap.shops} boutique(s). "
                          "Souscrivez un package supérieur pour en ouvrir une autre.")


def check_can_publish(user_id, count=1):
    cap = capacity(user_id)
    if cap.free_products < count:
        raise DomainError(f"Capacité atteinte : {cap.used_products}/{cap.products} produits publiés. "
                          "Masquez un produit ou augmentez votre package.")


def enforce(user_id):
    """Recalcule la visibilité publique selon les capacités (ordre chronologique).

    Ne supprime jamais rien : les éléments excédentaires sont seulement masqués,
    et ils sont réactivés automatiquement quand la capacité revient.
    """
    online = active_subscriptions(user_id, "online")
    if online:
        shops_cap = sum(s.shops_quota for s in online)
        products_cap = sum(s.products_quota for s in online)
    else:
        shops_cap, products_cap = 1, 2

    shops = [s for s in _owner_shops(user_id) if s.status in COUNTED_SHOP_STATUSES]
    visible_ids = set()
    changes = {"shops_suspended": 0, "shops_restored": 0, "products_hidden": 0, "products_restored": 0}
    for index, shop in enumerate(shops):
        suspend = index >= shops_cap
        if suspend != shop.quota_suspended:
            changes["shops_suspended" if suspend else "shops_restored"] += 1
            shop.quota_suspended = suspend
        if not suspend:
            visible_ids.add(shop.id)

    all_ids = [s.id for s in _owner_shops(user_id)]
    if not all_ids:
        return changes
    items = []
    for p in Session.scalars(select(Product).where(Product.shop_id.in_(all_ids), Product.status == "published")):
        items.append((p.created_at, p.id, p, p.shop_id))
    for sl in Session.scalars(select(SharedListing).where(SharedListing.shop_id.in_(all_ids), SharedListing.active.is_(True))):
        items.append((sl.created_at, sl.id, sl, sl.shop_id))
    items.sort(key=lambda x: (x[0], x[1]))
    slots = products_cap
    for _, _, obj, shop_id in items:
        keep = shop_id in visible_ids and slots > 0
        if keep:
            slots -= 1
        if obj.quota_hidden == keep:  # l'état doit changer
            changes["products_restored" if keep else "products_hidden"] += 1
            obj.quota_hidden = not keep
    Session.flush()
    if any(changes.values()):
        audit(user_id, "capacity.enforced", "user", user_id, **changes)
    return changes


# ------------------------------------------------------------------ souscriptions
def create_subscription(user, kind, tier_number=None, renew_id=None):
    if kind == "online":
        t = tier(tier_number)
        if t.tier == 1:
            raise DomainError("Le package Découverte est gratuit et toujours disponible.")
        sub = Subscription(user_id=user.id, kind="online", tier=t.tier, name=t.name, shops_quota=t.shops,
                           products_quota=t.products, price=t.price)
    elif kind == "local":
        sub = Subscription(user_id=user.id, kind="local", tier=0, name="Gestion locale", price=LOCAL_PRICE)
    else:
        raise DomainError("Type d'abonnement invalide.")
    if kind == "local" and not renew_id:
        # La gestion locale ne se cumule pas : une nouvelle souscription prolonge la période en cours.
        current = active_subscriptions(user.id, "local")
        if current:
            renew_id = max(current, key=lambda s: s.expires_at).id
    if renew_id:
        previous = Session.get(Subscription, renew_id)
        if not previous or previous.user_id != user.id or previous.kind != kind:
            raise NotFound("Abonnement à renouveler introuvable.")
        if kind == "online" and previous.tier != sub.tier:
            raise DomainError("Le renouvellement doit porter sur le même package.")
        sub.renews_id = previous.id
    Session.add(sub)
    Session.flush()
    return sub


def activate_subscription(sub):
    """Appelé uniquement après confirmation effective du paiement."""
    if sub.status == "active":
        return sub
    now = utcnow()
    start = now
    if sub.renews_id:
        previous = Session.get(Subscription, sub.renews_id)
        # Renouvellement anticipé : la nouvelle période commence à la fin de l'ancienne.
        if previous and previous.status == "active" and previous.expires_at > now:
            start = previous.expires_at
    sub.status, sub.starts_at = "active", start
    sub.expires_at = start + PERIOD
    sub.grace_until = sub.expires_at + GRACE
    Session.flush()
    restored = enforce(sub.user_id)
    audit(sub.user_id, "subscription.activated", "subscription", sub.id, tier=sub.tier, kind=sub.kind)
    emit("subscription.activated", subscription_id=sub.id, user_id=sub.user_id, kind=sub.kind, tier=sub.tier)
    from .messaging import notify
    notify(sub.user_id, "subscription", f"Package {sub.name} activé",
           f"Valable jusqu'au {sub.expires_at:%d/%m/%Y à %H:%M} (UTC)." +
           (" Vos boutiques et produits précédemment masqués ont été réactivés." if restored.get("shops_restored") or restored.get("products_restored") else ""),
           link="/dashboard/abonnements", channels=("inapp", "email"))
    return sub


def process_expirations(now=None):
    """Tâche planifiée : rappels, expiration, délai de grâce, retour au gratuit."""
    from .messaging import notify
    now = now or utcnow()
    touched_users = set()
    subs = Session.scalars(select(Subscription).where(Subscription.status == "active")).all()
    for sub in subs:
        notices = dict(sub.notices or {})
        link = "/dashboard/abonnements"
        if now >= sub.expires_at - timedelta(days=3) and now < sub.expires_at and "d3" not in notices:
            notices["d3"] = now.isoformat()
            notify(sub.user_id, "subscription", f"Votre package {sub.name} expire bientôt",
                   f"Expiration le {sub.expires_at:%d/%m/%Y à %H:%M} (UTC). Renouvelez pour conserver vos capacités.",
                   link=link, channels=("inapp", "email"), dedup_key=f"sub:{sub.id}:d3")
        if now >= sub.expires_at - timedelta(hours=24) and now < sub.expires_at and "h24" not in notices:
            notices["h24"] = now.isoformat()
            notify(sub.user_id, "subscription", f"Dernières 24 h : package {sub.name}",
                   "Votre package expire dans moins de 24 heures. Renouvelez-le depuis votre espace abonnements.",
                   link=link, channels=("inapp", "email", "sms"), dedup_key=f"sub:{sub.id}:h24")
        if now >= sub.expires_at and "expired" not in notices:
            notices["expired"] = now.isoformat()
            notify(sub.user_id, "subscription", f"Package {sub.name} expiré",
                   "Vous disposez de 24 heures pour le renouveler avant le retour au package gratuit.",
                   link=link, channels=("inapp", "email", "sms"), dedup_key=f"sub:{sub.id}:expired")
        if now >= sub.grace_until:
            sub.status = "expired"
            touched_users.add(sub.user_id)
            emit("subscription.expired", subscription_id=sub.id, user_id=sub.user_id)
        sub.notices = notices
    Session.flush()
    for user_id in touched_users:
        changes = enforce(user_id)
        if not active_subscriptions(user_id, "online"):
            notify(user_id, "subscription", "Retour au package Découverte",
                   "Votre première boutique et vos deux premiers produits restent en ligne. "
                   "Les autres sont conservés et seront réactivés dès votre prochain package.",
                   link="/dashboard/abonnements", channels=("inapp", "email"))
        audit(user_id, "subscription.downgraded", "user", user_id, **changes)
    return len(touched_users)


def subscriptions_for(user_id):
    return Session.scalars(select(Subscription).where(Subscription.user_id == user_id)
                           .order_by(Subscription.created_at.desc())).all()


def all_users_with_shops():
    return Session.scalars(select(User).where(User.id.in_(select(Shop.owner_id)))).all()
