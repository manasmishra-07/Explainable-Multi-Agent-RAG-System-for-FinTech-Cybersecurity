"""Isolated integration-test configuration; never use for a running service."""
import os

# Set before settings.py loads .env so tests cannot inherit live model execution
# or a real customer database. Explicit live benchmarks use a separate command.
os.environ['APP_MODE'] = 'demo'
os.environ['FINPAY_DATABASE_URL'] = 'sqlite:///:memory:'
os.environ.setdefault('DJANGO_SECRET_KEY', 'isolated-tests-only-not-for-deployment')

from .settings import *  # noqa: F401,F403,E402

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
