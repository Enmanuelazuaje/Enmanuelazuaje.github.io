"""Engine, session factory and the session dependency."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    """Session dependency.

    Declared as a dependency rather than constructed inside each endpoint so
    tests can override it with a throwaway database. The try/finally is the
    point: the session closes whether the request succeeded or raised.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
