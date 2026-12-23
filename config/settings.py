"""Django settings for the weather route planner."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# On the server, set DJANGO_DEBUG=false, DJANGO_SECRET_KEY and DJANGO_ALLOWED_HOSTS.
DEBUG = os.environ.get("DJANGO_DEBUG", "true") == "true"
if DEBUG:
    SECRET_KEY = "local-development-key-only"
else:
    SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = ["planner"]

# There is no CSRF check: the app has no logins or cookies, so a request from
# another site could not do anything in the name of a visitor.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
]

# The browser sends us the weather. New York to Los Angeles needs about 0.4 MB.
DATA_UPLOAD_MAX_MEMORY_SIZE = 2_500_000

# WhiteNoise serves the built React app, so one server is enough.
WHITENOISE_ROOT = BASE_DIR / "frontend" / "dist"
WHITENOISE_INDEX_FILE = True

# OpenStreetMap refuses map tiles when the browser hides which site is asking.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# Nothing is saved, so there is no database. Outside answers are kept in memory.
DATABASES = {}
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "TIMEOUT": 60 * 60,
        "OPTIONS": {"MAX_ENTRIES": 60},
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_TZ = True
