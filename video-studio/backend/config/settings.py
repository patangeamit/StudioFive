import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

load_dotenv(PROJECT_ROOT / ".env")


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


SECRET_KEY = os.getenv(
    "DJANGO_SECRET_KEY",
    "local-dev-only-insecure-secret-key-change-in-env",
)
DEBUG = _env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS", ["127.0.0.1", "localhost"])

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "apps.projects",
    "apps.scripts",
    "apps.storyboards",
    "apps.providers",
    "apps.rendering",
    "apps.jobs",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

raw_db_path = Path(os.getenv("STUDIO_DB_PATH", "backend/db.sqlite3"))
DB_PATH = raw_db_path if raw_db_path.is_absolute() else PROJECT_ROOT / raw_db_path
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(DB_PATH),
        "OPTIONS": {
            "timeout": 20,
        },
    }
}

raw_storage_dir = Path(os.getenv("STUDIO_STORAGE_DIR", "storage/projects"))
STUDIO_STORAGE_DIR = (
    raw_storage_dir if raw_storage_dir.is_absolute() else PROJECT_ROOT / raw_storage_dir
)
STUDIO_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

CORS_ALLOWED_ORIGINS = _env_list(
    "CORS_ALLOWED_ORIGINS",
    ["http://localhost:5173", "http://127.0.0.1:5173"],
)
CORS_EXPOSE_HEADERS = [
    "X-Audio-Duration-Seconds",
    "X-Elapsed-Seconds",
    "X-Render-Elapsed-Seconds",
    "X-Sample-Rate",
    "X-Provider-Id",
    "X-Speaker-Id",
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
    "EXCEPTION_HANDLER": "core.exceptions.api_exception_handler",
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Studio defaults
DEFAULT_EXPORT_WIDTH = int(os.getenv("DEFAULT_EXPORT_WIDTH", "1920"))
DEFAULT_EXPORT_HEIGHT = int(os.getenv("DEFAULT_EXPORT_HEIGHT", "1080"))
DEFAULT_EXPORT_FPS = int(os.getenv("DEFAULT_EXPORT_FPS", "60"))

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OPENAI_API_KEY_ENV = "OPENAI_API_KEY"
GEMINI_API_KEY_ENV = "GEMINI_API_KEY"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
INDIC_SPEAK_ENDPOINT = os.getenv("INDIC_SPEAK_ENDPOINT", "")
TTS_HTTP_ENDPOINT = os.getenv("TTS_HTTP_ENDPOINT", "")
TTS_HTTP_API_KEY_ENV = "TTS_HTTP_API_KEY"
