"""Envoi d'emails transactionnels (Cons Mail) et de SMS.

Sans configuration SMTP, les messages sont écrits dans le journal applicatif
(et dans storage/outbox_mail.log) : le développement reste possible sans compte mail.
"""
import logging
import os
import smtplib
import ssl
import threading
from email.message import EmailMessage

from flask import current_app, render_template

log = logging.getLogger("yshops.mail")
_file_lock = threading.Lock()


def _dev_log(kind, to, subject, body):
    log.warning("[%s non envoyé – mode dev] à=%s sujet=%s", kind, to, subject)
    path = os.path.join(current_app.config["STORAGE_PATH"], "outbox_mail.log")
    with _file_lock, open(path, "a", encoding="utf-8") as fh:
        fh.write(f"--- {kind} → {to}\nSujet : {subject}\n{body}\n\n")


def send_email(to, subject, template, **context):
    cfg = current_app.config
    html = render_template(f"emails/{template}.html", subject=subject, **context)
    text = context.get("text") or subject
    if not cfg.get("MAIL_SERVER") or not cfg.get("MAIL_USERNAME") or not cfg.get("MAIL_PASSWORD") or cfg.get("TESTING"):
        _dev_log("EMAIL", to, subject, context.get("link") or text)
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg.get("MAIL_DEFAULT_SENDER") or cfg["MAIL_USERNAME"]
    msg["To"] = to
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    try:
        if cfg.get("MAIL_USE_SSL"):
            with smtplib.SMTP_SSL(cfg["MAIL_SERVER"], cfg["MAIL_PORT"], context=ssl.create_default_context(), timeout=20) as s:
                s.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
                s.send_message(msg)
        else:
            with smtplib.SMTP(cfg["MAIL_SERVER"], cfg["MAIL_PORT"], timeout=20) as s:
                if cfg.get("MAIL_USE_TLS"):
                    s.starttls(context=ssl.create_default_context())
                s.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
                s.send_message(msg)
        return True
    except Exception as exc:  # l'échec d'envoi ne doit pas casser l'opération métier
        log.error("Échec d'envoi email à %s : %s", to, exc)
        return False


def send_sms(phone, text):
    """Aucun fournisseur SMS n'est encore retenu : journalisation uniquement."""
    if not phone:
        return False
    _dev_log("SMS", phone, text[:60], text)
    return False
