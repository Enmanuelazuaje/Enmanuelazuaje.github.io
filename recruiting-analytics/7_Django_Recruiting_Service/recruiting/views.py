"""API views.

DRF's generics do most of the CRUD boilerplate that FastAPI's endpoints wrote
by hand — get_queryset + a serializer_class replaces a hand-written function
per HTTP method. Kept thin on purpose: business logic lives in services.py,
not here, same separation as the FastAPI project's main.py.
"""

from django.db import connection
from django.http import JsonResponse
from rest_framework import generics, status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from recruiting import services
from recruiting.models import Vacancy
from recruiting.serializers import RecruiterPerformanceSerializer, VacancySerializer


def health(request):
    """Liveness probe that actually touches the database.

    Same principle as the FastAPI project's /health: a check that only
    proves the process is running will report healthy while every request
    fails on a dead connection.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "ok", "database": "reachable"})
    except Exception:
        return JsonResponse({"status": "error", "database": "unreachable"}, status=503)


class VacancyListCreate(generics.ListCreateAPIView):
    """GET /api/vacancies/  and  POST /api/vacancies/

    ListCreateAPIView is DRF's combinator for the two operations the FastAPI
    project split into separate functions (list_vacancies, create_vacancy).
    Filtering and select_related replace the manual query-building and the
    selectinload call in the FastAPI version.
    """

    serializer_class = VacancySerializer

    def get_queryset(self):
        # select_related eager-loads the recruiter FK in the same query via a
        # JOIN — the Django ORM name for exactly the selectinload fix used in
        # the FastAPI project's list_vacancies. Without it, rendering a page
        # of vacancies that touches recruiter data fires one query per row:
        # invisible in code review, obvious in the query log.
        qs = Vacancy.objects.select_related("recruiter")

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.strip().lower())

        recruiter_id = self.request.query_params.get("recruiter_id")
        if recruiter_id:
            qs = qs.filter(recruiter_id=recruiter_id)

        return qs


class VacancyDetail(generics.RetrieveAPIView):
    """GET /api/vacancies/<vacancy_id>/"""

    queryset = Vacancy.objects.select_related("recruiter")
    serializer_class = VacancySerializer
    lookup_field = "vacancy_id"

    def get_object(self):
        try:
            return super().get_object()
        except Vacancy.DoesNotExist:
            raise NotFound(f"vacancy {self.kwargs['vacancy_id']} not found")


class RecruiterPerformanceView(APIView):
    """GET /api/recruiters/<recruiter_id>/performance/

    A plain APIView rather than a generic: the response isn't a model
    instance, it's a computed aggregate, so there's no queryset to hang a
    generic view off of. This mirrors the FastAPI project's dedicated
    endpoint function calling straight into the service layer.
    """

    def get(self, request, recruiter_id):
        result = services.recruiter_performance(recruiter_id)
        if result is None:
            raise NotFound(f"recruiter {recruiter_id} not found")
        serializer = RecruiterPerformanceSerializer(result)
        return Response(serializer.data)
