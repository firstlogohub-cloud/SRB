import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

LOCAL_BASE_DIR = Path(__file__).resolve().parent.parent
if load_dotenv:
    load_dotenv(LOCAL_BASE_DIR / ".env", override=True)
os.environ.setdefault("IS_PRODUCTION", "False")

from .settings import *  # noqa: E402,F403,F401


def env(name, default=""):
    return os.environ.get(name, default)  # noqa: F405


def env_bool(name, default=False):
    value = env(name, str(default))
    return value.lower() in {"1", "true", "yes", "on"}


def env_list(name, default):
    value = env(name, default)
    return [item.strip() for item in value.split(",") if item.strip()]


IS_PRODUCTION = env_bool("IS_PRODUCTION", False)
DEBUG = env_bool("DEBUG", True)
SECRET_KEY = env("SECRET_KEY", SECRET_KEY)  # noqa: F405
BASE_DOMAIN = env("BASE_DOMAIN", "localhost")
#ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1,.localhost,.ngrok-free.app,.ngrok-free.dev")
ALLOWED_HOSTS = ["*"]


DATABASES = {
    "default": {
        "ENGINE": env("LOCAL_DB_ENGINE", "django_tenants.postgresql_backend"),
        "NAME": env("LOCAL_DB_NAME", "srb_local"),
        "USER": env("LOCAL_DB_USER", "postgres"),
        "PASSWORD": env("LOCAL_DB_PASSWORD", ""),
        "HOST": env("LOCAL_DB_HOST", "127.0.0.1"),
        "PORT": env("LOCAL_DB_PORT", "5432"),
        "TEST": {
            "NAME": env("LOCAL_TEST_DB_NAME", "test_srb_local"),
        },
    }
}

if env("LOCAL_LEGACY_DB_NAME"):
    DATABASES["legacy"] = {
        "ENGINE": env("LOCAL_LEGACY_DB_ENGINE", "django.db.backends.mysql"),
        "NAME": env("LOCAL_LEGACY_DB_NAME"),
        "USER": env("LOCAL_LEGACY_DB_USER"),
        "PASSWORD": env("LOCAL_LEGACY_DB_PASSWORD"),
        "HOST": env("LOCAL_LEGACY_DB_HOST", "127.0.0.1"),
        "PORT": env("LOCAL_LEGACY_DB_PORT", "3306"),
    }

STATIC_ROOT = BASE_DIR / "staticfiles"  # noqa: F405
STATICFILES_DIRS = [BASE_DIR / "static"]  # noqa: F405
LOCAL_MEDIA_ROOT = env("LOCAL_MEDIA_ROOT")
MEDIA_ROOT = Path(LOCAL_MEDIA_ROOT) if LOCAL_MEDIA_ROOT else BASE_DIR / "media"  # noqa: F405
FRONTEND_BASE_URL = env("FRONTEND_BASE_URL", "http://localhost:8000")
REDIS_URL = env("REDIS_URL", "redis://127.0.0.1:6379/0")
SUPPORT_WHATSAPP_NUMBER = env("SUPPORT_WHATSAPP_NUMBER", "966506639127")
PWA_SERVICE_WORKER_PATH = str(BASE_DIR / "static" / "js" / "serviceworker.js")  # noqa: F405
LOGIN_URL = "/login_user/"
SESSION_COOKIE_DOMAIN = env("SESSION_COOKIE_DOMAIN") or None
CSRF_COOKIE_DOMAIN = env("CSRF_COOKIE_DOMAIN") or None
LOCAL_TENANT_DOMAIN_SUFFIX = env("LOCAL_TENANT_DOMAIN_SUFFIX", "localhost")
LOCAL_TUNNEL_HOST_SUFFIXES = tuple(env_list("LOCAL_TUNNEL_HOST_SUFFIXES", ".ngrok-free.dev,.ngrok.io"))
TENANT_PUBLIC_HOSTNAMES = [
    "localhost",
    "127.0.0.1",
    BASE_DOMAIN,
]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "localhost")
EMAIL_PORT = int(env("EMAIL_PORT", "25"))
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", False)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "no-reply@localhost")
WHATSAPP_API_BASE_URL = env("WHATSAPP_API_BASE_URL", "https://graph.facebook.com/v22.0")
WHATSAPP_OTP_PROVIDER = env("WHATSAPP_OTP_PROVIDER", "meta")
WHATSAPP_OTP_PHONE_NUMBER_ID = env("WHATSAPP_OTP_PHONE_NUMBER_ID", "")
WHATSAPP_OTP_ACCESS_TOKEN = env("WHATSAPP_OTP_ACCESS_TOKEN", "")
WHATSAPP_OTP_TEMPLATE_NAME = env("WHATSAPP_OTP_TEMPLATE_NAME", "password_reset_otp")
WHATSAPP_OTP_TEMPLATE_LANGUAGE = env("WHATSAPP_OTP_TEMPLATE_LANGUAGE", "ar")
WHATSAPP_OTP_DEFAULT_COUNTRY_CODE = env("WHATSAPP_OTP_DEFAULT_COUNTRY_CODE", "966")
WHATSAPP_OTP_ALLOW_LOCAL_SEND = env_bool("WHATSAPP_OTP_ALLOW_LOCAL_SEND", False)
WHATSAPP_BUSINESS_VISIBLE = env_bool("WHATSAPP_BUSINESS_VISIBLE", False)
TWILIO_ACCOUNT_SID = env("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = env("TWILIO_AUTH_TOKEN", "")
TWILIO_WHATSAPP_FROM = env("TWILIO_WHATSAPP_FROM", "")
CARTAT_ACCESS_TOKEN = env("CARTAT_ACCESS_TOKEN", "")
CARTAT_TEXT_ENDPOINT = env("CARTAT_TEXT_ENDPOINT", "https://api.cartat.net/message/text")
