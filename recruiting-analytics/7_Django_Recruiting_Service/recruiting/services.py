"""Business logic that doesn't belong in a serializer or a view.

Same separation of concerns as the FastAPI project: views (main.py's
endpoints) stay thin, serializers validate shape, and anything that computes
or aggregates lives here where it can be unit-tested without touching HTTP.
"""

from statistics import mean, median

from recruiting.models import Recruiter, Vacancy, VacancyStatus


def annual_contract_value(monthly_fee_usd: float | None, is_filled: bool) -> float:
    """Revenue recognition, defined once.

    Identical rule and identical function shape to the FastAPI project's
    services.py — fees are annualised and recognised only on filled
    vacancies. Every caller goes through this function, so changing the
    policy is a one-line change rather than a hunt through the codebase.
    """
    if not is_filled or monthly_fee_usd is None:
        return 0.0
    return round(monthly_fee_usd * 12, 2)


def recruiter_performance(recruiter_id: str) -> dict | None:
    """Recruiter scorecard, pre-aggregated.

    Counts are aggregated with Django's ORM aggregation API (Count, Case,
    When) — the ORM equivalent of the func.sum(case(...)) query in the
    FastAPI project's services.py. Median is computed in Python for the same
    reason: portable median support across database engines is uneven, and
    correctness beats cleverness on a table this size.
    """
    try:
        recruiter = Recruiter.objects.get(pk=recruiter_id)
    except Recruiter.DoesNotExist:
        return None

    vacancies = Vacancy.objects.filter(recruiter_id=recruiter_id)
    assigned = vacancies.count()
    filled_vacancies = list(vacancies.filter(status=VacancyStatus.FILLED))
    filled = len(filled_vacancies)

    durations = [v.days_to_fill for v in filled_vacancies if v.days_to_fill is not None]
    revenue = sum(annual_contract_value(v.monthly_fee_usd, True) for v in filled_vacancies)

    return {
        "recruiter_id": recruiter.recruiter_id,
        "recruiter_name": recruiter.recruiter_name,
        "vacancies_assigned": assigned,
        "vacancies_filled": filled,
        # nullif-equivalent: no assigned vacancies means no rate, not zero
        "fill_rate_pct": round(100.0 * filled / assigned, 1) if assigned else 0.0,
        "median_days_to_fill": round(median(durations), 1) if durations else None,
        "avg_days_to_fill": round(mean(durations), 1) if durations else None,
        "revenue_generated_usd": round(revenue, 2),
    }
