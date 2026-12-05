"""Notifications (historique + canaux) et messagerie interne."""
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..db import Session
from ..models import Conversation, ConversationParticipant, Message, Notification, User
from ..utils import DomainError, Forbidden, NotFound, utcnow
from . import mailer

CATEGORIES = {
    "commerce": "Commerciale", "order": "Commande", "share": "Partage", "security": "Sécurité",
    "accounting": "Comptabilité", "subscription": "Abonnement", "finance": "Financière",
    "gpu": "GPU", "admin": "Administrative", "message": "Message",
}


def notify(user_id, category, title, body="", link="", channels=("inapp",), dedup_key=None):
    """Crée une notification (historique) et la diffuse sur les canaux demandés."""
    user = Session.get(User, user_id)
    if not user:
        return None
    notif = Notification(user_id=user_id, category=category, title=title, body=body, link=link,
                         channels=list(channels), dedup_key=dedup_key)
    session = Session()
    if dedup_key:
        try:
            with session.begin_nested():
                session.add(notif)
                session.flush()
        except IntegrityError:
            return None  # déjà notifié
    else:
        session.add(notif)
    if "email" in channels and user.email:
        mailer.send_email(user.email, title, "notification", title=title, body=body, link=link, text=body)
    if "sms" in channels and user.phone:
        mailer.send_sms(user.phone, f"Y-Shops : {title}. {body}"[:300])
    return notif


def unread_count(user_id):
    return Session.scalar(select(func.count()).select_from(Notification)
                          .where(Notification.user_id == user_id, Notification.read_at.is_(None))) or 0


def list_notifications(user_id, limit=100):
    return Session.scalars(select(Notification).where(Notification.user_id == user_id)
                           .order_by(Notification.created_at.desc()).limit(limit)).all()


def mark_all_read(user_id):
    for n in Session.scalars(select(Notification).where(Notification.user_id == user_id, Notification.read_at.is_(None))):
        n.read_at = utcnow()


# ------------------------------------------------------------------ messagerie
def start_conversation(sender, recipient_ids, subject, body, context_type="", context_id=""):
    body = (body or "").strip()
    subject = (subject or "").strip() or "Nouvelle conversation"
    if not body:
        raise DomainError("Le message est vide.")
    recipients = [uid for uid in dict.fromkeys(recipient_ids) if uid and uid != sender.id]
    if not recipients:
        raise DomainError("Destinataire invalide.")
    for uid in recipients:
        if not Session.get(User, uid):
            raise NotFound("Destinataire introuvable.")
    conv = Conversation(subject=subject[:200], context_type=context_type, context_id=context_id or "")
    Session.add(conv)
    Session.flush()
    for uid in [sender.id] + recipients:
        Session.add(ConversationParticipant(conversation_id=conv.id, user_id=uid,
                                            last_read_at=utcnow() if uid == sender.id else None))
    Session.flush()
    post_message(sender, conv.id, body)
    return conv


def _participant(conv_id, user_id):
    return Session.scalar(select(ConversationParticipant).where(
        ConversationParticipant.conversation_id == conv_id, ConversationParticipant.user_id == user_id))


def post_message(sender, conv_id, body):
    body = (body or "").strip()
    if not body:
        raise DomainError("Le message est vide.")
    conv = Session.get(Conversation, conv_id)
    if not conv:
        raise NotFound("Conversation introuvable.")
    me = _participant(conv_id, sender.id)
    if not me:
        raise Forbidden("Vous ne participez pas à cette conversation.")
    msg = Message(conversation_id=conv_id, sender_id=sender.id, body=body[:5000])
    Session.add(msg)
    conv.updated_at = utcnow()
    me.last_read_at = utcnow()
    for p in conv.participants:
        if p.user_id != sender.id:
            notify(p.user_id, "message", f"Nouveau message de {sender.pseudo}", conv.subject,
                   link=f"/dashboard/messages/{conv_id}")
    return msg


def list_conversations(user_id):
    rows = Session.scalars(select(Conversation).join(ConversationParticipant)
                           .where(ConversationParticipant.user_id == user_id)
                           .order_by(Conversation.updated_at.desc())).all()
    result = []
    for conv in rows:
        me = next(p for p in conv.participants if p.user_id == user_id)
        others = [p.user for p in conv.participants if p.user_id != user_id]
        unread = conv.updated_at and (me.last_read_at is None or me.last_read_at < conv.updated_at)
        result.append({"conv": conv, "others": others, "unread": bool(unread)})
    return result


def open_conversation(user_id, conv_id):
    conv = Session.get(Conversation, conv_id)
    if not conv:
        raise NotFound("Conversation introuvable.")
    me = _participant(conv_id, user_id)
    if not me:
        raise Forbidden("Accès refusé.")
    me.last_read_at = utcnow()
    messages = Session.scalars(select(Message).where(Message.conversation_id == conv_id)
                               .order_by(Message.created_at)).all()
    return conv, messages
