# Django settings for the Sat34Arts Gallery project.

# For more information on this file, see
# https://docs.djangoproject.com/en/6.1/topics/settings/

# For the full list of settings and their values, see
# https://docs.djangoproject.com/en/6.1/ref/settings/

import os
from pathlib import Path

# Load .env file (must be before os.getenv calls)
from dotenv import load_dotenv
load_dotenv()

# Build paths inside the project like this: BASE_DIR / "subdir".
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/
SECRET_KEY = os.getenv("SECRET_KEY", "django-insecure-dev-key-do-not-use-in-production")
DEBUG = os.getenv("DEBUG", "1") == "1"
ALLOWED_HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.getenv("CSRF_TRUSTED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",") if o.strip()]

# Application definition

INSTALLED_APPS = [
    # Django core
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    
    # Third-party
    "django.contrib.humanize",
    "crispy_forms",
    "crispy_bootstrap5",
    "storages",
    
    # Applications
    "accounts",
    "categories",
    "artworks",
    "cart",
    "orders",
    "payments",
    "deliveries",
    "reviews",
    "system_audit",
    "gallery",
    "staff",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "staff.middleware.StaffSessionIdleTimeoutMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "sato43arts_gallery.urls"

# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases
DB_ENGINE = os.getenv("DB_ENGINE", "sqlite").strip().lower()

if DB_ENGINE in ("postgres", "postgresql", "django.db.backends.postgresql"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("POSTGRES_DB", "sato34arts"),
            "USER": os.getenv("POSTGRES_USER", ""),
            "PASSWORD": os.getenv("POSTGRES_PASSWORD", ""),
            "HOST": os.getenv("POSTGRES_HOST", "localhost"),
            "PORT": os.getenv("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": True,
            "TEST": {
                "NAME": os.getenv("POSTGRES_TEST_DB", "test_sato34arts"),
            },
        }
    }
elif "DEPLOY_ENV" in os.environ and os.getenv("DEPLOY_ENV") == "production":
    import dj_database_url
    DATABASES = {
        "default": dj_database_url.config(
            conn_max_age=600,
            conn_health_checks=True,
        )
    }
else:
    # Default: SQLite for local dev
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "OPTIONS": {
                "timeout": 20,
                "transaction_mode": "IMMEDIATE",
            },
        }
    }

# Template configuration
# https://docs.djangoproject.com/en/6.1/topics/templates/
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "cart.context_processors.cart_count",
                "gallery.context_processors.gallery_profile",
            ],
        },
    },
]

# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Blantyre"
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

# Media files (user-uploaded images)
# Default: local filesystem (when DEBUG=True and no Supabase env vars set)
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Storage configuration (Django 4.2+/5.1+ STORAGES setting)
# Default: local filesystem. Optional: Supabase S3-compatible storage.
USE_SUPABASE_STORAGE = os.getenv("USE_SUPABASE_STORAGE", "0") == "1"
_supabase_bucket = os.getenv("SUPABASE_BUCKET", "")
_supabase_endpoint = os.getenv("SUPABASE_ENDPOINT", "").strip().rstrip("/")
_supabase_access_key = os.getenv("SUPABASE_S3_ACCESS_KEY_ID", "") or os.getenv("AWS_ACCESS_KEY_ID", "")
_supabase_secret_key = os.getenv("SUPABASE_S3_SECRET_ACCESS_KEY", "") or os.getenv("AWS_SECRET_ACCESS_KEY", "")
_supabase_public_url = os.getenv("SUPABASE_PUBLIC_URL", "").strip()

_supabase_configured = bool(
    USE_SUPABASE_STORAGE and _supabase_bucket and _supabase_endpoint and _supabase_access_key and _supabase_secret_key
)

if _supabase_configured:
    # Accept either a full URL or a Supabase project ref.
    if _supabase_endpoint and not _supabase_endpoint.startswith("http"):
        AWS_S3_ENDPOINT_URL = f"https://{_supabase_endpoint}.supabase.co/storage/v1/s3"
    else:
        AWS_S3_ENDPOINT_URL = _supabase_endpoint
    AWS_STORAGE_BUCKET_NAME = _supabase_bucket
    AWS_ACCESS_KEY_ID = _supabase_access_key
    AWS_SECRET_ACCESS_KEY = _supabase_secret_key
    AWS_S3_REGION_NAME = os.getenv("SUPABASE_REGION", "us-east-1")
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = False
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3boto3.S3Boto3Storage",
            "OPTIONS": {
                "bucket_name": AWS_STORAGE_BUCKET_NAME,
                "endpoint_url": AWS_S3_ENDPOINT_URL,
                "access_key": AWS_ACCESS_KEY_ID,
                "secret_key": AWS_SECRET_ACCESS_KEY,
                "region_name": AWS_S3_REGION_NAME,
                "default_acl": None,
                "querystring_auth": False,
            },
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
    # Public media URL for Supabase bucket (override with SUPABASE_PUBLIC_URL if needed)
    if _supabase_public_url:
        MEDIA_URL = _supabase_public_url.rstrip("/") + "/"
    elif AWS_STORAGE_BUCKET_NAME and AWS_S3_ENDPOINT_URL:
        # Best-effort default; set SUPABASE_PUBLIC_URL explicitly for your project.
        MEDIA_URL = f"{AWS_S3_ENDPOINT_URL.rstrip('/')}/{AWS_STORAGE_BUCKET_NAME}/"
    else:
        MEDIA_URL = "/media/"
else:
    # Local filesystem storage (default for development / when Supabase S3 creds are incomplete)
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
    MEDIA_URL = "/media/"
    MEDIA_ROOT = BASE_DIR / "media"

# Crispy Forms configuration
CRISPY_TEMPLATE_PACK = "bootstrap5"

# Authentication settings
# The staff area is the only place where anyone signs in.
LOGIN_URL = "staff:login"
LOGIN_REDIRECT_URL = "staff:dashboard"
LOGOUT_REDIRECT_URL = "staff:login"

# Custom user model
AUTH_USER_MODEL = "accounts.CustomUser"

# Session settings
SESSION_COOKIE_AGE = 86400  # 24 hours for anonymous shopping carts
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
# Staff sessions expire after this much inactivity (seconds). Default 2 hours.
STAFF_SESSION_IDLE_TIMEOUT = int(os.getenv("STAFF_SESSION_IDLE_TIMEOUT", "7200"))
# Number of trusted reverse proxies in front of the app. X-Forwarded-For is
# only honoured when this is > 0.
TRUSTED_PROXY_COUNT = int(os.getenv("TRUSTED_PROXY_COUNT", "0"))

# Rate limiting / throttling uses Django's cache. The default LocMemCache is
# per-process, so production MUST configure a shared cache (Redis or the
# database cache) or limits can be bypassed by hitting another worker.
CACHES = {
    "default": {
        "BACKEND": os.getenv("CACHE_BACKEND", "django.core.cache.backends.locmem.LocMemCache"),
        "LOCATION": os.getenv("CACHE_LOCATION", "sat34arts"),
    }
}

# Security hardening (enable via env in production)
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "1") == "1"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "1") == "1"
    CSRF_COOKIE_SECURE = os.getenv("CSRF_COOKIE_SECURE", "1") == "1"
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "0"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = os.getenv("SECURE_HSTS_INCLUDE_SUBDOMAINS", "0") == "1"
    SECURE_HSTS_PRELOAD = os.getenv("SECURE_HSTS_PRELOAD", "0") == "1"
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"

# Message tags
from django.contrib.messages import constants as messages
MESSAGE_TAGS = {
    messages.DEBUG: "debug",
    messages.INFO: "info",
    messages.SUCCESS: "success",
    messages.WARNING: "warning",
    messages.ERROR: "danger",
}

# Gallery Settings - default values
GALLERY_NAME = "Sat34Arts Gallery"
GALLERY_TAGLINE = "Original Artwork Direct from the Artist"
CURRENCY = "MWK"
# Guest checkout / order reservations
ORDER_RESERVATION_MINUTES = int(os.getenv('ORDER_RESERVATION_MINUTES', '60'))
