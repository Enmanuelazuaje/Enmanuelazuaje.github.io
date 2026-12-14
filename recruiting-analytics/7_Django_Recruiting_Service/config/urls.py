"""URL configuration.

Django's equivalent of FastAPI's router registration in main.py — the mapping
lives in one place, and each app owns its own urls.py, included here.
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("recruiting.urls")),
]
