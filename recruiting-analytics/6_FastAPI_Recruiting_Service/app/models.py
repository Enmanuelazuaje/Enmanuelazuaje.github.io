"""SQLAlchemy ORM models — the persistence shape.

Deliberately separate from the Pydantic schemas in schemas.py. The API contract
and the database schema change for different reasons and at different times;
coupling them means every storage decision leaks into the public interface.
"""

from datetime import date

from sqlalchemy import Date, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Recruiter(Base):
    __tablename__ = "recruiters"

    recruiter_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    recruiter_name: Mapped[str] = mapped_column(String(120))
    team: Mapped[str] = mapped_column(String(60))
    country: Mapped[str] = mapped_column(String(60))

    vacancies: Mapped[list["Vacancy"]] = relationship(back_populates="recruiter")


class Vacancy(Base):
    __tablename__ = "vacancies"

    vacancy_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    client_name: Mapped[str] = mapped_column(String(160))
    role_title: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(20), index=True)

    recruiter_id: Mapped[str | None] = mapped_column(
        ForeignKey("recruiters.recruiter_id"), index=True, default=None
    )

    opened_date: Mapped[date] = mapped_column(Date)
    filled_date: Mapped[date | None] = mapped_column(Date, default=None)

    # Null until the vacancy is filled: the fee is agreed at placement, so an
    # open or cancelled vacancy legitimately has none. Enforced conditionally
    # in the service layer rather than as a blanket NOT NULL.
    monthly_fee_usd: Mapped[float | None] = mapped_column(Float, default=None)

    recruiter: Mapped["Recruiter | None"] = relationship(back_populates="vacancies")

    @property
    def days_to_fill(self) -> int | None:
        """Null rather than zero for unfilled vacancies.

        An open role has no time-to-fill. Defaulting it to zero would quietly
        flatter every average built on top of it.
        """
        if self.filled_date is None:
            return None
        return (self.filled_date - self.opened_date).days
