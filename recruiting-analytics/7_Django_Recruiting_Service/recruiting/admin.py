"""Admin site registration.

This file has no FastAPI equivalent — registering a model here generates a
full CRUD interface (list, filter, search, edit forms) with almost no code.
For internal data-infrastructure tooling, this is often how non-engineers
inspect and fix data without a custom UI ever being built.
"""

from django.contrib import admin

from recruiting.models import Recruiter, Vacancy


@admin.register(Recruiter)
class RecruiterAdmin(admin.ModelAdmin):
    list_display = ["recruiter_id", "recruiter_name", "team", "country"]
    search_fields = ["recruiter_id", "recruiter_name"]
    list_filter = ["team", "country"]


@admin.register(Vacancy)
class VacancyAdmin(admin.ModelAdmin):
    list_display = ["vacancy_id", "client_name", "role_title", "status", "recruiter", "monthly_fee_usd"]
    list_filter = ["status", "recruiter__team"]
    search_fields = ["vacancy_id", "client_name", "role_title"]
    date_hierarchy = "opened_date"
