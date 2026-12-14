"""
Django settings for Norelia project.
Production-ready configuration for Korean Cosmetics Shop.
"""

from pathlib import Path
from decimal import Decimal
import environ
import os

# Build paths inside the project
BASE_DIR = Path(__file__).resolve().parent.parent

# Initialize environment variables
env = environ.Env(
    DEBUG=(bool, False)
)

# Read .env file
environ.Env.read_env(os.path.join(BASE_DIR, '.env'))

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env('SECRET_KEY', default='django-insecure-change-this-in-production-2026')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env('DEBUG')

ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sites',
    'django.contrib.sitemaps',
    
    # Third party apps
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
    # Prepared for future Facebook login
    # 'allauth.socialaccount.providers.facebook',
    'crispy_forms',
    'crispy_bootstrap5',
    
    # Local apps
    'apps.core.apps.CoreConfig',
    'apps.accounts.apps.AccountsConfig',
    'apps.shop.apps.ShopConfig',
    'apps.inventory.apps.InventoryConfig',
    'apps.orders.apps.OrdersConfig',
    'apps.invoices.apps.InvoicesConfig',
    'apps.shipping.apps.ShippingConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',  # Static files
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'allauth.account.middleware.AccountMiddleware',  # Django Allauth
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'apps.core.context_processors.site_settings',
                'apps.core.context_processors.analytics',
                'apps.shop.context_processors.cart',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# MySQL driver: use mysqlclient if available, otherwise pure-Python PyMySQL
try:
    import MySQLdb  # noqa: F401
except ImportError:
    try:
        import pymysql
        pymysql.version_info = (2, 2, 1, 'final', 0)  # satisfy Django's mysqlclient version check
        pymysql.install_as_MySQLdb()
    except ImportError:
        pass

# Database
DB_ENGINE = env('DB_ENGINE', default='django.db.backends.sqlite3')
DB_NAME = env('DB_NAME', default='db.sqlite3')
DB_HOST = env('DB_HOST', default='')
DB_PORT = env('DB_PORT', default='')

# If MySQL is configured for localhost but no server is running, fall back to SQLite
# so the admin can still load instead of throwing a 500 error.
if DB_ENGINE == 'django.db.backends.mysql' and DB_HOST in {'localhost', '127.0.0.1', '::1'}:
    try:
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        sock.connect((DB_HOST, int(DB_PORT or 3306)))
        sock.close()
    except (OSError, ValueError):
        DB_ENGINE = 'django.db.backends.sqlite3'
        DB_NAME = 'db.sqlite3'
        DB_HOST = ''
        DB_PORT = ''

DATABASES = {
    'default': {
        'ENGINE': DB_ENGINE,
        'NAME': str(BASE_DIR / DB_NAME) if DB_ENGINE == 'django.db.backends.sqlite3' else DB_NAME,
        'USER': env('DB_USER', default=''),
        'PASSWORD': env('DB_PASSWORD', default=''),
        'HOST': DB_HOST,
        'PORT': DB_PORT,
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'bg'
TIME_ZONE = 'Europe/Sofia'
USE_I18N = True
USE_TZ = False

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static'] if (BASE_DIR / 'static').exists() else []

# WhiteNoise configuration
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "config.storage.NonStrictManifestStaticFilesStorage",
    },
}

# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Authentication
AUTH_USER_MODEL = 'auth.User'

# Django Allauth configuration
SITE_ID = 1
SITE_URL = env('SITE_URL', default='https://norelia.bg')

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
]

ACCOUNT_LOGIN_METHODS = {'email'}
ACCOUNT_SIGNUP_FIELDS = ['email*', 'password1*', 'password2*']
ACCOUNT_EMAIL_VERIFICATION = env('ACCOUNT_EMAIL_VERIFICATION', default='optional')
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_SESSION_REMEMBER = True
LOGIN_REDIRECT_URL = '/'
ACCOUNT_LOGOUT_REDIRECT_URL = '/'
ACCOUNT_RATE_LIMITS = {
    'login_failed': '5/5m',
}

# Social Account Settings
SOCIALACCOUNT_PROVIDERS = {
    'google': {
        'SCOPE': [
            'profile',
            'email',
        ],
        'AUTH_PARAMS': {
            'access_type': 'online',
        },
        'APP': {
            'client_id': env('GOOGLE_CLIENT_ID', default=''),
            'secret': env('GOOGLE_SECRET', default=''),
            'key': ''
        }
    },
    # Prepared for future
    # 'facebook': {
    #     'METHOD': 'oauth2',
    #     'SCOPE': ['email', 'public_profile'],
    #     'AUTH_PARAMS': {'auth_type': 'reauthenticate'},
    #     'FIELDS': [
    #         'id',
    #         'email',
    #         'name',
    #         'first_name',
    #         'last_name',
    #     ],
    #     'APP': {
    #         'client_id': env('FACEBOOK_CLIENT_ID', default=''),
    #         'secret': env('FACEBOOK_SECRET', default=''),
    #         'key': ''
    #     }
    # }
}

# Crispy Forms
CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = "bootstrap5"

# Email configuration
EMAIL_BACKEND = env('EMAIL_BACKEND', default='django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = env('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_PORT = env.int('EMAIL_PORT', default=587)
EMAIL_USE_SSL = env.bool('EMAIL_USE_SSL', default=False)
EMAIL_USE_TLS = env.bool('EMAIL_USE_TLS', default=True)
EMAIL_HOST_USER = env('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', default='')
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', default='noreply@norelia.com')

# Contact page
CONTACT_PHONE = env('CONTACT_PHONE', default='0899625453')
CONTACT_EMAIL = env('CONTACT_EMAIL', default='administration@norelia.bg')

# Free shipping for orders with a total strictly above this amount (EUR)
FREE_SHIPPING_THRESHOLD = Decimal(env('FREE_SHIPPING_THRESHOLD', default='50'))

# Google Search Console: content of the verification meta tag (HTML tag method)
GOOGLE_SITE_VERIFICATION = env('GOOGLE_SITE_VERIFICATION', default='LrdOLqUAKKVi4pQ1v5W6EvdyJQLdtDN4ljIYYcabSj8')
# Google Tag Manager container (loaded only after cookie consent); Analytics and Ads tags are managed inside GTM
GOOGLE_TAG_MANAGER_ID = env('GOOGLE_TAG_MANAGER_ID', default='GTM-5VRBGD75')
META_PIXEL_ID = env('META_PIXEL_ID', default='28874876162189924')
META_DOMAIN_VERIFICATION = env('META_DOMAIN_VERIFICATION', default='ut2hekbhtxfxwzcpdydy4u6z5s9alt')

# Speedy courier API (credentials come from the contract; keep them in .env)
SPEEDY_API_URL = env('SPEEDY_API_URL', default='https://api.speedy.bg/v1')
SPEEDY_USERNAME = env('SPEEDY_USERNAME', default='')
SPEEDY_PASSWORD = env('SPEEDY_PASSWORD', default='')
SPEEDY_SERVICE_ID = env.int('SPEEDY_SERVICE_ID', default=505)  # 505 = Standard 24h
# VAT group letter (Cyrillic) used on the COD fiscal receipt issued by Speedy: Б = 20% VAT
SPEEDY_VAT_GROUP = env('SPEEDY_VAT_GROUP', default='\u0411')
SPEEDY_DEFAULT_WEIGHT = env.float('SPEEDY_DEFAULT_WEIGHT', default=1.0)

# Security Settings
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    X_FRAME_OPTIONS = 'DENY'

CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=['http://localhost:8000'])

# Session settings
SESSION_COOKIE_AGE = 1209600  # 2 weeks
SESSION_SAVE_EVERY_REQUEST = True

# Messages
from django.contrib.messages import constants as messages
MESSAGE_TAGS = {
    messages.DEBUG: 'debug',
    messages.INFO: 'info',
    messages.SUCCESS: 'success',
    messages.WARNING: 'warning',
    messages.ERROR: 'danger',
}

# Logging: write server errors (500) to logs/django_errors.log
LOG_DIR = BASE_DIR / 'logs'
try:
    LOG_DIR.mkdir(exist_ok=True)
    _error_handler = {
        'class': 'logging.FileHandler',
        'filename': str(LOG_DIR / 'django_errors.log'),
        'level': 'ERROR',
        'encoding': 'utf-8',
    }
except OSError:
    _error_handler = {'class': 'logging.StreamHandler', 'level': 'ERROR'}

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'error_file': _error_handler},
    'loggers': {
        'django': {'handlers': ['error_file'], 'level': 'ERROR', 'propagate': True},
    },
}

# Invoice settings
INVOICE_START_NUMBER = 1

# VAT Rate (20% for Bulgaria)
VAT_RATE = 0.20

# Minimum stock alert
MINIMUM_STOCK_LEVEL = 10

# Pagination
PRODUCTS_PER_PAGE = 12
ORDERS_PER_PAGE = 20
