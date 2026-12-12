from django.urls import path

from .trips.views import fuel_plans, map_page

urlpatterns = [
    path("", map_page),
    path("map", map_page),
    path("api/v1/fuel-plans", fuel_plans),
]
