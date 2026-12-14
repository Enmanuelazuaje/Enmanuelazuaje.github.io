"""ORM models — the persistence shape.

This is the same domain as the FastAPI project's app/models.py, ported
term-for-term so the two are easy to compare side by side:

    SQLAlchemy                        Django
    ---------------------------       ---------------------------
    Mapped[str] = mapped_column(...)  models.CharField(...)
    ForeignKey("recruiters.id")       models.ForeignKey(..., on_delete=...)
    a @property for a computed value  a @property — this one didn't change

The one real difference: Django forces on_delete to be an explicit decision
on every ForeignKey. SQLAlchemy lets you skip it, which is arguably worse.
"""

from django.db import models


class Recruiter(models.Model):
    recruiter_id = models.CharField(max_length=10, primary_key=True)
    recruiter_name = models.CharField(max_length=120)
    team = models.CharField(max_length=60)
    country = models.CharField(max_length=60)

    def __str__(self) -> str:
        return f"{self.recruiter_name} ({self.recruiter_id})"


class VacancyStatus(models.TextChoices):
    """Django's enum pattern for a constrained CharField.

    The DRF equivalent of the FastAPI project's VacancyStatus(str, Enum) in
    schemas.py — same idea, expressed as Django's TextChoices so it plugs
    directly into a CharField's `choices` and into the admin site as a
    dropdown for free.
    """

    OPEN = "open", "Open"
    FILLED = "filled", "Filled"
    CANCELLED = "cancelled", "Cancelled"


class Vacancy(models.Model):
    vacancy_id = models.CharField(max_length=20, primary_key=True)
    client_name = models.CharField(max_length=160)
    role_title = models.CharField(max_length=160)
    status = models.CharField(max_length=20, choices=VacancyStatus.choices, db_index=True)

    recruiter = models.ForeignKey(
        Recruiter,
        related_name="vacancies",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    opened_date = models.DateField()
    filled_date = models.DateField(null=True, blank=True)

    # Null until the vacancy is filled — same conditional rule as the FastAPI
    # project and the dbt project: the fee is agreed at placement, so an open
    # or cancelled vacancy legitimately has none. Enforced in the serializer,
    # not as a blanket non-nullable column.
    monthly_fee_usd = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ["-opened_date"]

    def __str__(self) -> str:
        return f"{self.vacancy_id} — {self.role_title} @ {self.client_name}"

    @property
    def days_to_fill(self) -> int | None:
        """Null rather than zero for an unfilled vacancy.

        Identical property to the FastAPI model. Zero would quietly flatter
        every average computed on top of it.
        """
        if self.filled_date is None:
            return None
        return (self.filled_date - self.opened_date).days
