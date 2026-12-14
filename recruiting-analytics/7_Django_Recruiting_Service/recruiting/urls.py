"""URL routing for the recruiting app.

Django's equivalent of the @app.get(...) / @app.post(...) decorators in the
FastAPI project's main.py — except routing is declared as data (a list of
paths) rather than attached to each function.
"""

from django.urls import path

from recruiting import views

urlpatterns = [
    path("health/", views.health, name="health"),
    path("vacancies/", views.VacancyListCreate.as_view(), name="vacancy-list-create"),
    path("vacancies/<str:vacancy_id>/", views.VacancyDetail.as_view(), name="vacancy-detail"),
    path(
        "recruiters/<str:recruiter_id>/performance/",
        views.RecruiterPerformanceView.as_view(),
        name="recruiter-performance",
    ),
]
