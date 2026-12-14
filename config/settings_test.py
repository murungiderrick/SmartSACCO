
# Isolated settings for automated tests.
# This configuration does not change the main PostgreSQL settings.

from .settings import *

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
