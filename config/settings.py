"""
WalimuShare TZ — settings.

The project is independent, but it deliberately knows how to pick up the
shared environment of the existing field_management system so AI keys and the
integration bridge work without copying secrets around.
"""

import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Own env first. The legacy env is only used for the keys we explicitly need:
# loading it wholesale would pull its production DATABASE_URL into this project.
load_dotenv(BASE_DIR / ".env", override=False)
LEGACY_ENV_PATH = Path(
    os.environ.get(
        "WALIMU_LEGACY_ENV",
        BASE_DIR.parent / "field_management_dockery_system-modifiedied" / ".env",
    )
)
LEGACY_ENV_KEYS = (
    "OPENROUTER_API_KEY",
    "OPENROUTER_MODEL",
    "OPENROUTER_BASE_URL",
    "GOOGLE_API_KEY",
    "GEMINI_API_KEY",
    "WALIMU_BRIDGE_TOKEN",
    "WALIMU_LEGACY_SYSTEM_URL",
    "WALIMU_LEGACY_SYSTEM_NAME",
    "WALIMU_LEGACY_DATABASE_URL",
)
if LEGACY_ENV_PATH.exists():
    legacy_env = dotenv_values(LEGACY_ENV_PATH)
    for key in LEGACY_ENV_KEYS:
        value = legacy_env.get(key)
        if value and not os.environ.get(key):
            os.environ[key] = value

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "walimu-share-tz-dev-secret-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() == "true"

ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    ".railway.app",
    ".up.railway.app",
] + [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]

CSRF_TRUSTED_ORIGINS = [
    "http://localhost",
    "http://localhost:8000",
    "http://127.0.0.1",
    "http://127.0.0.1:8000",
    "https://*.railway.app",
    "https://*.up.railway.app",
] + [o.strip() for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "hub",
    "ajira",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "hub" / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "hub.context_processors.site_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

if os.environ.get("DATABASE_URL"):
    import dj_database_url

    DATABASES["default"] = dj_database_url.parse(
        os.environ["DATABASE_URL"], conn_max_age=600
    )

# ---------------------------------------------------------------------------
# MwalimuConnect (Ajira) — database yake inajitegemea
# ---------------------------------------------------------------------------
# App ya `ajira` haitumii database ya WalimuShare. Kwa local ni faili tofauti
# (ajira.sqlite3); kwenye deployment weka AJIRA_DATABASE_URL yake mwenyewe.
AJIRA_DB_ALIAS = "ajira"
DATABASES[AJIRA_DB_ALIAS] = {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": BASE_DIR / "ajira.sqlite3",
}
if os.environ.get("AJIRA_DATABASE_URL"):
    import dj_database_url

    DATABASES[AJIRA_DB_ALIAS] = dj_database_url.parse(
        os.environ["AJIRA_DATABASE_URL"], conn_max_age=600
    )

DATABASE_ROUTERS = ["config.routers.AjiraRouter"]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "sw"
TIME_ZONE = "Africa/Dar_es_Salaam"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}
WHITENOISE_MAX_AGE = 60 * 60 * 24 * 30

MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.environ.get("WALIMU_MEDIA_ROOT") or (BASE_DIR / "media"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "hub:login"
LOGIN_REDIRECT_URL = "hub:dashboard"
LOGOUT_REDIRECT_URL = "hub:landing"

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# ---------------------------------------------------------------------------
# WalimuShare rules
# ---------------------------------------------------------------------------
# Maktaba ni huria: 0 inamaanisha mwalimu hahitaji kushare ili kuona na kupakua.
REQUIRED_SHARES = int(os.environ.get("WALIMU_REQUIRED_SHARES", "0"))
# Papers/notes za miaka hii (pamoja na mwaka wa sasa) ndizo zinaonekana kwa default.
CURRENT_YEARS = int(os.environ.get("WALIMU_CURRENT_YEARS", "2"))

MAX_UPLOAD_MB = int(os.environ.get("WALIMU_MAX_UPLOAD_MB", "25"))
ALLOWED_UPLOAD_EXTENSIONS = [
    ".pdf", ".docx", ".txt", ".rtf",
    ".png", ".jpg", ".jpeg", ".webp",
]

# ---------------------------------------------------------------------------
# AI marking schemes
# ---------------------------------------------------------------------------
AI_ENABLED = os.environ.get("WALIMU_AI_ENABLED", "True").lower() == "true"
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "google/gemini-2.0-flash-001")
OPENROUTER_BASE_URL = os.environ.get(
    "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1/chat/completions"
)
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY", "")
GEMINI_TEXT_MODEL = os.environ.get("WALIMU_GEMINI_TEXT_MODEL", "gemini-2.0-flash")
GEMINI_OCR_MODEL = os.environ.get("WALIMU_GEMINI_OCR_MODEL", "gemini-2.0-flash")
AI_TIMEOUT = int(os.environ.get("WALIMU_AI_TIMEOUT", "90"))
AI_MAX_INPUT_CHARS = int(os.environ.get("WALIMU_AI_MAX_INPUT_CHARS", "24000"))

# ---------------------------------------------------------------------------
# Bridge to the existing field_management system
# ---------------------------------------------------------------------------
LEGACY_SYSTEM_NAME = os.environ.get("WALIMU_LEGACY_SYSTEM_NAME", "Mfumo Mkuu wa Shule")
LEGACY_SYSTEM_URL = os.environ.get("WALIMU_LEGACY_SYSTEM_URL", "http://127.0.0.1:8000")
BRIDGE_TOKEN = os.environ.get("WALIMU_BRIDGE_TOKEN", "dev-bridge-token-change-me")

# ---------------------------------------------------------------------------
# AI automation: kuvuta papers na notes kutoka mifumo/maktaba nyingine
# ---------------------------------------------------------------------------
# JSON ya orodha ya vyanzo: [{"name": "NECTA", "url": "https://.../feed.json"}]
INGEST_SOURCES = os.environ.get("WALIMU_INGEST_SOURCES", "")
INGEST_TEACHER_EMAIL = os.environ.get(
    "WALIMU_INGEST_TEACHER_EMAIL", "maktaba@walimushare.tz"
)
INGEST_TEACHER_NAME = os.environ.get("WALIMU_INGEST_TEACHER_NAME", "Maktaba ya WalimuShare")
INGEST_MAX_MB = int(os.environ.get("WALIMU_INGEST_MAX_MB", str(MAX_UPLOAD_MB)))
INGEST_TIMEOUT = int(os.environ.get("WALIMU_INGEST_TIMEOUT", "60"))
LEGACY_DATABASE_URL = os.environ.get("WALIMU_LEGACY_DATABASE_URL", "")

if LEGACY_DATABASE_URL:
    try:
        import dj_database_url

        DATABASES["legacy"] = dj_database_url.parse(LEGACY_DATABASE_URL, conn_max_age=0)
    except Exception:
        pass
