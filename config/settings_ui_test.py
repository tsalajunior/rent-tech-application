from django.core.exceptions import ImproperlyConfigured

from .settings import *


if DATABASES["default"]["NAME"] != "renttech_test":
    raise ImproperlyConfigured(
        "Les tests UI doivent utiliser la base PostgreSQL renttech_test."
    )

if DATABASES["default"]["HOST"] not in {"db-test", "127.0.0.1"}:
    raise ImproperlyConfigured(
        "Les tests UI doivent se connecter au service PostgreSQL de test."
    )

DEBUG = False
UI_TEST_MODE = True
SECRET_KEY = "renttech-ui-tests-only-secret-key"
UI_TEST_PASSWORD = "RentTechUiTest!2468"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "web-test", "testserver"]
CSRF_TRUSTED_ORIGINS = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://web-test:8000",
]
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_SSL_REDIRECT = False
