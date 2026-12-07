"""Formulaires en AJAX : redirection convertie en JSON (erreur affichée sur place, sinon succès puis rechargement)."""
from conftest import login

XHR = {"X-Requested-With": "XMLHttpRequest", "Accept": "application/json, text/html;q=0.9"}


def test_ajax_success_and_error(app, make_user, make_shop):
    u = make_user()
    shop = make_shop(u)
    client = app.test_client()
    login(client, u)
    url = f"/dashboard/boutiques/{shop.id}/apparence"
    ok = client.post(url, data={"primary": "#112233", "accent": "#445566"}, headers=XHR)
    data = ok.get_json()
    assert ok.status_code == 200 and data["ok"] and data["redirect"] and data["notify"]
    bad = client.post(url, data={"primary": "javascript:x", "accent": "#000000"}, headers=XHR)
    payload = bad.get_json()
    assert payload and payload["ok"] is False
    assert (payload.get("messages") or [{}])[0].get("category", "error") == "error" or payload.get("error")
    # Sans AJAX : comportement classique (redirection).
    assert client.post(url, data={"primary": "#112233", "accent": "#445566"}).status_code in (302, 303)
