"""Accès base de données : SQLAlchemy 2.0, une session par requête."""
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, scoped_session, sessionmaker


class Base(DeclarativeBase):
    pass


_engine = None
Session = scoped_session(sessionmaker(autoflush=True, expire_on_commit=False))


def init_engine(url, echo=False):
    global _engine
    kwargs = {"echo": echo, "future": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs.update(pool_pre_ping=True, pool_size=10, max_overflow=20)
    _engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(_engine, "connect")
        def _fk_on(dbapi_conn, _record):  # pragma: no cover - trivial
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()
    Session.remove()
    Session.configure(bind=_engine)
    return _engine


def get_engine():
    return _engine


def create_all():
    from . import models  # noqa: F401  (enregistre les tables)
    Base.metadata.create_all(_engine)


@contextmanager
def startup_lock(key=7_202_612):
    """Sérialise l'initialisation (tables, admin, démo) entre processus concurrents.

    Plusieurs workers gunicorn et le worker de tâches démarrent en même temps :
    sur PostgreSQL, un verrou consultatif évite les créations en double.
    """
    if _engine is None or _engine.dialect.name != "postgresql":
        yield
        return
    with _engine.connect() as conn:
        conn.execute(text("SELECT pg_advisory_lock(:k)"), {"k": key})
        conn.commit()
        try:
            yield
        finally:
            conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": key})
            conn.commit()


def drop_all():
    from . import models  # noqa: F401
    Base.metadata.drop_all(_engine)


@contextmanager
def transaction():
    """Bloc transactionnel : commit si succès, rollback sinon."""
    session = Session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
