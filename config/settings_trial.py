"""One container with made-up data, for showing the platform to people (Dockerfile.trial).

Everything in it is lost when it restarts. Never use it for real readings.
"""

from .settings import *  # noqa: F403

TRIAL = TEST_PAGE = MESSAGES_TO_LOG = True
ALLOWED_HOSTS += [".ondigitalocean.app", "localhost"]  # noqa: F405
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": "/tmp/trial.sqlite3",
        "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE"},
    }
}
