"""Test fixtures.

The database dependency is overridden with a throwaway in-memory SQLite
instance. That override is the reason dependency injection is worth using:
the endpoints are exercised for real, with no production database involved and
no mocking of application code.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Recruiter, Vacancy


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # keep one connection so :memory: survives
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = TestingSession()

    session.add(Recruiter(recruiter_id="R01", recruiter_name="Valentina Rojas", team="Tech", country="Colombia"))
    session.add(Recruiter(recruiter_id="R02", recruiter_name="Mateo Fernandez", team="Tech", country="Argentina"))
    session.commit()

    yield session
    session.close()


@pytest.fixture()
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def seeded(db_session):
    """Three filled vacancies for R01 with a deliberately skewed duration.

    Durations are 10, 20 and 90 days. The 90-day outlier is the point: it drags
    the mean to 40 while the median stays at 20, which is exactly the
    distortion the scorecard is designed to avoid reporting.
    """
    rows = [
        Vacancy(
            vacancy_id="V001", client_name="Riverbend", role_title="SDR",
            status="filled", recruiter_id="R01",
            opened_date=date(2026, 1, 1), filled_date=date(2026, 1, 11),
            monthly_fee_usd=1000.0,
        ),
        Vacancy(
            vacancy_id="V002", client_name="Harbor", role_title="IT Support",
            status="filled", recruiter_id="R01",
            opened_date=date(2026, 1, 1), filled_date=date(2026, 1, 21),
            monthly_fee_usd=2000.0,
        ),
        Vacancy(
            vacancy_id="V003", client_name="Northwind", role_title="Data Engineer",
            status="filled", recruiter_id="R01",
            opened_date=date(2026, 1, 1), filled_date=date(2026, 4, 1),
            monthly_fee_usd=3000.0,
        ),
        Vacancy(
            vacancy_id="V004", client_name="Acme", role_title="Recruiter",
            status="open", recruiter_id="R01",
            opened_date=date(2026, 2, 1),
        ),
    ]
    db_session.add_all(rows)
    db_session.commit()
    return rows
