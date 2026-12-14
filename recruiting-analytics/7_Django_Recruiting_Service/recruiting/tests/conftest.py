"""Shared fixtures.

pytest-django gives every test function access to a real, migrated test
database automatically (via the db fixture) and rolls back after each test —
the Django-native version of the FastAPI project's in-memory SQLite override.
"""

from datetime import date

import pytest
from rest_framework.test import APIClient

from recruiting.models import Recruiter, Vacancy


@pytest.fixture()
def client():
    return APIClient()


@pytest.fixture()
def recruiters(db):
    r1 = Recruiter.objects.create(
        recruiter_id="R01", recruiter_name="Valentina Rojas", team="Tech", country="Colombia"
    )
    r2 = Recruiter.objects.create(
        recruiter_id="R02", recruiter_name="Mateo Fernandez", team="Tech", country="Argentina"
    )
    return {"R01": r1, "R02": r2}


@pytest.fixture()
def seeded(recruiters):
    """Three filled vacancies for R01 with a deliberately skewed duration.

    Identical fixture to the FastAPI project's: durations are 10, 20 and 90
    days. The 90-day outlier drags the mean to 40 while the median stays at
    20 — exactly the distortion the scorecard is designed to avoid reporting.
    """
    Vacancy.objects.create(
        vacancy_id="V001", client_name="Riverbend", role_title="SDR",
        status="filled", recruiter=recruiters["R01"],
        opened_date=date(2026, 1, 1), filled_date=date(2026, 1, 11),
        monthly_fee_usd=1000.0,
    )
    Vacancy.objects.create(
        vacancy_id="V002", client_name="Harbor", role_title="IT Support",
        status="filled", recruiter=recruiters["R01"],
        opened_date=date(2026, 1, 1), filled_date=date(2026, 1, 21),
        monthly_fee_usd=2000.0,
    )
    Vacancy.objects.create(
        vacancy_id="V003", client_name="Northwind", role_title="Data Engineer",
        status="filled", recruiter=recruiters["R01"],
        opened_date=date(2026, 1, 1), filled_date=date(2026, 4, 1),
        monthly_fee_usd=3000.0,
    )
    Vacancy.objects.create(
        vacancy_id="V004", client_name="Acme", role_title="Recruiter",
        status="open", recruiter=recruiters["R01"],
        opened_date=date(2026, 2, 1),
    )
