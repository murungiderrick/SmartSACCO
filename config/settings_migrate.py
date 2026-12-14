from django.core.exceptions import ImproperlyConfigured
from dotenv import dotenv_values

from .settings import *
from .settings import BASE_DIR, DATABASES

migration_env = BASE_DIR / '.env.migrate'

if not migration_env.is_file():
    raise ImproperlyConfigured(
        '.env.migrate not found: migrations must run as the owner role.'
    )

owner = dotenv_values(migration_env)

if owner.get('DB_USER') != 'smartsacco_owner':
    raise ImproperlyConfigured(
        '.env.migrate must set DB_USER=smartsacco_owner.'
    )

if not owner.get('DB_PASSWORD', '').strip():
    raise ImproperlyConfigured(
        '.env.migrate must set a non-empty DB_PASSWORD.'
    )

DATABASES['default']['USER'] = owner['DB_USER']
DATABASES['default']['PASSWORD'] = owner['DB_PASSWORD']
