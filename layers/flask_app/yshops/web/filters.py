from datetime import datetime
from zoneinfo import ZoneInfo

from flask import g, url_for
from markupsafe import Markup, escape

from ..theme import css_variables
from ..utils import fcfa, utcnow


def register(app):
    tz = ZoneInfo(app.config.get("TIMEZONE", "Africa/Dakar"))

    @app.template_filter("fcfa")
    def _fcfa(value):
        return fcfa(value or 0)

    @app.template_filter("dt")
    def _dt(value, fmt="%d/%m/%Y %H:%M"):
        if not value:
            return "—"
        if isinstance(value, str):
            value = datetime.fromisoformat(value)
        if isinstance(value, datetime):
            value = value.replace(tzinfo=ZoneInfo("UTC")).astimezone(tz) if value.tzinfo is None else value.astimezone(tz)
        return value.strftime(fmt)

    @app.template_filter("media")
    def _media(key):
        return url_for("public.media", key=key) if key else ""

    @app.template_filter("nl2br")
    def _nl2br(text):
        return Markup("<br>".join(escape(text or "").split("\n")))

    @app.template_filter("shop_css")
    def _shop_css(theme):
        return css_variables(theme)

    @app.template_filter("initials")
    def _initials(name):
        parts = [p for p in (name or "?").replace("-", " ").split() if p]
        return "".join(p[0] for p in parts[:2]).upper() or "?"

    from ..socle import senegal
    _senegal_options = senegal.as_options()

    @app.context_processor
    def inject():
        from ..services.messaging import unread_count
        user = getattr(g, "user", None)
        from ..services import transit
        return {"current_user": user, "unread_notifications": unread_count(user.id) if user else 0,
                "now": utcnow(), "senegal_options": _senegal_options, "transit_ok": transit.configured(),
                "commune_label": senegal.label}
