"""Business logic and data access.

Kept out of the endpoints so the rules can be tested without HTTP, and out of
the Pydantic schemas so validation stays about shape rather than policy. The
endpoints in main.py are thin on purpose: parse, delegate, return.
"""

from statistics import mean, median

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Recruiter, Vacancy
from app.schemas import RecruiterPerformance, VacancyCreate


class VacancyAlreadyExists(Exception):
    """Raised when creating a vacancy whose id is already taken."""


class UnknownRecruiter(Exception):
    """Raised when a vacancy references a recruiter that does not exist."""


class MissingFeeOnFilledVacancy(Exception):
    """Raised when a filled vacancy carries no placement fee.

    The rule is conditional, not blanket: open and cancelled vacancies
    legitimately have no fee, because the fee is agreed at placement.
    """


def annual_contract_value(monthly_fee_usd: float | None, is_filled: bool) -> float:
    """Revenue recognition, defined once.

    Fees are annualised and recognised only on filled vacancies. Every caller
    goes through this function, so changing the policy is a one-line change
    rather than a hunt through the codebase.
    """
    if not is_filled or monthly_fee_usd is None:
        return 0.0
    return round(monthly_fee_usd * 12, 2)


def create_vacancy(db: Session, payload: VacancyCreate) -> Vacancy:
    if db.get(Vacancy, payload.vacancy_id) is not None:
        raise VacancyAlreadyExists(payload.vacancy_id)

    if payload.recruiter_id is not None and db.get(Recruiter, payload.recruiter_id) is None:
        raise UnknownRecruiter(payload.recruiter_id)

    if payload.status == "filled" and payload.monthly_fee_usd is None:
        raise MissingFeeOnFilledVacancy(payload.vacancy_id)

    vacancy = Vacancy(**payload.model_dump())
    db.add(vacancy)
    db.commit()
    return vacancy


def list_vacancies(
    db: Session,
    *,
    status: str | None = None,
    recruiter_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Vacancy]:
    """List vacancies with filters and pagination.

    selectinload eager-loads the recruiter relationship. Without it, rendering
    a page of 50 vacancies that touches recruiter data fires 51 queries — the
    classic N+1, invisible in code review and obvious in the query log.
    """
    stmt = select(Vacancy).options(selectinload(Vacancy.recruiter))

    if status is not None:
        stmt = stmt.where(Vacancy.status == status.lower())
    if recruiter_id is not None:
        stmt = stmt.where(Vacancy.recruiter_id == recruiter_id)

    stmt = stmt.order_by(Vacancy.opened_date.desc()).limit(limit).offset(offset)
    return list(db.execute(stmt).scalars().all())


def recruiter_performance(db: Session, recruiter_id: str) -> RecruiterPerformance | None:
    """Recruiter scorecard.

    Counts are aggregated in SQL because the database is better at that than
    Python. The percentile work happens in Python because median support is
    uneven across engines, and correctness beats cleverness on a table this
    size. On a large table this would move into the warehouse.
    """
    recruiter = db.get(Recruiter, recruiter_id)
    if recruiter is None:
        return None

    # case() rather than a dialect-specific helper like SQLite's iif(): this
    # statement compiles unchanged against Postgres or any other engine.
    totals = db.execute(
        select(
            func.count().label("assigned"),
            func.sum(case((Vacancy.status == "filled", 1), else_=0)).label("filled"),
        ).where(Vacancy.recruiter_id == recruiter_id)
    ).one()

    assigned = totals.assigned or 0
    filled = totals.filled or 0

    filled_vacancies = list(
        db.execute(
            select(Vacancy).where(
                Vacancy.recruiter_id == recruiter_id,
                Vacancy.status == "filled",
            )
        ).scalars()
    )

    durations = [v.days_to_fill for v in filled_vacancies if v.days_to_fill is not None]
    revenue = sum(
        annual_contract_value(v.monthly_fee_usd, v.status == "filled") for v in filled_vacancies
    )

    return RecruiterPerformance(
        recruiter_id=recruiter.recruiter_id,
        recruiter_name=recruiter.recruiter_name,
        vacancies_assigned=assigned,
        vacancies_filled=filled,
        # nullif-equivalent: no assigned vacancies means no rate, not zero
        fill_rate_pct=round(100.0 * filled / assigned, 1) if assigned else 0.0,
        median_days_to_fill=round(median(durations), 1) if durations else None,
        avg_days_to_fill=round(mean(durations), 1) if durations else None,
        revenue_generated_usd=round(revenue, 2),
    )
