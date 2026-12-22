"""Settings come from environment variables. See .env.example for the full list."""

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
env = os.environ.get


def env_list(name):
    return [part.strip() for part in env(name, "").split(",") if part.strip()]


def env_bool(name, default=False):
    return env(name, "1" if default else "0").lower() in ("1", "true", "yes")


DEBUG = env_bool("DJANGO_DEBUG")
SECRET_KEY = env("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("Set DJANGO_SECRET_KEY, or DJANGO_DEBUG=1 for local work.")
    SECRET_KEY = "local-development-only"

SITE_URL = env("SITE_URL", "http://monkfish-app-c7rmd.ondigitalocean.app:8000").rstrip("/")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS]
TRUSTED_PROXIES = int(env("TRUSTED_PROXIES", "0"))  # reverse proxies in front of the application

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "audit",
    "accounts",
    "care",
    "records",
    "reading",
    "notifications",
    "reports",
    "dashboard",
    "console",
]

MIDDLEWARE = [
    "config.middleware.MetricsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "config.middleware.PrivacyHeadersMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "config.web.context",
            ],
        },
    },
]

DATABASES = {
    "default": dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}", conn_max_age=60)
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- Accounts ----
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["accounts.auth.ContactBackend"]
SILENCED_SYSTEM_CHECKS = ["auth.W004"]  # a contact may be used again once its old account is closed
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "sign-in"
SESSION_COOKIE_AGE = 8 * 3600
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

ACCESS_TOKEN_LIFE = timedelta(minutes=30)
REFRESH_TOKEN_LIFE = timedelta(days=30)
CONTACT_CODE_LIFE = timedelta(minutes=15)
INVITATION_LIFE = timedelta(days=3)
ACCESS_REQUEST_LIFE = timedelta(days=14)
# Section 15 decisions that are settings. Each holds the decision paper's recommended option.
DOCTOR_MFA_REQUIRED = env_bool("DOCTOR_MFA_REQUIRED")
MINIMUM_PATIENT_AGE = int(env("MINIMUM_PATIENT_AGE", "18"))
REVIEW_TARGET_WORKING_DAYS = int(env("REVIEW_TARGET_WORKING_DAYS", "2"))
WEEKEND_DAYS = (4, 5)  # Friday and Saturday, as Python numbers days
URGENT_CONTACT = env("URGENT_CONTACT", "")  # the clinic's urgent phone number, shown to patients

# ---- Language and time ----
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("ar", "العربية")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = env("TIME_ZONE", "Asia/Muscat")
USE_TZ = True

# ---- Files. Neither folder is ever served by a web server: the application checks access first. ----
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_ROOT = Path(env("FILES_DIR") or BASE_DIR / "files")
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_PHOTO_PIXELS = 50_000_000
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024  # request bodies other than files

# ---- Background work ----
REDIS_URL = env("REDIS_URL", "")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}}
CELERY_BROKER_URL = REDIS_URL or "memory://"
CELERY_TASK_ALWAYS_EAGER = not REDIS_URL  # without Redis, tasks run at once in the web process
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_ROUTES = {"reader.read_photo": {"queue": "photos"}}
CELERY_TIMEZONE = TIME_ZONE
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BEAT_SCHEDULE = {
    "requeue-stalled-photos": {"task": "reading.requeue_stalled", "schedule": 60},
    "retry-deliveries": {"task": "notifications.retry_deliveries", "schedule": 120},
    "remind-unread-questions": {"task": "notifications.remind_unread_questions", "schedule": 3600},
    "expire-old-requests": {"task": "care.expire_old_requests", "schedule": 3600},
    "check-health": {"task": "reports.check_health", "schedule": 300},
}
# Address the photo-reading worker uses. Nginx never forwards to it.
INTERNAL_API_URL = env("INTERNAL_API_URL", "http://monkfish-app-c7rmd.ondigitalocean.app:8000").rstrip("/")
READING_TIMEOUT = timedelta(minutes=5)
READING_ATTEMPTS = 3

# ---- Messages to people ----
EMAIL_URL_HOST = env("EMAIL_HOST", "")
EMAIL_BACKEND = f"django.core.mail.backends.{'smtp' if EMAIL_URL_HOST else 'console'}.EmailBackend"
EMAIL_HOST = EMAIL_URL_HOST or "localhost"
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_TLS", True)
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = env("EMAIL_FROM", "PD Monitor <no-reply@localhost>")
# Each provider is a class, so one can be replaced without touching the rest.
MESSAGES_TO_LOG = DEBUG  # without a provider, write codes to the log instead of refusing to send them
SMS_PROVIDER = env("SMS_PROVIDER", "notifications.providers.LogSms")
SMS_HTTP_URL = env("SMS_HTTP_URL", "")
SMS_HTTP_TOKEN = env("SMS_HTTP_TOKEN", "")
PUSH_PROVIDER = env("PUSH_PROVIDER", "notifications.providers.LogPush")
FCM_CREDENTIALS_FILE = env("FCM_CREDENTIALS_FILE", "")
UNREAD_QUESTION_REMINDER = timedelta(hours=24)

# ---- API ----
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["accounts.auth.TokenAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_THROTTLE_CLASSES": ["config.throttling.ScopedThrottle"],
    "DEFAULT_THROTTLE_RATES": {"account": "30/min", "code": "20/hour", "photo": "120/hour"},
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "config.errors.api_exception_handler",
}
SPECTACULAR_SETTINGS = {
    "TITLE": "PD Monitor API",
    "VERSION": "1",
    "DESCRIPTION": "For the patient and doctor apps. See docs/api.md for how the calls fit together.",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

# ---- Security ----
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("HTTPS_REDIRECT", True)
    SECURE_REDIRECT_EXEMPT = [r"^internal/", r"^health/", r"^metrics$"]  # reached directly, inside the private network
    SECURE_HSTS_SECONDS = int(env("HSTS_SECONDS", "3600"))
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# ---- Logs carry record numbers, never names or readings ----
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "config.logs.JsonFormatter"}, "plain": {"format": "%(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain" if DEBUG else "json"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
# The page for trying the platform out in a browser, with made-up readings. Leave it off in production.
TEST_PAGE = env_bool("TEST_PAGE", DEBUG)
TRIAL = False  # config/settings_trial.py
METRICS_TOKEN = env("METRICS_TOKEN", "")
