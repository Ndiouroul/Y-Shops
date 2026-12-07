"""Modèle de données Y-Shops (PostgreSQL / SQLite).

PostgreSQL reste la référence transactionnelle : comptabilité, paiements,
abonnements et capacités sont tous stockés ici.
"""
from decimal import Decimal

from sqlalchemy import (JSON, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text,
                        UniqueConstraint, Index)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base
from .utils import new_id, utcnow

Money = Numeric(14, 2)


def pk(prefix):
    return mapped_column(String(40), primary_key=True, default=lambda: new_id(prefix))


def created():
    return mapped_column(DateTime, default=utcnow, nullable=False)


# --------------------------------------------------------------------------- identité
class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = pk("usr_")
    email: Mapped[str] = mapped_column(String(190), unique=True, index=True)
    pseudo: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(80), default="")
    last_name: Mapped[str] = mapped_column(String(80), default="")
    phone: Mapped[str] = mapped_column(String(30), default="")
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    account_type: Mapped[str] = mapped_column(String(30), default="merchant")
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    # Compte de l'administrateur système « dashwood » : créé au bootstrap, protégé, invisible (socle/sysaccount).
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|suspended|disabled
    # Préférences régionales (readme_cons §33)
    language: Mapped[str] = mapped_column(String(5), default="fr")
    timezone: Mapped[str] = mapped_column(String(40), default="Africa/Dakar")
    email_verified_at = mapped_column(DateTime, nullable=True)
    last_login_at = mapped_column(DateTime, nullable=True)
    created_at = created()

    @property
    def display_name(self):
        full = f"{self.first_name} {self.last_name}".strip()
        from .socle import sysaccount
        return sysaccount.display_name(self, full or self.pseudo)


class SignupRequest(Base):
    __tablename__ = "signup_requests"
    id: Mapped[str] = pk("sgn_")
    email: Mapped[str] = mapped_column(String(190), index=True)
    pseudo: Mapped[str] = mapped_column(String(60))
    account_type: Mapped[str] = mapped_column(String(30), default="merchant")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|completed|expired
    expires_at = mapped_column(DateTime)
    completed_at = mapped_column(DateTime, nullable=True)
    created_at = created()


class PasswordReset(Base):
    __tablename__ = "password_resets"
    id: Mapped[str] = pk("pwr_")
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at = mapped_column(DateTime)
    used_at = mapped_column(DateTime, nullable=True)
    created_at = created()


# --------------------------------------------------------------------------- boutiques
class Shop(Base):
    __tablename__ = "shops"
    id: Mapped[str] = pk("shop_")
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(20), default="boutique")  # boutique|fournisseur|grossiste|revendeur
    tagline: Mapped[str] = mapped_column(String(160), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    city: Mapped[str] = mapped_column(String(80), default="")
    # Localisation (référentiel national socle/senegal.py, partagé avec Y-Transit qui organise les livraisons)
    region: Mapped[str] = mapped_column(String(80), default="")
    department: Mapped[str] = mapped_column(String(80), default="")
    commune_code: Mapped[str] = mapped_column(String(20), default="")
    address: Mapped[str] = mapped_column(String(200), default="")
    phone: Mapped[str] = mapped_column(String(30), default="")
    whatsapp: Mapped[str] = mapped_column(String(30), default="")
    email: Mapped[str] = mapped_column(String(190), default="")
    logo: Mapped[str] = mapped_column(String(255), nullable=True)
    cover: Mapped[str] = mapped_column(String(255), nullable=True)
    qr_code: Mapped[str] = mapped_column(String(255), nullable=True)
    # active|hidden|disabled|pending|archived ; quota_suspended = masquée faute de capacité
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    quota_suspended: Mapped[bool] = mapped_column(Boolean, default=False)
    theme: Mapped[dict] = mapped_column(JSON, default=dict)
    policies: Mapped[dict] = mapped_column(JSON, default=dict)
    views_count: Mapped[int] = mapped_column(Integer, default=0)
    likes_count: Mapped[int] = mapped_column(Integer, default=0)
    followers_count: Mapped[int] = mapped_column(Integer, default=0)
    rating_count: Mapped[int] = mapped_column(Integer, default=0)
    rating_sum: Mapped[int] = mapped_column(Integer, default=0)
    featured_until = mapped_column(DateTime, nullable=True)
    archive_path: Mapped[str] = mapped_column(String(255), nullable=True)
    archive_hash: Mapped[str] = mapped_column(String(64), nullable=True)
    archived_at = mapped_column(DateTime, nullable=True)
    created_at = created()
    updated_at = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    owner = relationship("User")

    @property
    def is_public(self):
        return self.status == "active" and not self.quota_suspended

    @property
    def rating_avg(self):
        return round(self.rating_sum / self.rating_count, 1) if self.rating_count else 0


class ShopMember(Base):
    __tablename__ = "shop_members"
    __table_args__ = (UniqueConstraint("shop_id", "invite_email", name="uq_member_invite"),)
    id: Mapped[str] = pk("mbr_")
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    invite_email: Mapped[str] = mapped_column(String(190))
    display_name: Mapped[str] = mapped_column(String(120), default="")
    role: Mapped[str] = mapped_column(String(20))  # manager|seller
    can_view_history: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="invited")  # invited|active|removed
    # Rôle temporaire (readme_cons §21) : au-delà, le membre perd ses droits (vérifié à chaque accès).
    expires_at = mapped_column(DateTime, nullable=True)
    created_at = created()

    user = relationship("User")


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("shop_id", "slug", name="uq_category_slug"),)
    id: Mapped[str] = pk("cat_")
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    slug: Mapped[str] = mapped_column(String(80))
    created_at = created()


class Product(Base):
    __tablename__ = "products"
    id: Mapped[str] = pk("prd_")
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), index=True)
    category_id: Mapped[str] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(160))
    sku: Mapped[str] = mapped_column(String(60), default="")
    brand: Mapped[str] = mapped_column(String(80), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[Decimal] = mapped_column(Money, default=0)
    cost_price: Mapped[Decimal] = mapped_column(Money, default=0)
    track_stock: Mapped[bool] = mapped_column(Boolean, default=True)
    stock_quantity: Mapped[int] = mapped_column(Integer, default=0)
    min_order_qty: Mapped[int] = mapped_column(Integer, default=1)
    sale_unit: Mapped[str] = mapped_column(String(16), default="unité")  # pièce, kg, pot, sachet…
    images: Mapped[list] = mapped_column(JSON, default=list)
    # draft|needs_review|rejected|validated|published|hidden|disabled|archived
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    quota_hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    validation: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[int] = mapped_column(Integer, default=1)
    locked_by: Mapped[str] = mapped_column(String(40), nullable=True)
    locked_until = mapped_column(DateTime, nullable=True)
    views_count: Mapped[int] = mapped_column(Integer, default=0)
    published_at = mapped_column(DateTime, nullable=True)
    created_at = created()
    updated_at = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    shop = relationship("Shop")
    category = relationship("Category")

    @property
    def is_public(self):
        return self.status == "published" and not self.quota_hidden

    @property
    def cover_image(self):
        return self.images[0] if self.images else None


class ProductRevision(Base):
    __tablename__ = "product_revisions"
    id: Mapped[str] = pk("rev_")
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(40))
    version: Mapped[int] = mapped_column(Integer)
    changes: Mapped[dict] = mapped_column(JSON)
    created_at = created()


# --------------------------------------------------------------------------- partage
class ShareRequest(Base):
    __tablename__ = "share_requests"
    id: Mapped[str] = pk("shr_")
    from_shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id"), index=True)
    to_shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id"), index=True)
    product_ids: Mapped[list] = mapped_column(JSON)
    conditions: Mapped[str] = mapped_column(Text, default="")
    commission_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|accepted|rejected|ended
    accepted_product_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_by: Mapped[str] = mapped_column(String(40))
    decided_by: Mapped[str] = mapped_column(String(40), nullable=True)
    decided_at = mapped_column(DateTime, nullable=True)
    activated_at = mapped_column(DateTime, nullable=True)
    ended_at = mapped_column(DateTime, nullable=True)
    created_at = created()

    from_shop = relationship("Shop", foreign_keys=[from_shop_id])
    to_shop = relationship("Shop", foreign_keys=[to_shop_id])


class SharedListing(Base):
    __tablename__ = "shared_listings"
    id: Mapped[str] = pk("shl_")
    share_id: Mapped[str] = mapped_column(ForeignKey("share_requests.id"), index=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id"), index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    quota_hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at = created()
    ended_at = mapped_column(DateTime, nullable=True)

    product = relationship("Product")


# --------------------------------------------------------------------------- abonnements & paiements
class Subscription(Base):
    __tablename__ = "subscriptions"
    id: Mapped[str] = pk("sub_")
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # online|local
    tier: Mapped[int] = mapped_column(Integer, default=0)
    name: Mapped[str] = mapped_column(String(40))
    shops_quota: Mapped[int] = mapped_column(Integer, default=0)
    products_quota: Mapped[int] = mapped_column(Integer, default=0)
    price: Mapped[Decimal] = mapped_column(Money, default=0)
    status: Mapped[str] = mapped_column(String(20), default="pending_payment", index=True)
    starts_at = mapped_column(DateTime, nullable=True)
    expires_at = mapped_column(DateTime, nullable=True)
    grace_until = mapped_column(DateTime, nullable=True)
    notices: Mapped[dict] = mapped_column(JSON, default=dict)
    renews_id: Mapped[str] = mapped_column(String(40), nullable=True)
    payment_id: Mapped[str] = mapped_column(String(40), nullable=True)
    created_at = created()


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[str] = pk("pay_")
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    reference: Mapped[str] = mapped_column(String(40), unique=True)
    purpose: Mapped[str] = mapped_column(String(30))  # subscription|ai_statement
    purpose_id: Mapped[str] = mapped_column(String(40), nullable=True)
    description: Mapped[str] = mapped_column(String(200), default="")
    amount: Mapped[Decimal] = mapped_column(Money)
    gpu_credit_used: Mapped[Decimal] = mapped_column(Money, default=0)
    amount_due: Mapped[Decimal] = mapped_column(Money)
    currency: Mapped[str] = mapped_column(String(5), default="XOF")
    provider: Mapped[str] = mapped_column(String(20))
    provider_token: Mapped[str] = mapped_column(String(120), unique=True, nullable=True)
    checkout_url: Mapped[str] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    method: Mapped[str] = mapped_column(String(40), default="")
    receipt_number: Mapped[str] = mapped_column(String(40), nullable=True)
    raw: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at = created()
    confirmed_at = mapped_column(DateTime, nullable=True)


class PaymentEvent(Base):
    """Notifications reçues du prestataire : clé unique = idempotence."""
    __tablename__ = "payment_events"
    id: Mapped[str] = pk("pev_")
    payment_id: Mapped[str] = mapped_column(ForeignKey("payments.id"), index=True)
    event_key: Mapped[str] = mapped_column(String(160), unique=True)
    status: Mapped[str] = mapped_column(String(20))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at = created()


# --------------------------------------------------------------------------- IA & GPU
class AIUsage(Base):
    __tablename__ = "ai_usage"
    id: Mapped[str] = pk("aiu_")
    request_id: Mapped[str] = mapped_column(String(60), unique=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    shop_id: Mapped[str] = mapped_column(String(40), nullable=True)
    kind: Mapped[str] = mapped_column(String(20))  # generation|validation
    words: Mapped[int] = mapped_column(Integer, default=0)
    cost: Mapped[Decimal] = mapped_column(Money, default=0)
    status: Mapped[str] = mapped_column(String(20))  # succeeded|failed
    engine: Mapped[str] = mapped_column(String(30), default="local")
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    statement_period: Mapped[str] = mapped_column(String(7), index=True)  # AAAA-MM
    created_at = created()


# Tables historiques de l'ancienne rémunération GPU : la gestion des GPU relève désormais entièrement de Y-GPU
# (ordinateurs internes, application desktop). Conservées vides pour ne rien perdre ; plus aucun code ne les écrit.
class WalletEntry(Base):
    """Compte de rémunération GPU : montants dus par Y-Shops au contributeur."""
    __tablename__ = "wallet_entries"
    id: Mapped[str] = pk("wal_")
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(30))  # contribution|package_deduction|withdrawal|withdrawal_reversal
    amount: Mapped[Decimal] = mapped_column(Money)  # signé
    reference: Mapped[str] = mapped_column(String(120), unique=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at = created()


class Withdrawal(Base):
    __tablename__ = "withdrawals"
    id: Mapped[str] = pk("wdr_")
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    amount: Mapped[Decimal] = mapped_column(Money)
    phone: Mapped[str] = mapped_column(String(30))
    method: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="requested")  # requested|paid|rejected
    receipt_number: Mapped[str] = mapped_column(String(40), nullable=True)
    note: Mapped[str] = mapped_column(String(255), default="")
    created_at = created()
    processed_at = mapped_column(DateTime, nullable=True)

    user = relationship("User")


# --------------------------------------------------------------------------- comptabilité
class LedgerEvent(Base):
    """Journal chaîné (empreinte SHA-256 de l'événement précédent)."""
    __tablename__ = "ledger_events"
    __table_args__ = (UniqueConstraint("shop_id", "seq", name="uq_ledger_seq"),)
    id: Mapped[str] = pk("evt_")
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(40))
    label: Mapped[str] = mapped_column(String(200), default="")
    amount: Mapped[Decimal] = mapped_column(Money, default=0)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    actor_id: Mapped[str] = mapped_column(String(40))
    reverses_id: Mapped[str] = mapped_column(String(40), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=True)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))
    created_at = created()

    lines = relationship("JournalLine", order_by="JournalLine.id", lazy="selectin")


class JournalLine(Base):
    __tablename__ = "journal_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(ForeignKey("ledger_events.id"), index=True)
    shop_id: Mapped[str] = mapped_column(String(40), index=True)
    account: Mapped[str] = mapped_column(String(30))
    debit: Mapped[Decimal] = mapped_column(Money, default=0)
    credit: Mapped[Decimal] = mapped_column(Money, default=0)


class Sale(Base):
    __tablename__ = "sales"
    id: Mapped[str] = pk("sal_")
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id"), index=True)
    seller_id: Mapped[str] = mapped_column(String(40))
    customer_name: Mapped[str] = mapped_column(String(120), default="")
    customer_phone: Mapped[str] = mapped_column(String(30), default="")
    items: Mapped[list] = mapped_column(JSON)
    subtotal: Mapped[Decimal] = mapped_column(Money)
    discount: Mapped[Decimal] = mapped_column(Money, default=0)
    total: Mapped[Decimal] = mapped_column(Money)
    amount_paid: Mapped[Decimal] = mapped_column(Money, default=0)
    payment_method: Mapped[str] = mapped_column(String(20))  # cash|mobile_money|bank|credit
    payment_status: Mapped[str] = mapped_column(String(20))  # paid|partial|credit
    status: Mapped[str] = mapped_column(String(20), default="completed")  # completed|cancelled
    event_id: Mapped[str] = mapped_column(String(40))
    created_at = created()


class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[str] = pk("sup_")
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(30), default="")
    email: Mapped[str] = mapped_column(String(190), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    linked_shop_id: Mapped[str] = mapped_column(String(40), nullable=True)
    created_at = created()


class Purchase(Base):
    __tablename__ = "purchases"
    id: Mapped[str] = pk("pur_")
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id"), index=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.id"), nullable=True, index=True)
    items: Mapped[list] = mapped_column(JSON)
    total: Mapped[Decimal] = mapped_column(Money)
    amount_paid: Mapped[Decimal] = mapped_column(Money, default=0)
    payment_method: Mapped[str] = mapped_column(String(20), default="")
    invoice_files: Mapped[list] = mapped_column(JSON, default=list)
    note: Mapped[str] = mapped_column(String(255), default="")
    recorded_by: Mapped[str] = mapped_column(String(40))
    event_id: Mapped[str | None] = mapped_column(String(40), nullable=True)  # écriture comptable, à l'enregistrement
    # Facture structurée : brouillon (draft) rempli depuis la page, puis enregistrée (validated) ; ou annulée.
    status: Mapped[str] = mapped_column(String(12), default="validated", index=True)
    number: Mapped[str] = mapped_column(String(24), default="")
    supplier_reference: Mapped[str] = mapped_column(String(60), default="")
    created_at = created()

    supplier = relationship("Supplier")


class StockLot(Base):
    """Lot d'achat : coût et prix de vente propres ; les sorties consomment le plus ancien d'abord (FIFO)."""
    __tablename__ = "stock_lots"
    id: Mapped[str] = pk("lot_")
    shop_id: Mapped[str] = mapped_column(String(40), index=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    purchase_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer)
    remaining: Mapped[int] = mapped_column(Integer)
    unit_cost: Mapped[Decimal] = mapped_column(Money)
    sale_price: Mapped[Decimal] = mapped_column(Money)
    received_at = created()


class StockMovement(Base):
    __tablename__ = "stock_movements"
    id: Mapped[str] = pk("stk_")
    shop_id: Mapped[str] = mapped_column(String(40), index=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)  # signé
    reason: Mapped[str] = mapped_column(String(20))  # sale|purchase|adjustment|cancel
    ref_id: Mapped[str] = mapped_column(String(40), nullable=True)
    actor_id: Mapped[str] = mapped_column(String(40))
    balance_after: Mapped[int] = mapped_column(Integer)
    created_at = created()


class DailyClosure(Base):
    __tablename__ = "daily_closures"
    __table_args__ = (UniqueConstraint("shop_id", "day", name="uq_closure_day"),)
    id: Mapped[str] = pk("clo_")
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id"), index=True)
    day = mapped_column(Date)
    opening: Mapped[dict] = mapped_column(JSON)
    movements: Mapped[dict] = mapped_column(JSON)
    closing: Mapped[dict] = mapped_column(JSON)
    stock: Mapped[dict] = mapped_column(JSON, default=dict)
    declared_cash: Mapped[Decimal] = mapped_column(Money, nullable=True)
    events_count: Mapped[int] = mapped_column(Integer, default=0)
    last_seq: Mapped[int] = mapped_column(Integer, default=0)
    chain_hash: Mapped[str] = mapped_column(String(64))
    signature: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20))  # ok|anomaly
    created_at = created()


class Anomaly(Base):
    __tablename__ = "anomalies"
    id: Mapped[str] = pk("ano_")
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    description: Mapped[str] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open|justified|corrected
    resolution: Mapped[str] = mapped_column(Text, default="")
    resolved_by: Mapped[str] = mapped_column(String(40), nullable=True)
    resolved_at = mapped_column(DateTime, nullable=True)
    created_at = created()


# --------------------------------------------------------------------------- commandes clients
class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = pk("ord_")
    number: Mapped[str] = mapped_column(String(20), unique=True)
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id"), index=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = mapped_column(Money)
    total: Mapped[Decimal] = mapped_column(Money)
    customer_user_id: Mapped[str] = mapped_column(String(40), nullable=True)
    customer_name: Mapped[str] = mapped_column(String(120))
    customer_phone: Mapped[str] = mapped_column(String(30))
    customer_email: Mapped[str] = mapped_column(String(190), default="")
    delivery_mode: Mapped[str] = mapped_column(String(20), default="pickup")  # pickup|delivery
    address: Mapped[str] = mapped_column(String(255), default="")
    commune_code: Mapped[str] = mapped_column(String(20), default="")  # commune de livraison (Y-Transit)
    message: Mapped[str] = mapped_column(Text, default="")
    policies_accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="new")  # new|confirmed|completed|rejected|cancelled
    sale_id: Mapped[str] = mapped_column(String(40), nullable=True)
    created_at = created()
    updated_at = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    product = relationship("Product")
    shop = relationship("Shop")


class TransitMission(Base):
    """Mission de livraison confiée à Y-Transit (une seule par commande)."""
    __tablename__ = "transit_missions"
    id: Mapped[str] = pk("trm_")
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), unique=True)
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id"), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(64), unique=True)
    external_id: Mapped[str] = mapped_column(String(40), nullable=True, index=True)
    external_number: Mapped[str] = mapped_column(String(30), default="")
    status: Mapped[str] = mapped_column(String(24), default="pending")
    pickup_code: Mapped[str] = mapped_column(String(12), default="")
    delivery_code: Mapped[str] = mapped_column(String(12), default="")
    fee: Mapped[Decimal] = mapped_column(Money, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str] = mapped_column(String(255), default="")
    last_reconciled_at = mapped_column(DateTime, nullable=True)
    created_at = created()
    updated_at = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    order = relationship("Order")


class TransitEvent(Base):
    """Événements reçus de Y-Transit (dédupliqués par identifiant)."""
    __tablename__ = "transit_events"
    id: Mapped[str] = pk("tre_")
    event_id: Mapped[str] = mapped_column(String(64), unique=True)
    external_id: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(24), default="")
    applied: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at = created()


# --------------------------------------------------------------------------- communication
class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notif_user_read", "user_id", "read_at"),)
    id: Mapped[str] = pk("ntf_")
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    category: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str] = mapped_column(String(255), default="")
    channels: Mapped[list] = mapped_column(JSON, default=list)
    dedup_key: Mapped[str] = mapped_column(String(160), unique=True, nullable=True)
    read_at = mapped_column(DateTime, nullable=True)
    created_at = created()


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = pk("cnv_")
    subject: Mapped[str] = mapped_column(String(200))
    context_type: Mapped[str] = mapped_column(String(30), default="")
    context_id: Mapped[str] = mapped_column(String(40), default="")
    created_at = created()
    updated_at = mapped_column(DateTime, default=utcnow)

    participants = relationship("ConversationParticipant", lazy="selectin", cascade="all, delete-orphan")


class ConversationParticipant(Base):
    __tablename__ = "conversation_participants"
    __table_args__ = (UniqueConstraint("conversation_id", "user_id", name="uq_participant"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    last_read_at = mapped_column(DateTime, nullable=True)

    user = relationship("User")


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[str] = pk("msg_")
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    sender_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)
    created_at = created()

    sender = relationship("User")


# --------------------------------------------------------------------------- popularité
class Reaction(Base):
    __tablename__ = "reactions"
    __table_args__ = (UniqueConstraint("shop_id", "actor_key", "kind", name="uq_reaction"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), index=True)
    actor_key: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(10))  # like|follow
    created_at = created()

    @property
    def voter_user_id(self):
        """Compte connecté auteur du vote (« u:<id> ») ; None pour un visiteur anonyme."""
        return self.actor_key[2:] if (self.actor_key or "").startswith("u:") else None


class Rating(Base):
    __tablename__ = "ratings"
    __table_args__ = (UniqueConstraint("shop_id", "actor_key", name="uq_rating"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shop_id: Mapped[str] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), index=True)
    actor_key: Mapped[str] = mapped_column(String(80))
    score: Mapped[int] = mapped_column(Integer)
    created_at = created()

    @property
    def voter_user_id(self):
        """Compte connecté auteur du vote (« u:<id> ») ; None pour un visiteur anonyme."""
        return self.actor_key[2:] if (self.actor_key or "").startswith("u:") else None


# --------------------------------------------------------------------------- technique
class OutboxEvent(Base):
    """Événements à publier sur Redpanda (pattern outbox)."""
    __tablename__ = "outbox_events"
    id: Mapped[str] = pk("obx_")
    event_type: Mapped[str] = mapped_column(String(60), index=True)
    payload: Mapped[dict] = mapped_column(JSON)
    published_at = mapped_column(DateTime, nullable=True, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at = created()


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(40), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(60))
    entity_type: Mapped[str] = mapped_column(String(30), default="")
    entity_id: Mapped[str] = mapped_column(String(40), default="")
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at = created()


class JobRun(Base):
    """Verrou d'exécution des tâches planifiées (une exécution par clé)."""
    __tablename__ = "job_runs"
    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    created_at = created()


class BackupRequest(Base):
    """Opération de sauvegarde demandée depuis l'administration, exécutée par le worker (seul détenteur de la clé)."""
    __tablename__ = "backup_requests"
    id: Mapped[str] = pk("bkr_")
    action: Mapped[str] = mapped_column(String(20))  # backup|verify|restore_test
    name: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)  # pending|running|done|failed
    result: Mapped[str] = mapped_column(String(255), default="")
    requested_by: Mapped[str] = mapped_column(String(40), default="")
    created_at = created()
    finished_at = mapped_column(DateTime, nullable=True)
