import os
from pathlib import Path

from .configuration.loading import load_configuration

BASE_DIRECTORY = Path(__file__).resolve().parent.parent
PLANNER_CONFIGURATION = load_configuration(BASE_DIRECTORY, os.environ)
DEBUG = PLANNER_CONFIGURATION.debug
SECRET_KEY = PLANNER_CONFIGURATION.django_secret_key
ALLOWED_HOSTS = list(PLANNER_CONFIGURATION.allowed_hosts)
ROOT_URLCONF = "fuel_planner.urls"
INSTALLED_APPS = ["fuel_planner.stations"]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIRECTORY / "fuel_planner" / "templates"],
}]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": PLANNER_CONFIGURATION.database,
    },
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATA_UPLOAD_MAX_MEMORY_SIZE = 8192
CACHES = {"default": {
    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    "LOCATION": "spotter-geocodes",
    "OPTIONS": {"MAX_ENTRIES": 2048},
}}
GEOAPIFY_API_KEY = PLANNER_CONFIGURATION.geoapify_api_key
ROUTING_MODE = PLANNER_CONFIGURATION.routing_mode
PUBLIC_ROUTE_FIXTURE = BASE_DIRECTORY / "fixtures" / "los-angeles-dallas.json.gz"
