import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from werkzeug.security import generate_password_hash  # noqa: E402

from yshops import create_app  # noqa: E402
from yshops.db import Session, drop_all, create_all  # noqa: E402
from yshops.models import User  # noqa: E402
from yshops.utils import utcnow  # noqa: E402

PASSWORD = "Secret123"


@pytest.fixture()
def app(tmp_path):
    app = create_app(TESTING=True, SECRET_KEY="t" * 40, STORAGE_PATH=str(tmp_path),
                     DATABASE_URL=f"sqlite:///{tmp_path}/test.sqlite3", SEED_DEMO=False,
                     WTF_CSRF_ENABLED=False, PAYMENT_PROVIDER="simulation",
                     ADMIN_USER="", ADMIN_PASSWORD="", ADMIN_EMAIL="", PUBLIC_BASE_URL="http://test")
    from yshops.web import helpers
    for limiter in (helpers.auth_limiter, helpers.login_account_limiter, helpers.login_ip_limiter):
        limiter.hits.clear()
    with app.app_context():
        drop_all()
        create_all()
        yield app
        Session.remove()


@pytest.fixture()
def make_user(app):
    counter = {"n": 0}

    def _make(pseudo=None, account_type="merchant", is_admin=False):
        counter["n"] += 1
        pseudo = pseudo or f"user{counter['n']}"
        u = User(email=f"{pseudo}@example.com", pseudo=pseudo, first_name="Prénom", last_name="Nom",
                 phone="+221770000000", password_hash=generate_password_hash(PASSWORD),
                 account_type=account_type, is_admin=is_admin, email_verified_at=utcnow())
        Session.add(u)
        Session.commit()
        return u
    return _make


@pytest.fixture()
def make_shop(app):
    from yshops.services import shops

    def _make(user, name="Boutique Test"):
        shop = shops.create_shop(user, {"name": name, "kind": "boutique",
                                        "description": "Une boutique de test bien décrite.",
                                        "region": "Dakar", "department": "Dakar", "commune_code": "DAK-MEDINA",
                                        "address": "Rue 6 x 11, Médina"}, {}, "http://test")
        Session.commit()
        return shop
    return _make


def login(client, user):
    return client.post("/connexion", data={"identifier": user.pseudo, "password": PASSWORD}, follow_redirects=False)
