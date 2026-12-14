# Django Recruiting Service

A Django + DRF port of the [FastAPI recruiting service](../6_FastAPI_Recruiting_Service)
— the same domain, the same business rules, the same test coverage, built to
compare the two frameworks directly rather than learn Django in the abstract.

```bash
pip install -r requirements.txt
python manage.py migrate
pytest                                  # 21 passed
python manage.py runserver              # http://127.0.0.1:8000/api/
python manage.py createsuperuser        # then /admin/ for the generated CRUD UI
```

## Why this exists

Reading about a framework and being responsible for it in production are
different things. This project reimplements the exact same rules already
proven out in the FastAPI service — conditional fee validation, median over
mean for the recruiter scorecard, the N+1 fix — in Django's vocabulary, so
the two can be read side by side.

| | FastAPI project | This project |
|---|---|---|
| ORM | SQLAlchemy 2.0 | Django ORM |
| Validation | Pydantic v2 | DRF serializers |
| Routing | decorators in `main.py` | `urls.py` |
| Admin UI | none — build your own | free, from `admin.py` |
| Tests | pytest + `TestClient` | pytest-django + `APIClient` |

## Layout

```
config/            settings, root urls, wsgi — the project shell
recruiting/
├── models.py       ORM models — ported term-for-term from the FastAPI models
├── serializers.py  DRF's Pydantic equivalent — validation + the API contract
├── services.py     business logic kept out of views, same as the FastAPI project
├── views.py        thin: parse, delegate, map to a response
├── urls.py         the app's routes, included from config/urls.py
├── admin.py        registers models for the generated admin CRUD UI
└── tests/          21 tests, pytest-django
```

## Endpoints

| Method | Path | Notes |
|---|---|---|
| `GET` | `/api/health/` | Executes a real query — a check that only proves the process is alive reports healthy while every request fails |
| `POST` | `/api/vacancies/` | 201 on success; 400 on any validation or business-rule failure |
| `GET` | `/api/vacancies/` | Filter by `status` and `recruiter_id`, paginated (DRF's `LimitOffsetPagination`) |
| `GET` | `/api/vacancies/<id>/` | 404 when missing |
| `GET` | `/api/recruiters/<id>/performance/` | Pre-aggregated scorecard |
| `/admin/` | — | Full CRUD UI generated from `admin.py`, no FastAPI equivalent |

## A real bug found while building this

The status-normalisation logic — `"  FILLED  "` → `"filled"` — needs to mutate
the incoming payload before validation runs. The first version did this:

```python
def to_internal_value(self, data):
    data = dict(data)              # looked harmless
    ...
```

Every field-level validation error came back as *"Not a valid string"* — even
on fields that were clearly valid strings. The cause: incoming form/multipart
data arrives as a `QueryDict`, and `dict(a_querydict)` is a genuine trap.
Python's `dict()` constructor bypasses `QueryDict`'s `__getitem__` override for
dict subclasses and copies the *internal* storage directly — which is a list
per key, because `QueryDict` supports repeated form fields. The result: every
value silently becomes a single-element list, `{"status": ["  FILLED  "]}`
instead of `{"status": "  FILLED  "}`, and every field fails validation with
an error message that gives no hint why.

```python
qd = QueryDict("a=1")
qd["a"]        # '1'            — the override works correctly
dict(qd)       # {'a': ['1']}   — the trap
qd.dict()      # {'a': '1'}     — the API built specifically to avoid it
```

The fix is `data.dict() if hasattr(data, "dict") else dict(data)` — `QueryDict`
has a `.dict()` method for exactly this purpose; JSON-posted data is already a
plain dict, where `dict(data)` is a correct no-op. A regression test,
`test_form_encoded_post_is_not_wrapped_in_lists`, posts through the exact
multipart path that triggers it, so the trap can't come back silently.

Documented here for the same reason the dbt project documents its wrong test:
the interesting failures are the ones where the obvious fix isn't the right
one, and knowing *why* something broke is worth more than knowing it's fixed.

## Business rules under test

Identical rules to the [FastAPI project](../6_FastAPI_Recruiting_Service#business-rules-under-test),
reimplemented in DRF's `serializer.validate()` and Django's ORM aggregation:

- A filled vacancy must carry a fee; an open one legitimately has none —
  a conditional rule, not a blanket non-nullable column.
- `days_to_fill` is null, never zero, for an unfilled vacancy.
- Revenue is annualised and recognised only on filled vacancies, defined once.
- The scorecard reports median days-to-fill, with the mean alongside — a test
  locks this in against the same 10/20/90-day fixture used in the FastAPI
  suite (mean 40, median 20).
- The list endpoint is guarded against N+1 with `select_related`, and a
  dedicated test (`django_assert_max_num_queries`) fails if that regresses.

## CI

[`.github/workflows/django_ci.yml`](../.github/workflows/django_ci.yml) runs
on every push and pull request across Python 3.11 and 3.12: system check,
a check for un-generated migrations, the full test suite, and a verification
that migrations apply cleanly and the admin site actually loads.
