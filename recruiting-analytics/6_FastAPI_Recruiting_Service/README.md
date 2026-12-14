# FastAPI Recruiting Service

A small production-shaped REST API over the recruiting domain used across this
portfolio: FastAPI, Pydantic v2 validation, SQLAlchemy 2.0, a tested service
layer, and CI that blocks a merge when a business rule breaks.

```bash
pip install -r requirements.txt
pytest                                  # 20 passed
uvicorn app.main:app --reload           # http://127.0.0.1:8000/docs
```

Interactive OpenAPI documentation is generated from the type hints at `/docs`.

---

## Why this exists

The [dbt project](../5_dbt_Analytics_Engineering) models the same recruiting
domain in a warehouse. This one serves it over HTTP. Together they show the
same business rules — revenue recognition, conditional fee requirements, median
over mean — implemented on both sides of the stack and tested in both.

## Layout

```
app/
├── config.py      typed settings; fails at startup, not at 2am
├── database.py    engine, session factory, the get_db dependency
├── models.py      SQLAlchemy ORM — the persistence shape
├── schemas.py     Pydantic — the API contract
├── services.py    business rules and data access
└── main.py        thin endpoints: parse, delegate, map errors to status codes
tests/
├── conftest.py    in-memory database, dependency override, fixtures
└── test_api.py    20 tests grouped by the rule each one defends
```

The separation between `models.py` and `schemas.py` is deliberate. The database
schema and the API contract change for different reasons and at different
times; collapsing them means every storage decision leaks into the public
interface.

`services.py` holds the business rules so they can be tested without HTTP, and
so the endpoints stay thin enough to read at a glance.

## Endpoints

| Method | Path | Notes |
|---|---|---|
| `GET` | `/health` | Executes `SELECT 1` — a check that only proves the process is alive will report healthy while every request fails |
| `POST` | `/vacancies` | 201 on success; 409 duplicate, 422 business-rule violation |
| `GET` | `/vacancies` | Filter by status and recruiter, paginated, limit capped at 200 |
| `GET` | `/vacancies/{id}` | 404 when missing |
| `GET` | `/recruiters/{id}/performance` | Pre-aggregated scorecard |

## Business rules under test

Validation of *shape* happens in Pydantic. Rules that depend on other data live
in the service layer.

- **A filled vacancy must carry a fee; an open one must not be required to.**
  The rule is conditional, not a blanket `NOT NULL` — the fee is agreed at
  placement, so open and cancelled vacancies legitimately have none. This is
  the same correction documented in the
  [dbt project](../5_dbt_Analytics_Engineering#a-test-that-was-wrong), where a
  blanket test flagged 407 rows that were correct.

- **`days_to_fill` is null, never zero, for an unfilled vacancy.** Zero would
  quietly flatter every average built on top of it.

- **Revenue is annualised and recognised only on filled vacancies**, defined in
  one function so changing the policy is a one-line change.

- **The scorecard reports median days-to-fill, with the mean alongside.** The
  fixture data is 10, 20 and 90 days: the mean is 40, the median is 20. The
  90-day outlier is a genuinely hard role, not poor performance. A test locks
  this in — swap median for mean and it fails, and says why.

- **Ratios are divide-by-zero guarded.** A recruiter with no vacancies returns
  a zero rate and a null median, not a 500.

## Engineering notes

**Dependency injection** — `get_db` is declared with `Depends` rather than
constructed inside endpoints, so tests override it with a throwaway in-memory
database. The endpoints are exercised for real, with no application code
mocked.

**N+1 avoidance** — the list endpoint uses `selectinload` to eager-load the
recruiter relationship. Without it, rendering 50 vacancies fires 51 queries:
invisible in code review, obvious in the query log.

**Async** — endpoints here are synchronous because SQLAlchemy's sync driver is
blocking. Declaring `async def` and then calling blocking code inside it stalls
the entire event loop, which degrades every request, not just that one. Async
has to go all the way down, or not at all.

## CI

[`.github/workflows/api_ci.yml`](../.github/workflows/api_ci.yml) runs on every
push and pull request across Python 3.11 and 3.12: install, full test suite,
and a check that the app imports and the OpenAPI schema still builds.
