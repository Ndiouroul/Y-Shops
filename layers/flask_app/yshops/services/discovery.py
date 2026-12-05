"""Popularité (vues, likes, abonnés, notes), classements transparents et recherche."""
from sqlalchemy import func, or_, select, true, update
from sqlalchemy.exc import IntegrityError

from ..db import Session
from ..models import Category, Product, Rating, Reaction, Shop
from ..utils import DomainError, NotFound, positive_int, utcnow


def public_shops_query():
    return select(Shop).where(Shop.status == "active", Shop.quota_suspended.is_(False))


def record_shop_view(shop):
    Session.execute(update(Shop).where(Shop.id == shop.id).values(views_count=Shop.views_count + 1))


def record_product_view(product):
    Session.execute(update(Product).where(Product.id == product.id).values(views_count=Product.views_count + 1))


def toggle_reaction(shop_id, actor_key, kind):
    if kind not in ("like", "follow"):
        raise DomainError("Action invalide.")
    shop = Session.get(Shop, shop_id)
    if not shop or not shop.is_public:
        raise NotFound("Boutique introuvable.")
    existing = Session.scalar(select(Reaction).where(Reaction.shop_id == shop_id, Reaction.actor_key == actor_key, Reaction.kind == kind))
    if existing:
        Session.delete(existing)
        active = False
    else:
        try:
            with Session().begin_nested():
                Session.add(Reaction(shop_id=shop_id, actor_key=actor_key, kind=kind))
                Session.flush()
        except IntegrityError:
            pass
        active = True
    Session.flush()
    likes = Session.scalar(select(func.count()).select_from(Reaction).where(Reaction.shop_id == shop_id, Reaction.kind == "like"))
    follows = Session.scalar(select(func.count()).select_from(Reaction).where(Reaction.shop_id == shop_id, Reaction.kind == "follow"))
    shop.likes_count, shop.followers_count = likes, follows
    return {"active": active, "likes": likes, "followers": follows}


def rate(shop_id, actor_key, score):
    score = positive_int(score, "Note", 1)
    if score > 5:
        raise DomainError("La note doit être comprise entre 1 et 5.")
    shop = Session.get(Shop, shop_id)
    if not shop or not shop.is_public:
        raise NotFound("Boutique introuvable.")
    existing = Session.scalar(select(Rating).where(Rating.shop_id == shop_id, Rating.actor_key == actor_key))
    if existing:
        existing.score = score
    else:
        Session.add(Rating(shop_id=shop_id, actor_key=actor_key, score=score))
    Session.flush()
    count, total = Session.execute(select(func.count(), func.coalesce(func.sum(Rating.score), 0)).where(Rating.shop_id == shop_id)).one()
    shop.rating_count, shop.rating_sum = count, int(total)
    return {"count": count, "avg": shop.rating_avg, "score": score}


def actor_state(shop_id, actor_key):
    kinds = set(Session.scalars(select(Reaction.kind).where(Reaction.shop_id == shop_id, Reaction.actor_key == actor_key)))
    rating = Session.scalar(select(Rating.score).where(Rating.shop_id == shop_id, Rating.actor_key == actor_key))
    return {"liked": "like" in kinds, "following": "follow" in kinds, "rating": rating}


def rankings(limit=10):
    base = public_shops_query()
    return {
        "Les plus consultées": Session.scalars(base.order_by(Shop.views_count.desc()).limit(limit)).all(),
        "Les plus appréciées": Session.scalars(base.order_by(Shop.likes_count.desc()).limit(limit)).all(),
        "Les plus suivies": Session.scalars(base.order_by(Shop.followers_count.desc()).limit(limit)).all(),
        "Les mieux notées (5 votes min.)": Session.scalars(base.where(Shop.rating_count >= 5)
                                                           .order_by((Shop.rating_sum * 1.0 / Shop.rating_count).desc()).limit(limit)).all(),
    }


def popular_products(limit=12):
    return Session.scalars(select(Product).join(Shop, Shop.id == Product.shop_id)
                           .where(Product.status == "published", Product.quota_hidden.is_(False), Shop.status == "active",
                                  Shop.quota_suspended.is_(False)).order_by(Product.views_count.desc()).limit(limit)).all()


def featured_shops(limit=6):
    now = utcnow()
    featured = Session.scalars(public_shops_query().where(Shop.featured_until > now).order_by(Shop.featured_until.desc()).limit(limit)).all()
    if len(featured) < limit:
        ids = [s.id for s in featured]
        more = Session.scalars(public_shops_query().where(Shop.id.notin_(ids) if ids else true())
                               .order_by(Shop.likes_count.desc(), Shop.created_at.desc()).limit(limit - len(featured))).all()
        featured += more
    return featured


def search(q="", kind="", city="", sort="pertinence", limit=60):
    q = (q or "").strip()
    pattern = f"%{q.lower()}%"
    shop_q = public_shops_query()
    if q:
        shop_q = shop_q.where(or_(func.lower(Shop.name).like(pattern), func.lower(Shop.description).like(pattern),
                                  func.lower(Shop.city).like(pattern), func.lower(Shop.tagline).like(pattern)))
    if kind:
        shop_q = shop_q.where(Shop.kind == kind)
    if city:
        shop_q = shop_q.where(func.lower(Shop.city) == city.strip().lower())
    product_q = (select(Product).join(Shop, Shop.id == Product.shop_id).outerjoin(Category, Category.id == Product.category_id)
                 .where(Product.status == "published", Product.quota_hidden.is_(False), Shop.status == "active",
                        Shop.quota_suspended.is_(False)))
    if q:
        product_q = product_q.where(or_(func.lower(Product.name).like(pattern), func.lower(Product.description).like(pattern),
                                        func.lower(Product.brand).like(pattern), func.lower(Category.name).like(pattern)))
    if kind:
        product_q = product_q.where(Shop.kind == kind)
    if city:
        product_q = product_q.where(func.lower(Shop.city) == city.strip().lower())
    order = {"popularite": Product.views_count.desc(), "prix_asc": Product.price.asc(), "prix_desc": Product.price.desc(),
             "recent": Product.published_at.desc()}.get(sort, Product.published_at.desc())
    shop_order = Shop.likes_count.desc() if sort == "popularite" else Shop.created_at.desc()
    return {"shops": Session.scalars(shop_q.order_by(shop_order).limit(limit)).all(),
            "products": Session.scalars(product_q.order_by(order).limit(limit)).all()}


def cities():
    return [c for (c,) in Session.execute(select(Shop.city).where(Shop.status == "active", Shop.city != "")
                                          .group_by(Shop.city).order_by(Shop.city))]
