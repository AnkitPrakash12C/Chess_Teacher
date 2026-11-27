# """Django settings for the Checkora AI backend."""
# import os
# from pathlib import Path
#
# BASE_DIR = Path(__file__).resolve().parent.parent
#
# SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-before-deploying")
# DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
# ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
#
# INSTALLED_APPS = [
#     "django.contrib.admin",
#     "django.contrib.auth",
#     "django.contrib.contenttypes",
#     "django.contrib.sessions",
#     "django.contrib.messages",
#     "django.contrib.staticfiles",
#     "corsheaders",
#     "rest_framework",
#     "chess_api",
# ]
#
# MIDDLEWARE = [
#     "django.middleware.security.SecurityMiddleware",
#     "django.contrib.sessions.middleware.SessionMiddleware",
#     "corsheaders.middleware.CorsMiddleware",
#     "django.middleware.common.CommonMiddleware",
#     "django.middleware.csrf.CsrfViewMiddleware",
#     "django.contrib.auth.middleware.AuthenticationMiddleware",
#     "django.contrib.messages.middleware.MessageMiddleware",
# ]
#
# ROOT_URLCONF = "config.urls"
#
# TEMPLATES = [
#     {
#         "BACKEND": "django.template.backends.django.DjangoTemplates",
#         "DIRS": [],
#         "APP_DIRS": True,
#         "OPTIONS": {
#             "context_processors": [
#                 "django.template.context_processors.debug",
#                 "django.template.context_processors.request",
#                 "django.contrib.auth.context_processors.auth",
#                 "django.contrib.messages.context_processors.messages",
#             ],
#         },
#     },
# ]
#
# WSGI_APPLICATION = "config.wsgi.application"
# ASGI_APPLICATION = "config.asgi.application"
#
# DATABASES = {
#     "default": {
#         "ENGINE": "django.db.backends.sqlite3",
#         "NAME": BASE_DIR / "db.sqlite3",
#         "OPTIONS": {"timeout": 20},
#     }
# }
#
# AUTH_PASSWORD_VALIDATORS = []
# LANGUAGE_CODE = "en-us"
# TIME_ZONE = "UTC"
# USE_I18N = True
# USE_TZ = True
# STATIC_URL = "static/"
# DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
#
# # ---------------------------------------------------------------- CORS / sessions
# FRONTEND_ORIGINS = [
#     "http://localhost:3000",
#     "http://127.0.0.1:3000",
# ]
# CORS_ALLOWED_ORIGINS = FRONTEND_ORIGINS
# CORS_ALLOW_CREDENTIALS = True
# CSRF_TRUSTED_ORIGINS = FRONTEND_ORIGINS
# SESSION_COOKIE_SAMESITE = "Lax"
# SESSION_COOKIE_AGE = 60 * 60 * 24 * 30  # 30 days
#
# # ---------------------------------------------------------------- Django REST Framework
# REST_FRAMEWORK = {
#     "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
#     "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
#     # Players are tracked by Django's anonymous session, so no DRF auth (and no CSRF
#     # enforcement from SessionAuthentication) is needed for this API.
#     "DEFAULT_AUTHENTICATION_CLASSES": [],
#     "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
#     "UNAUTHENTICATED_USER": None,
# }
#
# # ---------------------------------------------------------------- Stockfish
# # Absolute path to the Stockfish binary on this Windows machine.
# # Override with the STOCKFISH_PATH environment variable if you ever move it.
# STOCKFISH_PATH = os.environ.get("STOCKFISH_PATH", r"D:\Sem8\Chess\stockfish\stockfish.exe")
# STOCKFISH_THREADS = int(os.environ.get("STOCKFISH_THREADS", "2"))
# STOCKFISH_HASH_MB = int(os.environ.get("STOCKFISH_HASH_MB", "128"))
# ANALYSIS_DEPTH = int(os.environ.get("ANALYSIS_DEPTH", "14"))  # move review depth
# HINT_DEPTH = int(os.environ.get("HINT_DEPTH", "16"))  # "Need Assistance" depth
#
# # ---------------------------------------------------------------- AI teacher (optional LLM)
# ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
# ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")

# """Django settings for the Checkora AI backend (local + Render-ready)."""
# import os
# from pathlib import Path
#
# BASE_DIR = Path(__file__).resolve().parent.parent
#
# SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-before-deploying")
# DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
#
# ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"] + [
#     h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()
# ]
# RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME")  # set automatically by Render
# if RENDER_HOST:
#     ALLOWED_HOSTS.append(RENDER_HOST)
#
# INSTALLED_APPS = [
#     "django.contrib.admin",
#     "django.contrib.auth",
#     "django.contrib.contenttypes",
#     "django.contrib.sessions",
#     "django.contrib.messages",
#     "django.contrib.staticfiles",
#     "corsheaders",
#     "rest_framework",
#     "chess_api",
# ]
#
# MIDDLEWARE = [
#     "django.middleware.security.SecurityMiddleware",
#     "django.contrib.sessions.middleware.SessionMiddleware",
#     "corsheaders.middleware.CorsMiddleware",
#     "django.middleware.common.CommonMiddleware",
#     "django.middleware.csrf.CsrfViewMiddleware",
#     "django.contrib.auth.middleware.AuthenticationMiddleware",
#     "django.contrib.messages.middleware.MessageMiddleware",
# ]
#
# ROOT_URLCONF = "config.urls"
#
# TEMPLATES = [
#     {
#         "BACKEND": "django.template.backends.django.DjangoTemplates",
#         "DIRS": [],
#         "APP_DIRS": True,
#         "OPTIONS": {
#             "context_processors": [
#                 "django.template.context_processors.debug",
#                 "django.template.context_processors.request",
#                 "django.contrib.auth.context_processors.auth",
#                 "django.contrib.messages.context_processors.messages",
#             ],
#         },
#     },
# ]
#
# WSGI_APPLICATION = "config.wsgi.application"
# ASGI_APPLICATION = "config.asgi.application"
#
# DATABASES = {
#     "default": {
#         "ENGINE": "django.db.backends.sqlite3",
#         "NAME": BASE_DIR / "db.sqlite3",
#         "OPTIONS": {"timeout": 20},
#     }
# }
#
# AUTH_PASSWORD_VALIDATORS = []
# LANGUAGE_CODE = "en-us"
# TIME_ZONE = "UTC"
# USE_I18N = True
# USE_TZ = True
# STATIC_URL = "static/"
# DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
#
# # ---------------------------------------------------------------- CORS / sessions
# # Add your Vercel URL(s) through the FRONTEND_ORIGINS environment variable
# # (comma-separated, e.g. https://checkora-ai.vercel.app).
# FRONTEND_ORIGINS = [
#     "http://localhost:3000",
#     "http://127.0.0.1:3000",
# ] + [o.strip().rstrip("/") for o in os.environ.get("FRONTEND_ORIGINS", "").split(",") if o.strip()]
# CORS_ALLOWED_ORIGINS = FRONTEND_ORIGINS
# CORS_ALLOW_CREDENTIALS = True
# CSRF_TRUSTED_ORIGINS = FRONTEND_ORIGINS
# SESSION_COOKIE_AGE = 60 * 60 * 24 * 30  # 30 days
#
# if DEBUG:
#     SESSION_COOKIE_SAMESITE = "Lax"
# else:
#     # Production: the Vercel frontend and the API live on different domains, so the
#     # session cookie must be cross-site capable. (Every request also carries game_id,
#     # so gameplay keeps working even if a browser blocks third-party cookies.)
#     SESSION_COOKIE_SAMESITE = "None"
#     SESSION_COOKIE_SECURE = True
#     CSRF_COOKIE_SECURE = True
#     SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
#
# # ---------------------------------------------------------------- Django REST Framework
# REST_FRAMEWORK = {
#     "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
#     "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
#     # Players are tracked by Django's anonymous session, so no DRF auth (and no CSRF
#     # enforcement from SessionAuthentication) is needed for this API.
#     "DEFAULT_AUTHENTICATION_CLASSES": [],
#     "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
#     "UNAUTHENTICATED_USER": None,
# }
#
# # ---------------------------------------------------------------- Stockfish
# # Local Windows default; the Docker image sets STOCKFISH_PATH=/usr/games/stockfish.
# STOCKFISH_PATH = os.environ.get("STOCKFISH_PATH", r"D:\Sem8\Chess\stockfish\stockfish.exe")
# STOCKFISH_THREADS = int(os.environ.get("STOCKFISH_THREADS", "2"))
# STOCKFISH_HASH_MB = int(os.environ.get("STOCKFISH_HASH_MB", "128"))
# ANALYSIS_DEPTH = int(os.environ.get("ANALYSIS_DEPTH", "14"))  # move review depth
# HINT_DEPTH = int(os.environ.get("HINT_DEPTH", "16"))  # "Need Assistance" depth
#
# # ---------------------------------------------------------------- AI teacher (Google Gemini)
# # Get a free key at https://aistudio.google.com/apikey and set GEMINI_API_KEY.
# # Leave it empty and the teacher falls back to its built-in, engine-grounded replies.
# GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
# GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


"""Django settings for the Checkora AI backend (local + Render-ready)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-before-deploying")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"] + [
    h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()
]
RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME")  # set automatically by Render
if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "chess_api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        "OPTIONS": {"timeout": 20},
    }
}

AUTH_PASSWORD_VALIDATORS = []
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------- CORS / sessions
# Add your Vercel URL(s) through the FRONTEND_ORIGINS environment variable
# (comma-separated, e.g. https://checkora-ai.vercel.app).
FRONTEND_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
] + [o.strip().rstrip("/") for o in os.environ.get("FRONTEND_ORIGINS", "").split(",") if o.strip()]
CORS_ALLOWED_ORIGINS = FRONTEND_ORIGINS
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = FRONTEND_ORIGINS
SESSION_COOKIE_AGE = 60 * 60 * 24 * 30  # 30 days

if DEBUG:
    SESSION_COOKIE_SAMESITE = "Lax"
else:
    # Production: the Vercel frontend and the API live on different domains, so the
    # session cookie must be cross-site capable. (Every request also carries game_id,
    # so gameplay keeps working even if a browser blocks third-party cookies.)
    SESSION_COOKIE_SAMESITE = "None"
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ---------------------------------------------------------------- Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    # Players are tracked by Django's anonymous session, so no DRF auth (and no CSRF
    # enforcement from SessionAuthentication) is needed for this API.
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
}

# ---------------------------------------------------------------- Stockfish
# Local Windows default; the Docker image sets STOCKFISH_PATH=/usr/games/stockfish.
# Defaults are tuned for a 512 MB free host. On a PC, raise them: THREADS=2, HASH_MB=128, ANALYSIS_DEPTH=14, HINT_DEPTH=16.
STOCKFISH_PATH = os.environ.get("STOCKFISH_PATH", r"D:\Sem8\Chess\stockfish\stockfish.exe")
STOCKFISH_THREADS = int(os.environ.get("STOCKFISH_THREADS", "1"))
STOCKFISH_HASH_MB = int(os.environ.get("STOCKFISH_HASH_MB", "16"))
ANALYSIS_DEPTH = int(os.environ.get("ANALYSIS_DEPTH", "10"))  # move review depth
HINT_DEPTH = int(os.environ.get("HINT_DEPTH", "12"))  # "Need Assistance" depth

# ---------------------------------------------------------------- AI teacher (Google Gemini)
# Get a free key at https://aistudio.google.com/apikey and set GEMINI_API_KEY.
# Leave it empty and the teacher falls back to its built-in, engine-grounded replies.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")