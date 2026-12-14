"""Endpoint tests.

Same structure and largely the same cases as the FastAPI project's
tests/test_api.py — grouped by the rule each one defends, so a failure report
reads like a list of broken promises. Where the two suites diverge is where
Django and DRF genuinely behave differently, noted inline.
"""


# --------------------------------------------------------------- health

def test_health_reports_database_reachable(client, db):
    r = client.get("/api/health/")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "reachable"}


# ------------------------------------------------- validation boundary

def test_rejects_payload_missing_required_field(client, db):
    r = client.post("/api/vacancies/", {"vacancy_id": "V100"})
    assert r.status_code == 400  # DRF uses 400, not FastAPI's 422


def test_rejects_unknown_status_value(client, db):
    r = client.post("/api/vacancies/", {
        "vacancy_id": "V100", "client_name": "Acme", "role_title": "SDR",
        "status": "pending", "opened_date": "2026-01-01",
    })
    assert r.status_code == 400


def test_rejects_negative_fee(client, db):
    r = client.post("/api/vacancies/", {
        "vacancy_id": "V100", "client_name": "Acme", "role_title": "SDR",
        "status": "open", "opened_date": "2026-01-01", "monthly_fee_usd": -50,
    })
    assert r.status_code == 400


def test_status_casing_is_normalised(client, db):
    """'Filled', 'FILLED' and 'filled' are the same status.

    Same rule as the FastAPI project's Pydantic field_validator, implemented
    here in the serializer's to_internal_value.
    """
    r = client.post("/api/vacancies/", {
        "vacancy_id": "V101", "client_name": "Acme", "role_title": "SDR",
        "status": "  FILLED  ", "opened_date": "2026-01-01",
        "filled_date": "2026-01-15", "monthly_fee_usd": 1200,
    })
    assert r.status_code == 201
    assert r.json()["status"] == "filled"


def test_form_encoded_post_is_not_wrapped_in_lists(client, db):
    """Regression test for a real bug hit while building this project.

    dict(a_querydict) silently wraps every value in a single-element list —
    Python's dict() constructor bypasses QueryDict's __getitem__ override for
    dict subclasses and copies its internal storage directly, which is a list
    per key. The serializer's to_internal_value uses data.dict() instead,
    specifically to avoid this. This test posts multipart (APIClient's
    default encoding for a plain dict), which is exactly the path that
    triggers it, and would fail with "Not a valid string" on every field if
    the trap were reintroduced.
    """
    r = client.post("/api/vacancies/", {
        "vacancy_id": "V199", "client_name": "Acme", "role_title": "SDR",
        "status": "open", "opened_date": "2026-01-01",
    })
    assert r.status_code == 201
    assert r.json()["vacancy_id"] == "V199"  # not ["V199"]


# ------------------------------------------------------- business rules

def test_filled_vacancy_requires_a_fee(client, db):
    """The conditional rule, not a blanket non-nullable column."""
    r = client.post("/api/vacancies/", {
        "vacancy_id": "V102", "client_name": "Acme", "role_title": "SDR",
        "status": "filled", "opened_date": "2026-01-01",
        "filled_date": "2026-01-10",
    })
    assert r.status_code == 400
    assert "monthly_fee_usd" in r.json()


def test_open_vacancy_without_fee_is_accepted(client, db):
    r = client.post("/api/vacancies/", {
        "vacancy_id": "V103", "client_name": "Acme", "role_title": "SDR",
        "status": "open", "opened_date": "2026-01-01",
    })
    assert r.status_code == 201
    assert r.json()["monthly_fee_usd"] is None


def test_duplicate_vacancy_id_is_rejected(client, db):
    payload = {
        "vacancy_id": "V104", "client_name": "Acme", "role_title": "SDR",
        "status": "open", "opened_date": "2026-01-01",
    }
    assert client.post("/api/vacancies/", payload).status_code == 201
    # Primary-key collision surfaces as a serializer validation error (400),
    # not the 409 Conflict the FastAPI project returns — DRF doesn't
    # distinguish "already exists" from other integrity errors by default.
    assert client.post("/api/vacancies/", payload).status_code == 400


def test_unknown_recruiter_is_rejected(client, db):
    """Referential integrity enforced by DRF's PrimaryKeyRelatedField."""
    r = client.post("/api/vacancies/", {
        "vacancy_id": "V105", "client_name": "Acme", "role_title": "SDR",
        "status": "open", "opened_date": "2026-01-01", "recruiter": "R99",
    })
    assert r.status_code == 400


def test_days_to_fill_is_null_for_open_vacancy(client, db):
    client.post("/api/vacancies/", {
        "vacancy_id": "V106", "client_name": "Acme", "role_title": "SDR",
        "status": "open", "opened_date": "2026-01-01",
    })
    r = client.get("/api/vacancies/V106/")
    assert r.json()["days_to_fill"] is None


def test_days_to_fill_is_computed_for_filled_vacancy(client, db):
    client.post("/api/vacancies/", {
        "vacancy_id": "V107", "client_name": "Acme", "role_title": "SDR",
        "status": "filled", "opened_date": "2026-01-01",
        "filled_date": "2026-01-16", "monthly_fee_usd": 1000,
    })
    assert client.get("/api/vacancies/V107/").json()["days_to_fill"] == 15


# ------------------------------------------------------------ retrieval

def test_missing_vacancy_returns_404(client, db):
    assert client.get("/api/vacancies/NOPE/").status_code == 404


def test_list_filters_by_status(client, seeded):
    r = client.get("/api/vacancies/", {"status": "filled"})
    assert r.status_code == 200
    ids = {v["vacancy_id"] for v in r.json()["results"]}
    assert ids == {"V001", "V002", "V003"}


def test_list_is_paginated(client, seeded):
    """DRF paginates by default (PAGE_SIZE=50 in settings); the FastAPI
    project caps limit at 200 via a query param instead. Different mechanism,
    same goal: an unbounded list endpoint is a production risk either way.
    """
    r = client.get("/api/vacancies/", {"limit": 2, "offset": 0})
    body = r.json()
    assert len(body["results"]) == 2
    assert body["count"] == 4


# ------------------------------------------------------------ analytics

def test_performance_uses_median_not_mean(client, seeded):
    """The core business decision, locked down by a test.

    Durations are 10, 20 and 90 days. Mean is 40 and median is 20 — the
    90-day outlier is a genuinely hard role, not poor performance. If someone
    later swaps median for mean, this test fails and says why.
    """
    body = client.get("/api/recruiters/R01/performance/").json()
    assert body["median_days_to_fill"] == 20.0
    assert body["avg_days_to_fill"] == 40.0


def test_performance_fill_rate_excludes_open_vacancies(client, seeded):
    body = client.get("/api/recruiters/R01/performance/").json()
    assert body["vacancies_assigned"] == 4
    assert body["vacancies_filled"] == 3
    assert body["fill_rate_pct"] == 75.0


def test_revenue_is_annualised_and_only_on_filled(client, seeded):
    """(1000 + 2000 + 3000) x 12 = 72000. The open vacancy contributes nothing."""
    body = client.get("/api/recruiters/R01/performance/").json()
    assert body["revenue_generated_usd"] == 72000.0


def test_recruiter_with_no_vacancies_returns_zero_not_error(client, recruiters):
    """Divide-by-zero guarded: no assigned vacancies means a 0 rate, not a 500."""
    body = client.get("/api/recruiters/R02/performance/").json()
    assert body["vacancies_assigned"] == 0
    assert body["fill_rate_pct"] == 0.0
    assert body["median_days_to_fill"] is None


def test_unknown_recruiter_returns_404(client, db):
    assert client.get("/api/recruiters/R99/performance/").status_code == 404


# --------------------------------------------------- N+1 regression guard

def test_list_endpoint_does_not_n_plus_one(client, seeded, django_assert_max_num_queries):
    """Locks in the select_related fix.

    Without select_related("recruiter") in views.py, this fires one query per
    vacancy to fetch its recruiter on top of the base query — 4 vacancies
    means 5 queries instead of 1. The cap here is deliberately tight so a
    regression fails immediately instead of silently degrading.
    """
    with django_assert_max_num_queries(2):  # 1 for the count, 1 for the page
        client.get("/api/vacancies/")
