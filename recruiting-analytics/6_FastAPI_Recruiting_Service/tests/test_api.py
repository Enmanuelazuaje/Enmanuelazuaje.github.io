"""Endpoint tests.

Grouped by what they defend: the validation boundary, the business rules, and
the analytics output. Each test name states the rule, so a failure report reads
like a list of broken promises rather than a list of function names.
"""


# --------------------------------------------------------------- health

def test_health_reports_database_reachable(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "reachable"}


# ------------------------------------------------- validation boundary

def test_rejects_payload_missing_required_field(client):
    r = client.post("/vacancies", json={"vacancy_id": "V100"})
    assert r.status_code == 422  # Pydantic rejected it before our code ran


def test_rejects_unknown_status_value(client):
    r = client.post("/vacancies", json={
        "vacancy_id": "V100", "client_name": "Acme", "role_title": "SDR",
        "status": "pending", "opened_date": "2026-01-01",
    })
    assert r.status_code == 422


def test_rejects_negative_fee(client):
    r = client.post("/vacancies", json={
        "vacancy_id": "V100", "client_name": "Acme", "role_title": "SDR",
        "status": "open", "opened_date": "2026-01-01", "monthly_fee_usd": -50,
    })
    assert r.status_code == 422


def test_status_casing_is_normalised(client):
    """'Filled', 'FILLED' and 'filled' are the same status.

    Source systems are inconsistent about casing; normalising at the boundary
    means no downstream code has to defend against it.
    """
    r = client.post("/vacancies", json={
        "vacancy_id": "V101", "client_name": "Acme", "role_title": "SDR",
        "status": "  FILLED  ", "opened_date": "2026-01-01",
        "filled_date": "2026-01-15", "monthly_fee_usd": 1200,
    })
    assert r.status_code == 201
    assert r.json()["status"] == "filled"


# ------------------------------------------------------- business rules

def test_filled_vacancy_requires_a_fee(client):
    """The conditional rule, not a blanket NOT NULL.

    An open vacancy legitimately has no fee. A filled one must have it.
    """
    r = client.post("/vacancies", json={
        "vacancy_id": "V102", "client_name": "Acme", "role_title": "SDR",
        "status": "filled", "opened_date": "2026-01-01",
        "filled_date": "2026-01-10",
    })
    assert r.status_code == 422
    assert "fee" in r.json()["detail"]


def test_open_vacancy_without_fee_is_accepted(client):
    r = client.post("/vacancies", json={
        "vacancy_id": "V103", "client_name": "Acme", "role_title": "SDR",
        "status": "open", "opened_date": "2026-01-01",
    })
    assert r.status_code == 201
    assert r.json()["monthly_fee_usd"] is None


def test_duplicate_vacancy_id_is_rejected(client):
    payload = {
        "vacancy_id": "V104", "client_name": "Acme", "role_title": "SDR",
        "status": "open", "opened_date": "2026-01-01",
    }
    assert client.post("/vacancies", json=payload).status_code == 201
    assert client.post("/vacancies", json=payload).status_code == 409


def test_unknown_recruiter_is_rejected(client):
    """Referential integrity enforced at the API, not just the database."""
    r = client.post("/vacancies", json={
        "vacancy_id": "V105", "client_name": "Acme", "role_title": "SDR",
        "status": "open", "opened_date": "2026-01-01", "recruiter_id": "R99",
    })
    assert r.status_code == 422


def test_days_to_fill_is_null_for_open_vacancy(client):
    """Null, not zero.

    An open role has no time-to-fill; defaulting it to zero would quietly
    flatter every average built on top of it.
    """
    client.post("/vacancies", json={
        "vacancy_id": "V106", "client_name": "Acme", "role_title": "SDR",
        "status": "open", "opened_date": "2026-01-01",
    })
    r = client.get("/vacancies/V106")
    assert r.json()["days_to_fill"] is None


def test_days_to_fill_is_computed_for_filled_vacancy(client):
    client.post("/vacancies", json={
        "vacancy_id": "V107", "client_name": "Acme", "role_title": "SDR",
        "status": "filled", "opened_date": "2026-01-01",
        "filled_date": "2026-01-16", "monthly_fee_usd": 1000,
    })
    assert client.get("/vacancies/V107").json()["days_to_fill"] == 15


# ------------------------------------------------------------ retrieval

def test_missing_vacancy_returns_404(client):
    assert client.get("/vacancies/NOPE").status_code == 404


def test_list_filters_by_status(client, seeded):
    r = client.get("/vacancies", params={"status": "filled"})
    assert r.status_code == 200
    assert {v["vacancy_id"] for v in r.json()} == {"V001", "V002", "V003"}


def test_list_respects_pagination(client, seeded):
    page = client.get("/vacancies", params={"limit": 2, "offset": 0}).json()
    assert len(page) == 2


def test_list_rejects_oversized_limit(client):
    """The cap is deliberate: an unbounded list endpoint is a production risk."""
    assert client.get("/vacancies", params={"limit": 5000}).status_code == 422


# ------------------------------------------------------------ analytics

def test_performance_uses_median_not_mean(client, seeded):
    """The core business decision, locked down by a test.

    Durations are 10, 20 and 90 days. Mean is 40 and median is 20 — the 90-day
    outlier is a genuinely hard role, not poor performance. If someone later
    swaps median for mean, this test fails and says why.
    """
    body = client.get("/recruiters/R01/performance").json()
    assert body["median_days_to_fill"] == 20.0
    assert body["avg_days_to_fill"] == 40.0


def test_performance_fill_rate_excludes_open_vacancies(client, seeded):
    body = client.get("/recruiters/R01/performance").json()
    assert body["vacancies_assigned"] == 4
    assert body["vacancies_filled"] == 3
    assert body["fill_rate_pct"] == 75.0


def test_revenue_is_annualised_and_only_on_filled(client, seeded):
    """(1000 + 2000 + 3000) x 12 = 72000. The open vacancy contributes nothing."""
    body = client.get("/recruiters/R01/performance").json()
    assert body["revenue_generated_usd"] == 72000.0


def test_recruiter_with_no_vacancies_returns_zero_not_error(client):
    """Divide-by-zero guarded: no assigned vacancies means a 0 rate, not a 500."""
    body = client.get("/recruiters/R02/performance").json()
    assert body["vacancies_assigned"] == 0
    assert body["fill_rate_pct"] == 0.0
    assert body["median_days_to_fill"] is None


def test_unknown_recruiter_returns_404(client):
    assert client.get("/recruiters/R99/performance").status_code == 404
