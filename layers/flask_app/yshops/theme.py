"""Personnalisation des couleurs de la page publique de chaque boutique.

Le commerçant choisit une couleur principale, une couleur d'accent, un style de
fond et un arrondi. Le serveur valide strictement les valeurs (aucune chaîne libre
n'est injectée dans le CSS), calcule une palette complète et choisit
automatiquement une couleur de texte lisible (contraste WCAG).
"""
import colorsys
import re

from .utils import DomainError

HEX_RE = re.compile(r"^#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")

PLATFORM_BLUE = "#1d5bd6"

DEFAULT_THEME = {
    "primary": PLATFORM_BLUE,
    "accent": "#f59e0b",
    "surface": "light",   # light | tinted | dark
    "radius": "soft",     # square | soft | round
}

SURFACES = {"light": "Clair", "tinted": "Teinté", "dark": "Sombre"}
RADII = {"square": ("Carré", "4px"), "soft": ("Doux", "12px"), "round": ("Arrondi", "22px")}

PRESETS = [
    {"name": "Bleu Y-Shops", "primary": "#1d5bd6", "accent": "#f59e0b"},
    {"name": "Océan", "primary": "#0e7490", "accent": "#f97316"},
    {"name": "Nuit", "primary": "#1e3a8a", "accent": "#38bdf8"},
    {"name": "Savane", "primary": "#b45309", "accent": "#15803d"},
    {"name": "Forêt", "primary": "#15803d", "accent": "#facc15"},
    {"name": "Hibiscus", "primary": "#be123c", "accent": "#fbbf24"},
    {"name": "Lavande", "primary": "#6d28d9", "accent": "#f472b6"},
    {"name": "Ardoise", "primary": "#334155", "accent": "#22d3ee"},
]


def normalize_hex(value, field="Couleur"):
    match = HEX_RE.match((value or "").strip())
    if not match:
        raise DomainError(f"{field} invalide : utilisez un code hexadécimal comme #1d5bd6.")
    code = match.group(1).lower()
    if len(code) == 3:
        code = "".join(c * 2 for c in code)
    return "#" + code


def _rgb(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(c))):02x}" for c in rgb)


def _mix(c1, c2, weight):
    """weight = part de c2."""
    a, b = _rgb(c1), _rgb(c2)
    return _hex(tuple(a[i] * (1 - weight) + b[i] * weight for i in range(3)))


def luminance(hex_color):
    def channel(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(c) for c in _rgb(hex_color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(c1, c2):
    l1, l2 = sorted((luminance(c1), luminance(c2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def readable_on(bg):
    """Texte blanc ou quasi noir, selon le meilleur contraste."""
    return "#ffffff" if contrast(bg, "#ffffff") >= contrast(bg, "#0b1220") else "#0b1220"


def ensure_contrast(color, bg, minimum=4.5):
    """Assombrit/éclaircit une couleur jusqu'à obtenir un contraste suffisant sur bg."""
    target = "#000000" if luminance(bg) > 0.4 else "#ffffff"
    current = color
    step = 0
    while contrast(current, bg) < minimum and step < 20:
        step += 1
        current = _mix(color, target, step * 0.05)
    return current


def palette(primary):
    shades = {}
    for key, weight in ((50, 0.92), (100, 0.84), (200, 0.68), (300, 0.5), (400, 0.25)):
        shades[key] = _mix(primary, "#ffffff", weight)
    shades[500] = primary
    for key, weight in ((600, 0.15), (700, 0.32), (800, 0.48), (900, 0.62)):
        shades[key] = _mix(primary, "#000000", weight)
    return shades


def clean_theme(form):
    theme = dict(DEFAULT_THEME)
    theme["primary"] = normalize_hex(form.get("primary") or DEFAULT_THEME["primary"], "Couleur principale")
    theme["accent"] = normalize_hex(form.get("accent") or DEFAULT_THEME["accent"], "Couleur d'accent")
    surface = form.get("surface") or DEFAULT_THEME["surface"]
    radius = form.get("radius") or DEFAULT_THEME["radius"]
    if surface not in SURFACES:
        raise DomainError("Style de fond invalide.")
    if radius not in RADII:
        raise DomainError("Arrondi invalide.")
    theme["surface"], theme["radius"] = surface, radius
    return theme


def css_variables(theme):
    """Variables CSS de la page boutique (valeurs validées uniquement)."""
    t = dict(DEFAULT_THEME)
    t.update({k: v for k, v in (theme or {}).items() if k in DEFAULT_THEME})
    try:
        primary = normalize_hex(t["primary"])
        accent = normalize_hex(t["accent"])
    except DomainError:
        primary, accent = DEFAULT_THEME["primary"], DEFAULT_THEME["accent"]
    shades = palette(primary)
    surface = t["surface"] if t["surface"] in SURFACES else "light"
    radius = RADII.get(t["radius"], RADII["soft"])[1]

    if surface == "dark":
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in _rgb(primary)))
        bg = _hex(tuple(c * 255 for c in colorsys.hls_to_rgb(h, 0.08, min(s, 0.45))))
        card = _hex(tuple(c * 255 for c in colorsys.hls_to_rgb(h, 0.13, min(s, 0.4))))
        text, muted, border = "#eef2fb", "#a9b4c8", _mix(card, "#ffffff", 0.12)
    elif surface == "tinted":
        bg, card = shades[50], "#ffffff"
        text, muted, border = "#0b1220", "#4b5567", shades[100]
    else:
        bg, card = "#f6f8fc", "#ffffff"
        text, muted, border = "#0b1220", "#4b5567", "#e3e8f2"

    link = ensure_contrast(primary, card)
    variables = {
        "--shop-primary": primary,
        "--shop-primary-contrast": readable_on(primary),
        "--shop-primary-soft": shades[100] if surface != "dark" else _mix(card, primary, 0.3),
        "--shop-primary-strong": shades[700],
        "--shop-accent": accent,
        "--shop-accent-contrast": readable_on(accent),
        "--shop-link": link,
        "--shop-bg": bg,
        "--shop-card": card,
        "--shop-text": text,
        "--shop-muted": muted,
        "--shop-border": border,
        "--shop-radius": radius,
        "--shop-hero-from": shades[600],
        "--shop-hero-to": shades[900],
        "--shop-hero-text": readable_on(shades[700]),
    }
    return "; ".join(f"{k}: {v}" for k, v in variables.items())
