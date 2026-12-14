"""FastAPI application.

Endpoints are thin: parse the request, delegate to the service layer, map
domain exceptions to HTTP status codes. Business rules live in services.py so
they can be tested without spinning up HTTP.
"""

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import services
from app.config import settings
from app.database import Base, engine, get_db
from app.schemas import HealthOut, RecruiterPerformance, VacancyCreate, VacancyOut

app = FastAPI(
    title=settings.app_name,
    description=(
        "Recruiting vacancies API. Demonstrates FastAPI, Pydantic validation, "
        "SQLAlchemy 2.0 and a tested service layer."
    ),
    version="1.0.0",
)

Base.metadata.create_all(bind=engine)


@app.get("/health", response_model=HealthOut, tags=["ops"])
def health(db: Session = Depends(get_db)) -> HealthOut:
    """Liveness probe that actually touches the database.

    A health check that only proves the process is running will report healthy
    while every request fails on a dead connection.
    """
    try:
        db.execute(text("SELECT 1"))
        return HealthOut(status="ok", database="reachable")
    except Exception:
        raise HTTPException(status_code=503, detail="database unreachable")


@app.post(
    "/vacancies",
    response_model=VacancyOut,
    status_code=status.HTTP_201_CREATED,
    tags=["vacancies"],
)
def create_vacancy(payload: VacancyCreate, db: Session = Depends(get_db)) -> VacancyOut:
    """Create a vacancy.

    Pydantic has already rejected anything malformed before this runs, so the
    only failures left are the business ones.
    """
    try:
        vacancy = services.create_vacancy(db, payload)
    except services.VacancyAlreadyExists:
        raise HTTPException(status_code=409, detail=f"vacancy {payload.vacancy_id} already exists")
    except services.UnknownRecruiter:
        raise HTTPException(status_code=422, detail=f"unknown recruiter {payload.recruiter_id}")
    except services.MissingFeeOnFilledVacancy:
        raise HTTPException(
            status_code=422,
            detail="a filled vacancy must carry a monthly fee",
        )
    return VacancyOut.model_validate(vacancy)


@app.get("/vacancies", response_model=list[VacancyOut], tags=["vacancies"])
def list_vacancies(
    status_filter: str | None = Query(default=None, alias="status"),
    recruiter_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[VacancyOut]:
    """List vacancies, filtered and paginated.

    The limit is capped at 200 rather than left open — an unbounded list
    endpoint is fine in development and a problem in production.
    """
    rows = services.list_vacancies(
        db, status=status_filter, recruiter_id=recruiter_id, limit=limit, offset=offset
    )
    return [VacancyOut.model_validate(r) for r in rows]


@app.get("/vacancies/{vacancy_id}", response_model=VacancyOut, tags=["vacancies"])
def get_vacancy(vacancy_id: str, db: Session = Depends(get_db)) -> VacancyOut:
    from app.models import Vacancy

    vacancy = db.get(Vacancy, vacancy_id)
    if vacancy is None:
        raise HTTPException(status_code=404, detail=f"vacancy {vacancy_id} not found")
    return VacancyOut.model_validate(vacancy)


@app.get(
    "/recruiters/{recruiter_id}/performance",
    response_model=RecruiterPerformance,
    tags=["analytics"],
)
def recruiter_performance(recruiter_id: str, db: Session = Depends(get_db)) -> RecruiterPerformance:
    """Recruiter scorecard, pre-aggregated server-side.

    The consumer gets a finished answer rather than raw rows to aggregate
    themselves — which is what keeps two clients from computing the same
    metric two different ways.
    """
    result = services.recruiter_performance(db, recruiter_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"recruiter {recruiter_id} not found")
    return result
