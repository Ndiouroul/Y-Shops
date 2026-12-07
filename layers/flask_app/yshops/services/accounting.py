"""Comptabilité vérifiable de chaque boutique (README §9, §10 ; opérationnel §12).

- Partie double : chaque événement porte des lignes débit/crédit équilibrées.
- Journal chaîné : hash(n) = SHA-256(hash(n-1) + contenu canonique de n).
- Aucune suppression : une correction est une nouvelle écriture inverse liée à l'origine.
- Clôture journalière signée (HMAC) avec contrôle des soldes, du stock et de la chaîne.
"""
import hmac
import hashlib
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy import func, select

from ..db import Session
from ..models import (Anomaly, DailyClosure, JournalLine, LedgerEvent, Product, Purchase, Sale, Shop,
                      ShopMember, StockLot, StockMovement, Supplier)
from ..utils import DomainError, NotFound, Forbidden, canonical_json, money, positive_int, sha256, utcnow
from . import packages, storage
from .common import audit, emit

GENESIS = "0" * 64
ACCOUNTS = {
    "caisse": "Caisse (espèces)", "mobile_money": "Mobile money", "banque": "Banque",
    "clients": "Créances clients", "fournisseurs": "Dettes fournisseurs", "ventes": "Ventes",
    "achats": "Achats de marchandises", "charges": "Charges d'exploitation", "exploitant": "Compte de l'exploitant",
}
TREASURY = {"cash": "caisse", "mobile_money": "mobile_money", "bank": "banque"}
METHODS = {"cash": "Espèces", "mobile_money": "Mobile money (Wave, Orange Money)", "bank": "Banque / virement"}
EVENT_LABELS = {
    "sale": "Vente", "sale_collection": "Encaissement client", "purchase": "Achat", "supplier_payment": "Règlement fournisseur",
    "expense": "Dépense", "owner_withdrawal": "Versement au propriétaire", "owner_contribution": "Apport du propriétaire",
    "transfer": "Transfert entre comptes", "reversal": "Correction / annulation", "stock_adjustment": "Mouvement de stock",
}


def _tz():
    return ZoneInfo(current_app.config.get("TIMEZONE", "Africa/Dakar"))


def local_day_bounds(day):
    """Bornes UTC (naïves) d'une journée locale."""
    tz = _tz()
    start = datetime.combine(day, time.min, tzinfo=tz).astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
    return start, start + timedelta(days=1)


def local_today():
    return datetime.now(_tz()).date()


def require_local(shop):
    if shop.status == "archived":
        raise DomainError("Boutique archivée : les opérations sont figées.")
    if not packages.has_local_management(shop.owner_id):
        raise DomainError("La gestion locale (stocks, ventes, comptabilité) n'est pas active pour cette boutique. "
                          "Le propriétaire peut l'activer depuis Abonnements (10 000 FCFA / mois).")


def _treasury(method):
    if method not in TREASURY:
        raise DomainError("Mode de paiement invalide.")
    return TREASURY[method]


# ------------------------------------------------------------------ journal chaîné
def _event_digest(ev, lines):
    body = {
        "shop": ev.shop_id, "seq": ev.seq, "type": ev.event_type, "label": ev.label, "amount": str(Decimal(ev.amount or 0).quantize(Decimal("0.01"))),
        "payload": ev.payload, "actor": ev.actor_id, "reverses": ev.reverses_id, "at": ev.created_at.isoformat(timespec="seconds"),
        "lines": [[l.account, str(Decimal(l.debit or 0).quantize(Decimal("0.01"))), str(Decimal(l.credit or 0).quantize(Decimal("0.01")))] for l in lines],
    }
    return sha256(ev.prev_hash + canonical_json(body))


def append_event(shop, actor_id, event_type, label, lines, payload=None, reverses_id=None, idempotency_key=None):
    """Ajoute un événement équilibré au journal de la boutique (opération atomique)."""
    if idempotency_key:
        existing = Session.scalar(select(LedgerEvent).where(LedgerEvent.idempotency_key == idempotency_key))
        if existing:
            if existing.shop_id != shop.id:
                raise DomainError("Clé d'idempotence déjà utilisée.")
            return existing, False
    debit = sum((money(l[1]) for l in lines), Decimal("0"))
    credit = sum((money(l[2]) for l in lines), Decimal("0"))
    if debit != credit:
        raise DomainError("Écriture déséquilibrée : opération refusée.")
    if lines and debit <= 0:
        raise DomainError("Le montant doit être positif.")
    # Sérialise les écritures de la boutique (verrou de ligne sous PostgreSQL).
    Session.execute(select(Shop.id).where(Shop.id == shop.id).with_for_update())
    last = Session.scalar(select(LedgerEvent).where(LedgerEvent.shop_id == shop.id).order_by(LedgerEvent.seq.desc()).limit(1))
    ev = LedgerEvent(shop_id=shop.id, seq=(last.seq + 1) if last else 1, event_type=event_type, label=label[:200],
                     amount=debit, payload=payload or {}, actor_id=actor_id, reverses_id=reverses_id,
                     idempotency_key=idempotency_key, prev_hash=last.hash if last else GENESIS,
                     created_at=utcnow().replace(microsecond=0))
    line_objs = [JournalLine(shop_id=shop.id, account=a, debit=money(d), credit=money(c)) for a, d, c in lines]
    ev.hash = _event_digest(ev, line_objs)
    Session.add(ev)
    Session.flush()
    for l in line_objs:
        l.event_id = ev.id
        Session.add(l)
    Session.flush()
    Session.expire(ev, ["lines"])
    emit(f"accounting.{event_type}", shop_id=shop.id, event_id=ev.id, seq=ev.seq, amount=str(debit))
    return ev, True


def verify_chain(shop_id, upto_seq=None):
    """Recalcule toute la chaîne ; retourne la liste des problèmes détectés."""
    problems = []
    q = select(LedgerEvent).where(LedgerEvent.shop_id == shop_id).order_by(LedgerEvent.seq)
    if upto_seq:
        q = q.where(LedgerEvent.seq <= upto_seq)
    prev_hash, expected_seq = GENESIS, 1
    for ev in Session.scalars(q):
        if ev.seq != expected_seq:
            problems.append({"seq": ev.seq, "problem": f"Séquence rompue (attendu {expected_seq})."})
        if ev.prev_hash != prev_hash:
            problems.append({"seq": ev.seq, "problem": "Chaînage rompu : l'empreinte précédente ne correspond pas."})
        if _event_digest(ev, ev.lines) != ev.hash:
            problems.append({"seq": ev.seq, "problem": "Empreinte invalide : l'événement a été modifié."})
        d = sum((Decimal(l.debit) for l in ev.lines), Decimal("0"))
        c = sum((Decimal(l.credit) for l in ev.lines), Decimal("0"))
        if d != c:
            problems.append({"seq": ev.seq, "problem": "Écritures déséquilibrées."})
        prev_hash, expected_seq = ev.hash, ev.seq + 1
    return problems


def balances(shop_id, until=None, since=None):
    q = (select(JournalLine.account, func.coalesce(func.sum(JournalLine.debit), 0), func.coalesce(func.sum(JournalLine.credit), 0))
         .join(LedgerEvent, LedgerEvent.id == JournalLine.event_id).where(JournalLine.shop_id == shop_id))
    if until:
        q = q.where(LedgerEvent.created_at < until)
    if since:
        q = q.where(LedgerEvent.created_at >= since)
    result = {acc: Decimal("0") for acc in ACCOUNTS}
    for account, d, c in Session.execute(q.group_by(JournalLine.account)):
        result[account] = (Decimal(d) - Decimal(c)).quantize(Decimal("0.01"))
    return result


# ------------------------------------------------------------------ stock
def _move_stock(shop, actor_id, product, delta, reason, ref_id=None):
    if not product.track_stock:
        return None
    new_qty = product.stock_quantity + delta
    if new_qty < 0:
        raise DomainError(f"Stock insuffisant pour « {product.name} » (disponible : {product.stock_quantity}).")
    product.stock_quantity = new_qty
    mv = StockMovement(shop_id=shop.id, product_id=product.id, quantity=delta, reason=reason, ref_id=ref_id,
                       actor_id=actor_id, balance_after=new_qty)
    Session.add(mv)
    if delta < 0:
        _consume_lots(product, -delta)
    return mv


# ------------------------------------------------------------------ lots (FIFO)
def _lots(product):
    return Session.scalars(select(StockLot).where(StockLot.product_id == product.id, StockLot.remaining > 0)
                           .order_by(StockLot.received_at, StockLot.id)).all()


def lots_preview(product, qty):
    """[(lot, quantité)] que consommerait une sortie de `qty`, le plus ancien d'abord ; le reste est hors lot."""
    out, left = [], qty
    for lot in _lots(product):
        if left <= 0:
            break
        take = min(lot.remaining, left)
        out.append((lot, take))
        left -= take
    return out


def _consume_lots(product, qty):
    for lot, take in lots_preview(product, qty):
        lot.remaining -= take
    sync_current_price(product)


def sync_current_price(product):
    """Prix de vente et coût courants = ceux du plus ancien lot encore en stock ; au suivant quand il s'épuise."""
    Session.flush()
    lots = _lots(product)
    if lots:
        product.price, product.cost_price = lots[0].sale_price, lots[0].unit_cost


def priced_lines(product, qty):
    """Montant et coût d'une vente de `qty` : lot par lot (le plus ancien d'abord), le reste au prix courant."""
    allocations = lots_preview(product, qty)
    lotted = sum(q for _, q in allocations)
    amount = sum((Decimal(l.sale_price) * q for l, q in allocations), Decimal("0"))
    cost = sum((Decimal(l.unit_cost) * q for l, q in allocations), Decimal("0"))
    amount += Decimal(product.price or 0) * (qty - lotted)
    cost += Decimal(product.cost_price or 0) * (qty - lotted)
    return amount.quantize(Decimal("0.01")), cost.quantize(Decimal("0.01"))


def adjust_stock(shop, user, product, delta, reason):
    if product.shop_id != shop.id:
        raise NotFound("Produit introuvable.")
    delta = int(delta)
    if delta == 0:
        raise DomainError("La variation de stock ne peut pas être nulle.")
    if not product.track_stock:
        raise DomainError("Le suivi de stock est désactivé pour ce produit.")
    ev, _ = append_event(shop, user.id, "stock_adjustment", f"{reason or 'Ajustement'} — {product.name} ({delta:+d})",
                         [], {"product_id": product.id, "delta": delta, "reason": reason})
    _move_stock(shop, user.id, product, delta, "adjustment", ev.id)
    return ev


# ------------------------------------------------------------------ ventes
def record_sale(shop, user, role, form_items, payment_method, amount_paid=None, discount=0,
                customer_name="", customer_phone="", idempotency_key=None, order_id=None):
    require_local(shop)
    if idempotency_key:
        prev = Session.scalar(select(LedgerEvent).where(LedgerEvent.idempotency_key == idempotency_key))
        if prev:
            return Session.scalar(select(Sale).where(Sale.event_id == prev.id)), False
    if not form_items:
        raise DomainError("Ajoutez au moins un article.")
    items, subtotal = [], Decimal("0")
    products = {}
    for item in form_items:
        product = Session.get(Product, item.get("product_id"))
        if not product or product.shop_id != shop.id:
            raise DomainError("Article invalide.")
        qty = positive_int(item.get("quantity"), "Quantité", 1)
        line_total, cost_total = priced_lines(product, qty)  # stock le plus ancien vendu d'abord, à son prix
        unit = (line_total / qty).quantize(Decimal("0.01"))
        if item.get("unit_price") not in (None, "") and role in ("owner", "manager", "admin"):
            unit = money(item["unit_price"])
            line_total = (Decimal(unit) * qty).quantize(Decimal("0.01"))
        items.append({"product_id": product.id, "name": product.name, "quantity": qty, "unit_price": str(unit),
                      "total": str(line_total), "unit_cost": str((cost_total / qty).quantize(Decimal("0.01")))})
        products[product.id] = (product, qty)
        subtotal += line_total
    discount = money(discount or 0)
    if discount > 0 and role == "seller":
        raise Forbidden("Seuls le propriétaire et le gérant peuvent accorder une remise.")
    if discount < 0 or discount > subtotal:
        raise DomainError("Remise invalide.")
    total = subtotal - discount
    if total <= 0:
        raise DomainError("Le total de la vente doit être positif.")
    if payment_method == "credit":
        paid, pay_method = Decimal("0"), None
    else:
        pay_method = payment_method
        paid = total if amount_paid in (None, "") else money(amount_paid)
        if paid < 0 or paid > total:
            raise DomainError("Montant encaissé invalide.")
    credit_part = total - paid
    if credit_part > 0 and not (customer_name or "").strip():
        raise DomainError("Une vente à crédit doit identifier le client.")
    lines = []
    if paid > 0:
        lines.append((_treasury(pay_method), paid, 0))
    if credit_part > 0:
        lines.append(("clients", credit_part, 0))
    lines.append(("ventes", 0, total))
    status = "paid" if credit_part == 0 else ("credit" if paid == 0 else "partial")
    label = f"Vente {', '.join(i['name'] for i in items)[:120]}"
    ev, _ = append_event(shop, user.id, "sale", label, lines,
                         {"items": items, "discount": str(discount), "customer": customer_name, "order_id": order_id},
                         idempotency_key=idempotency_key)
    sale = Sale(shop_id=shop.id, seller_id=user.id, customer_name=(customer_name or "").strip()[:120],
                customer_phone=(customer_phone or "").strip()[:30], items=items, subtotal=subtotal, discount=discount,
                total=total, amount_paid=paid, payment_method=payment_method, payment_status=status, event_id=ev.id)
    Session.add(sale)
    Session.flush()
    for product, qty in products.values():
        _move_stock(shop, user.id, product, -qty, "sale", sale.id)
    emit("sale.completed", shop_id=shop.id, sale_id=sale.id, total=str(total))
    return sale, True


def collect_receivable(shop, user, sale, amount, method):
    require_local(shop)
    amount = money(amount)
    remaining = Decimal(sale.total) - Decimal(sale.amount_paid)
    if sale.status != "completed" or remaining <= 0:
        raise DomainError("Cette vente ne présente aucun reste à encaisser.")
    if amount <= 0 or amount > remaining:
        raise DomainError(f"Montant invalide (reste dû : {remaining}).")
    append_event(shop, user.id, "sale_collection", f"Encaissement client {sale.customer_name}",
                 [(_treasury(method), amount, 0), ("clients", 0, amount)], {"sale_id": sale.id})
    sale.amount_paid = Decimal(sale.amount_paid) + amount
    sale.payment_status = "paid" if sale.amount_paid >= sale.total else "partial"
    return sale


def cancel_sale(shop, user, sale, reason):
    require_local(shop)
    if sale.status != "completed":
        raise DomainError("Vente déjà annulée.")
    if not (reason or "").strip():
        raise DomainError("Indiquez le motif de l'annulation.")
    original = Session.get(LedgerEvent, sale.event_id)
    reverse_event(shop, user, original, reason)
    if Decimal(sale.amount_paid) > Decimal(0):
        # les encaissements ultérieurs sont aussi contre-passés
        for ev in Session.scalars(select(LedgerEvent).where(LedgerEvent.shop_id == shop.id, LedgerEvent.event_type == "sale_collection")):
            if (ev.payload or {}).get("sale_id") == sale.id and not _is_reversed(ev.id):
                reverse_event(shop, user, ev, reason)
    for item in sale.items:
        product = Session.get(Product, item["product_id"])
        if product:
            _move_stock(shop, user.id, product, int(item["quantity"]), "cancel", sale.id)
    sale.status = "cancelled"
    return sale


def _is_reversed(event_id):
    return bool(Session.scalar(select(LedgerEvent.id).where(LedgerEvent.reverses_id == event_id)))


def reverse_event(shop, user, original, reason):
    """Contre-passation : nouvelle écriture inverse, l'originale reste intacte."""
    if not original or original.shop_id != shop.id:
        raise NotFound("Écriture introuvable.")
    if original.event_type in ("reversal", "stock_adjustment"):
        raise DomainError("Cette écriture ne peut pas être contre-passée.")
    if _is_reversed(original.id):
        raise DomainError("Cette écriture a déjà été corrigée.")
    lines = [(l.account, l.credit, l.debit) for l in original.lines]
    ev, _ = append_event(shop, user.id, "reversal", f"Correction de l'écriture n°{original.seq} — {reason}"[:200], lines,
                         {"reason": reason, "original_seq": original.seq}, reverses_id=original.id)
    audit(user.id, "accounting.reversal", "ledger_event", original.id, reason=reason)
    return ev


# ------------------------------------------------------------------ achats, dépenses, versements
def record_purchase(shop, user, supplier_id, form_items, amount_paid, method, note="", invoice_files=None):
    require_local(shop)
    supplier = None
    if supplier_id:
        supplier = Session.get(Supplier, supplier_id)
        if not supplier or supplier.shop_id != shop.id:
            raise DomainError("Fournisseur invalide.")
    items, total = [], Decimal("0")
    restock = []
    for item in form_items:
        qty = positive_int(item.get("quantity"), "Quantité", 1)
        cost = money(item.get("unit_cost"))
        if cost <= 0:
            raise DomainError("Le coût unitaire doit être positif.")
        product = None
        if item.get("product_id"):
            product = Session.get(Product, item["product_id"])
            if not product or product.shop_id != shop.id:
                raise DomainError("Produit invalide.")
        label = product.name if product else (item.get("label") or "").strip()
        if not label:
            raise DomainError("Chaque ligne d'achat doit avoir un produit ou un libellé.")
        line_total = (cost * qty).quantize(Decimal("0.01"))
        total += line_total
        items.append({"product_id": product.id if product else None, "label": label[:120], "quantity": qty,
                      "unit_cost": str(cost), "total": str(line_total)})
        if product:
            restock.append((product, qty, cost))
    if not items:
        raise DomainError("Ajoutez au moins une ligne d'achat.")
    paid = money(amount_paid) if amount_paid not in (None, "") else total
    if paid < 0 or paid > total:
        raise DomainError("Montant payé invalide.")
    lines = [("achats", total, 0)]
    if paid > 0:
        lines.append((_treasury(method), 0, paid))
    if total - paid > 0:
        lines.append(("fournisseurs", 0, total - paid))
    ev, _ = append_event(shop, user.id, "purchase", f"Achat {supplier.name if supplier else ''} — {items[0]['label']}".strip(),
                         lines, {"items": items, "supplier_id": supplier_id})
    purchase = Purchase(shop_id=shop.id, supplier_id=supplier_id or None, items=items, total=total, amount_paid=paid,
                        payment_method=method, note=(note or "")[:255], recorded_by=user.id, event_id=ev.id)
    Session.add(purchase)
    Session.flush()
    files = [storage.save_upload(f, f"invoices/{shop.id}/{purchase.id}", allowed=storage.DOC_EXT, max_mb=12)
             for f in (invoice_files or []) if f and getattr(f, "filename", "")]
    purchase.invoice_files = [f for f in files if f]
    for product, qty, cost in restock:
        product.cost_price = cost
        _move_stock(shop, user.id, product, qty, "purchase", purchase.id)
    emit("purchase.recorded", shop_id=shop.id, purchase_id=purchase.id, total=str(total))
    return purchase


def pay_supplier(shop, user, purchase, amount, method):
    require_local(shop)
    if purchase.status != "validated":
        raise DomainError("Enregistrez d'abord la facture.")
    amount = money(amount)
    remaining = Decimal(purchase.total) - Decimal(purchase.amount_paid)
    if amount <= 0 or amount > remaining:
        raise DomainError(f"Montant invalide (reste à payer : {remaining}).")
    append_event(shop, user.id, "supplier_payment", "Règlement fournisseur",
                 [("fournisseurs", amount, 0), (_treasury(method), 0, amount)], {"purchase_id": purchase.id})
    purchase.amount_paid = Decimal(purchase.amount_paid) + amount
    return purchase


def record_expense(shop, user, label, amount, method, category=""):
    require_local(shop)
    label = (label or "").strip()
    if not label:
        raise DomainError("Libellé de la dépense obligatoire.")
    amount = money(amount)
    return append_event(shop, user.id, "expense", label, [("charges", amount, 0), (_treasury(method), 0, amount)],
                        {"category": category})[0]


def owner_movement(shop, user, kind, amount, method, note="", proof=None):
    """Versement au propriétaire (retrait) ou apport : mouvement entre comptes, pas une vente."""
    require_local(shop)
    if shop.owner_id != user.id:
        raise Forbidden("Seul le propriétaire peut déclarer ses versements.")
    amount = money(amount)
    account = _treasury(method)
    payload = {"note": (note or "")[:255]}
    if proof and getattr(proof, "filename", ""):
        payload["proof"] = storage.save_upload(proof, f"proofs/{shop.id}", allowed=storage.DOC_EXT)
    if kind == "withdrawal":
        bal = balances(shop.id).get(account, Decimal(0))
        if amount > bal:
            raise DomainError(f"Solde insuffisant sur le compte {ACCOUNTS[account]} ({bal} FCFA).")
        lines = [("exploitant", amount, 0), (account, 0, amount)]
        event_type = "owner_withdrawal"
    elif kind == "contribution":
        lines = [(account, amount, 0), ("exploitant", 0, amount)]
        event_type = "owner_contribution"
    else:
        raise DomainError("Type de mouvement invalide.")
    return append_event(shop, user.id, event_type, EVENT_LABELS[event_type] + (f" — {note}" if note else ""),
                        lines, payload)[0]


def transfer(shop, user, source, target, amount):
    require_local(shop)
    a, b = _treasury(source), _treasury(target)
    if a == b:
        raise DomainError("Choisissez deux comptes différents.")
    amount = money(amount)
    return append_event(shop, user.id, "transfer", f"Transfert {ACCOUNTS[a]} → {ACCOUNTS[b]}",
                        [(b, amount, 0), (a, 0, amount)])[0]


def add_supplier(shop, form):
    name = (form.get("name") or "").strip()
    if len(name) < 2:
        raise DomainError("Nom du fournisseur obligatoire.")
    sup = Supplier(shop_id=shop.id, name=name[:120], phone=(form.get("phone") or "").strip()[:30],
                   email=(form.get("email") or "").strip()[:190], notes=(form.get("notes") or "").strip())
    Session.add(sup)
    return sup


# ------------------------------------------------------------------ factures d'achat structurées
PURCHASE_UNITS = ("Carton", "Paquet", "Sac", "Caisse", "Lot", "Vrac", "Bidon", "Palette", "Pièce")


def _draft(shop, purchase):
    if purchase.shop_id != shop.id:
        raise NotFound("Facture introuvable.")
    if purchase.status != "draft":
        raise DomainError("Facture enregistrée : elle ne se modifie plus.")
    require_local(shop)
    return purchase


def new_invoice(shop, user):
    """« Nouvelle facture » : une facture vide s'ouvre ; un brouillon vide déjà ouvert est repris."""
    require_local(shop)
    prev = Session.scalar(select(Purchase).where(Purchase.shop_id == shop.id, Purchase.status == "draft",
                                                 Purchase.recorded_by == user.id, Purchase.supplier_id.is_(None))
                          .order_by(Purchase.created_at.desc()))
    if prev and not prev.items and not prev.invoice_files:
        return prev
    count = Session.scalar(select(func.count()).select_from(Purchase).where(Purchase.shop_id == shop.id)) or 0
    purchase = Purchase(shop_id=shop.id, items=[], total=0, amount_paid=0, payment_method="", status="draft",
                        number=f"ACH-{count + 1:05d}", recorded_by=user.id)
    Session.add(purchase)
    Session.flush()
    return purchase


def invoice_supplier(shop, purchase, form):
    _draft(shop, purchase)
    if (form.get("name") or "").strip():
        sup = add_supplier(shop, form)
        Session.flush()
    else:
        sup = Session.get(Supplier, form.get("supplier_id") or "")
        if not sup or sup.shop_id != shop.id:
            raise NotFound("Fournisseur introuvable.")
    purchase.supplier_id = sup.id
    return sup


def invoice_details(shop, purchase, form):
    _draft(shop, purchase)
    purchase.supplier_reference = (form.get("supplier_reference") or "").strip()[:60]
    purchase.note = (form.get("note") or "").strip()[:255]


def invoice_add_line(shop, purchase, form):
    """Unité d'achat × quantité par unité = quantité en stock (unité de vente) ; prix de vente propre au lot."""
    _draft(shop, purchase)
    product = Session.get(Product, form.get("product_id") or "")
    if not product or product.shop_id != shop.id:
        raise DomainError("Produit invalide.")
    if not product.track_stock:
        raise DomainError("Le suivi de stock est désactivé pour ce produit : activez-le sur sa fiche.")
    packs = positive_int(form.get("pack_count"), "Nombre acheté", 1)
    per = positive_int(form.get("qty_per_unit") or 1, "Quantité par unité d'achat", 1)
    price = money(form.get("price_per_unit"))
    if price <= 0:
        raise DomainError("Prix d'achat invalide.")
    sale_price = money(form.get("sale_price"))
    if sale_price <= 0:
        raise DomainError("Indiquez le prix de vente.")
    unit_label = (form.get("purchase_unit") or "").strip()[:30] or "Unité"
    sale_unit = (form.get("sale_unit") or product.sale_unit or "unité").strip()[:16]
    qty = packs * per
    total = (price * packs).quantize(Decimal("0.01"))
    line = {"product_id": product.id, "label": product.name[:120], "purchase_unit": unit_label, "pack_count": packs,
            "qty_per_unit": per, "quantity": qty, "price_per_unit": str(price), "total": str(total),
            "unit_cost": str((total / qty).quantize(Decimal("0.01"))), "sale_price": str(sale_price),
            "sale_unit": sale_unit, "note": (form.get("note") or "").strip()[:120]}
    purchase.items = list(purchase.items or []) + [line]
    purchase.total = sum((Decimal(i["total"]) for i in purchase.items), Decimal("0"))
    return line


def invoice_remove_line(shop, purchase, index):
    _draft(shop, purchase)
    items = list(purchase.items or [])
    index = int(index)
    if not 0 <= index < len(items):
        raise NotFound("Ligne introuvable.")
    items.pop(index)
    purchase.items = items
    purchase.total = sum((Decimal(i["total"]) for i in items), Decimal("0"))


def invoice_attach(shop, purchase, file):
    if purchase.shop_id != shop.id or purchase.status == "cancelled":
        raise NotFound("Facture introuvable.")
    key = storage.save_upload(file, f"invoices/{shop.id}/{purchase.id}", allowed=storage.DOC_EXT, max_mb=12) \
        if file and getattr(file, "filename", "") else None
    if not key:
        raise DomainError("Choisissez une photo ou un PDF de la facture.")
    purchase.invoice_files = list(purchase.invoice_files or []) + [key]


def invoice_validate(shop, user, purchase, amount_paid, method):
    """Enregistrement : écriture comptable (achats / trésorerie / fournisseurs), un lot par ligne, stock chargé."""
    _draft(shop, purchase)
    if not purchase.supplier_id:
        raise DomainError("Ajoutez le fournisseur de la facture.")
    if not purchase.items:
        raise DomainError("Ajoutez au moins un produit.")
    total = Decimal(purchase.total)
    paid = money(amount_paid) if amount_paid not in (None, "") else total
    if paid < 0 or paid > total:
        raise DomainError("Montant payé invalide.")
    if paid > 0 and method not in METHODS:
        raise DomainError("Mode de paiement invalide.")
    lines = [("achats", total, 0)]
    if paid > 0:
        lines.append((_treasury(method), 0, paid))
    if total - paid > 0:
        lines.append(("fournisseurs", 0, total - paid))
    supplier = Session.get(Supplier, purchase.supplier_id)
    ev, _ = append_event(shop, user.id, "purchase", f"Achat {purchase.number} — {supplier.name}"[:160],
                         lines, {"items": purchase.items, "supplier_id": purchase.supplier_id,
                                 "purchase_id": purchase.id})
    purchase.event_id, purchase.amount_paid, purchase.payment_method = ev.id, paid, method if paid > 0 else ""
    purchase.status = "validated"
    for line in purchase.items:
        product = Session.get(Product, line["product_id"])
        if product is None:
            continue
        if line.get("sale_unit"):
            product.sale_unit = line["sale_unit"]
        Session.add(StockLot(shop_id=shop.id, product_id=product.id, purchase_id=purchase.id,
                             quantity=line["quantity"], remaining=line["quantity"],
                             unit_cost=Decimal(line["unit_cost"]), sale_price=Decimal(line["sale_price"])))
        _move_stock(shop, user.id, product, int(line["quantity"]), "purchase", purchase.id)
        if not any(l for l in _lots(product) if l.purchase_id != purchase.id):
            # Pas de stock plus ancien en lot : le prix de ce lot s'applique tout de suite.
            product.price, product.cost_price = Decimal(line["sale_price"]), Decimal(line["unit_cost"])
        Session.flush()
        sync_current_price(product)
    emit("purchase.recorded", shop_id=shop.id, purchase_id=purchase.id, total=str(total))
    return purchase


def invoice_cancel(shop, purchase):
    _draft(shop, purchase)
    purchase.status = "cancelled"


# ------------------------------------------------------------------ clôtures & anomalies
def _sign(payload):
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, canonical_json(payload).encode(), hashlib.sha256).hexdigest()


def closure_payload(c):
    return {"shop": c.shop_id, "day": c.day.isoformat(), "opening": c.opening, "movements": c.movements,
            "closing": c.closing, "stock": c.stock, "events": c.events_count, "last_seq": c.last_seq,
            "chain": c.chain_hash, "declared_cash": str(c.declared_cash) if c.declared_cash is not None else None}


def verify_closure(c):
    return hmac.compare_digest(c.signature, _sign(closure_payload(c)))


def daily_close(shop, day, declared_cash=None, actor_id="system"):
    existing = Session.scalar(select(DailyClosure).where(DailyClosure.shop_id == shop.id, DailyClosure.day == day))
    if existing:
        return existing, False
    start, end = local_day_bounds(day)
    opening = balances(shop.id, until=start)
    movements = balances(shop.id, since=start, until=end)
    closing = balances(shop.id, until=end)
    problems = []
    for acc in ACCOUNTS:
        if opening[acc] + movements[acc] != closing[acc]:
            problems.append({"problem": f"Solde incohérent sur {ACCOUNTS[acc]}."})
    total = sum(closing.values(), Decimal("0"))
    if total != 0:
        problems.append({"problem": "La balance générale n'est pas équilibrée."})
    events = Session.scalars(select(LedgerEvent).where(LedgerEvent.shop_id == shop.id, LedgerEvent.created_at < end)
                             .order_by(LedgerEvent.seq.desc()).limit(1)).first()
    last_seq = events.seq if events else 0
    problems += verify_chain(shop.id, upto_seq=last_seq or None) if last_seq else []
    day_count = Session.scalar(select(func.count()).select_from(LedgerEvent).where(
        LedgerEvent.shop_id == shop.id, LedgerEvent.created_at >= start, LedgerEvent.created_at < end)) or 0
    # Contrôle du stock : somme des mouvements == stock courant (produits suivis)
    stock = {}
    for product in Session.scalars(select(Product).where(Product.shop_id == shop.id, Product.track_stock.is_(True))):
        moved = Session.scalar(select(func.coalesce(func.sum(StockMovement.quantity), 0)).where(StockMovement.product_id == product.id)) or 0
        stock[product.id] = product.stock_quantity
        if int(moved) != product.stock_quantity:
            problems.append({"problem": f"Stock incohérent pour « {product.name} » : mouvements {moved}, stock {product.stock_quantity}."})
    if declared_cash not in (None, ""):
        declared_cash = money(declared_cash)
        if declared_cash != closing["caisse"]:
            problems.append({"problem": f"Écart de caisse : déclaré {declared_cash}, théorique {closing['caisse']}."})
    else:
        declared_cash = None
    closure = DailyClosure(shop_id=shop.id, day=day, opening={k: str(v) for k, v in opening.items()},
                           movements={k: str(v) for k, v in movements.items()},
                           closing={k: str(v) for k, v in closing.items()}, stock=stock, declared_cash=declared_cash,
                           events_count=day_count, last_seq=last_seq, chain_hash=events.hash if events else GENESIS,
                           signature="", status="anomaly" if problems else "ok")
    closure.signature = _sign(closure_payload(closure))
    Session.add(closure)
    Session.flush()
    if problems:
        raise_anomaly(shop, "daily_closure", f"Clôture du {day:%d/%m/%Y} : {len(problems)} incohérence(s).",
                      {"day": day.isoformat(), "problems": problems})
    emit("accounting.daily_closure", shop_id=shop.id, day=day.isoformat(), status=closure.status, chain=closure.chain_hash)
    audit(actor_id if actor_id != "system" else None, "accounting.daily_closure", "shop", shop.id, day=day.isoformat(), status=closure.status)
    return closure, True


def raise_anomaly(shop, kind, description, details):
    from .messaging import notify
    anomaly = Anomaly(shop_id=shop.id, kind=kind, description=description, details=details)
    Session.add(anomaly)
    Session.flush()
    recipients = {shop.owner_id}
    recipients |= set(Session.scalars(select(ShopMember.user_id).where(ShopMember.shop_id == shop.id, ShopMember.role == "manager",
                                                                       ShopMember.status == "active")).all())
    for uid in filter(None, recipients):
        notify(uid, "accounting", f"Anomalie comptable — {shop.name}", description,
               link=f"/dashboard/boutiques/{shop.id}/comptabilite/anomalies", channels=("inapp", "email"))
    return anomaly


def resolve_anomaly(shop, user, anomaly_id, status, resolution):
    anomaly = Session.get(Anomaly, anomaly_id)
    if not anomaly or anomaly.shop_id != shop.id:
        raise NotFound("Anomalie introuvable.")
    if status not in ("justified", "corrected"):
        raise DomainError("Statut invalide.")
    if len((resolution or "").strip()) < 5:
        raise DomainError("Expliquez la justification ou la correction apportée.")
    anomaly.status, anomaly.resolution = status, resolution.strip()
    anomaly.resolved_by, anomaly.resolved_at = user.id, utcnow()
    audit(user.id, "accounting.anomaly_resolved", "anomaly", anomaly.id, status=status)
    return anomaly


def run_integrity_check(shop, actor):
    problems = verify_chain(shop.id)
    for c in Session.scalars(select(DailyClosure).where(DailyClosure.shop_id == shop.id)):
        if not verify_closure(c):
            problems.append({"problem": f"Signature invalide pour la clôture du {c.day:%d/%m/%Y}."})
    if problems:
        raise_anomaly(shop, "integrity", f"Contrôle d'intégrité : {len(problems)} problème(s) détecté(s).", {"problems": problems})
    audit(actor.id, "accounting.integrity_check", "shop", shop.id, problems=len(problems))
    return problems


# ------------------------------------------------------------------ rapports
def report(shop_id, start_day, end_day):
    """Rapport sur une période (bornes en jours locaux, incluses)."""
    start, _ = local_day_bounds(start_day)
    _, end = local_day_bounds(end_day)
    sales = Session.scalars(select(Sale).where(Sale.shop_id == shop_id, Sale.created_at >= start, Sale.created_at < end)).all()
    done = [s for s in sales if s.status == "completed"]
    revenue = sum((Decimal(s.total) for s in done), Decimal("0"))
    cogs = sum((Decimal(i.get("unit_cost") or 0) * int(i["quantity"]) for s in done for i in s.items), Decimal("0"))
    top = defaultdict(lambda: {"quantity": 0, "total": Decimal("0")})
    for s in done:
        for i in s.items:
            top[i["name"]]["quantity"] += int(i["quantity"])
            top[i["name"]]["total"] += Decimal(i["total"])
    by_day = defaultdict(lambda: Decimal("0"))
    tz = _tz()
    for s in done:
        local = s.created_at.replace(tzinfo=ZoneInfo("UTC")).astimezone(tz).date()
        by_day[local] += Decimal(s.total)
    period = balances(shop_id, since=start, until=end)
    days = []
    d = start_day
    while d <= end_day:
        days.append((d, by_day.get(d, Decimal("0"))))
        d += timedelta(days=1)
    return {
        "sales_count": len(done), "cancelled_count": len(sales) - len(done), "revenue": revenue,
        "collected": sum((Decimal(s.amount_paid) for s in done), Decimal("0")),
        "credit": sum((Decimal(s.total) - Decimal(s.amount_paid) for s in done), Decimal("0")),
        "purchases": period["achats"], "expenses": period["charges"], "owner_withdrawals": period["exploitant"],
        "gross_margin": revenue - cogs, "cogs": cogs,
        "top_products": sorted(top.items(), key=lambda x: x[1]["total"], reverse=True)[:8],
        "days": days, "treasury": {k: period[k] for k in ("caisse", "mobile_money", "banque")},
    }


def recent_events(shop_id, since=None, limit=200, actor_id=None):
    q = select(LedgerEvent).where(LedgerEvent.shop_id == shop_id)
    if since:
        q = q.where(LedgerEvent.created_at >= since)
    if actor_id:
        q = q.where(LedgerEvent.actor_id == actor_id)
    return Session.scalars(q.order_by(LedgerEvent.seq.desc()).limit(limit)).all()


def close_all_shops(day=None):
    """Tâche de minuit : clôture la veille pour toutes les boutiques actives en gestion locale."""
    day = day or (local_today() - timedelta(days=1))
    count = 0
    for shop in Session.scalars(select(Shop).where(Shop.status != "archived")):
        has_events = Session.scalar(select(LedgerEvent.id).where(LedgerEvent.shop_id == shop.id).limit(1))
        if has_events:
            _, created = daily_close(shop, day)
            count += int(created)
    return count


def parse_day(value, default=None):
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise DomainError("Date invalide.")
