"""Pydantic schemas — the API contract.

These validate shape and type at the boundary: is the field present, is it the
right type, is the value in the allowed set. Rules that depend on other data
live in services.py, not here — putting a database lookup inside a validator
couples the schema to the persistence layer and makes both harder to test.
"""

from datetime import date
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class VacancyStatus(str, Enum):
    OPEN = "open"
    FILLED = "filled"
    CANCELLED = "cancelled"


class VacancyCreate(BaseModel):
    vacancy_id: str = Field(min_length=2, max_length=20, examples=["V0001"])
    client_name: str = Field(min_length=1, max_length=160)
    role_title: str = Field(min_length=1, max_length=160)
    status: VacancyStatus
    recruiter_id: str | None = None
    opened_date: date
    filled_date: date | None = None
    monthly_fee_usd: float | None = Field(default=None, ge=0)

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, v: object) -> object:
        """Accept 'Filled', ' FILLED ' and 'filled' as the same thing.

        Source systems are inconsistent about casing. Normalising here means no
        downstream code has to defend against it.
        """
        return v.strip().lower() if isinstance(v, str) else v


class VacancyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    vacancy_id: str
    client_name: str
    role_title: str
    status: str
    recruiter_id: str | None
    opened_date: date
    filled_date: date | None
    monthly_fee_usd: float | None
    days_to_fill: int | None


class RecruiterPerformance(BaseModel):
    """Pre-aggregated recruiter scorecard.

    Median is the headline metric rather than average: a handful of
    hard-to-fill roles skews the mean and makes strong recruiters look slow.
    The average is returned alongside so the two can be compared rather than
    argued about.
    """

    recruiter_id: str
    recruiter_name: str
    vacancies_assigned: int
    vacancies_filled: int
    fill_rate_pct: float
    median_days_to_fill: float | None
    avg_days_to_fill: float | None
    revenue_generated_usd: float


class HealthOut(BaseModel):
    status: str
    database: str
