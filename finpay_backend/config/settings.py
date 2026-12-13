import os
from pathlib import Path
from datetime import timedelta
import dj_database_url
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / '.env', override=False)
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', '')
if not SECRET_KEY:
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured('Set DJANGO_SECRET_KEY in the local .env')
DEBUG = os.environ.get('DJANGO_DEBUG', 'false').lower() == 'true'
DEMO_MODE = os.environ.get('DEMO_MODE', 'true').lower() == 'true'
ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,testserver').split(',')
INSTALLED_APPS = ['django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles', 'rest_framework', 'rest_framework_simplejwt.token_blacklist', 'corsheaders', 'finpay_backend.core']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware', 'django.contrib.sessions.middleware.SessionMiddleware', 'corsheaders.middleware.CorsMiddleware', 'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware', 'django.contrib.auth.middleware.AuthenticationMiddleware', 'django.contrib.messages.middleware.MessageMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'finpay_backend.config.urls'
MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')
TEMPLATES = [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'APP_DIRS': True, 'OPTIONS': {'context_processors': ['django.template.context_processors.request', 'django.contrib.auth.context_processors.auth', 'django.contrib.messages.context_processors.messages']}}]
WSGI_APPLICATION = 'finpay_backend.config.wsgi.application'
if not os.environ.get('FINPAY_DATABASE_URL'):
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured('Set FINPAY_DATABASE_URL in the private environment')
DATABASES = {'default': dj_database_url.parse(os.environ['FINPAY_DATABASE_URL'], conn_max_age=60)}
AUTH_USER_MODEL = 'core.User'
AUTH_PASSWORD_VALIDATORS = [{'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'}, {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'}, {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'}]
REST_FRAMEWORK = {'DEFAULT_AUTHENTICATION_CLASSES': ['finpay_backend.core.authentication.VersionedAuthentication'], 'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated']}
SIMPLE_JWT = {'ACCESS_TOKEN_LIFETIME': timedelta(minutes=10), 'REFRESH_TOKEN_LIFETIME': timedelta(hours=8), 'ROTATE_REFRESH_TOKENS': True, 'BLACKLIST_AFTER_ROTATION': True, 'SIGNING_KEY': os.environ.get('JWT_SIGNING_KEY', SECRET_KEY), 'UPDATE_LAST_LOGIN': True}
CORS_ALLOWED_ORIGINS = ['http://127.0.0.1:5175', 'http://127.0.0.1:5176', 'http://localhost:5175', 'http://localhost:5176']
if os.environ.get('DJANGO_CORS_ALLOWED_ORIGINS'):
    CORS_ALLOWED_ORIGINS = [value.strip() for value in os.environ['DJANGO_CORS_ALLOWED_ORIGINS'].split(',') if value.strip()]
CSRF_TRUSTED_ORIGINS = [value.strip() for value in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',') if value.strip()]
if os.environ.get('RENDER') == 'true':
    # Render terminates TLS and supplies the original request protocol.
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True
    if os.environ.get('RENDER_EXTERNAL_HOSTNAME'):
        ALLOWED_HOSTS.append(os.environ['RENDER_EXTERNAL_HOSTNAME'])
USE_TZ = True
TIME_ZONE = 'UTC'
STATIC_URL = '/static/'
STATIC_ROOT = ROOT / 'finpay_backend/staticfiles'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
