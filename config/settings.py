import os
from pathlib import Path

import dj_database_url
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent

# No próprio computador não precisa configurar nada. Com SECRET_KEY definida, os detalhes dos erros ficam escondidos.
DEBUG = os.environ.get("DEBUG", "0" if os.environ.get("SECRET_KEY") else "1") == "1"
SECRET_KEY = os.environ.get("SECRET_KEY") or get_random_secret_key()
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = ["django.contrib.staticfiles", "web", "historico"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "web.seguranca.politica_de_conteudo",
    "web.seguranca.recusar_outros_sites",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": ["django.template.context_processors.request", "web.contexto.menu"],
        },
    }
]

# O histórico fica em um arquivo SQLite. Para usar outro banco, defina DATABASE_URL, por exemplo
# postgres://usuario:senha@servidor:5432/falta_um, e rode manage.py migrate.
DATABASES = {
    "default": dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'historico.sqlite3'}", conn_health_checks=True)
}

# O painel não tem login. Por isso, com SECRET_KEY definida (fora do próprio computador), ele e o
# registro ficam desligados até alguém ligar de propósito com HISTORICO=1.
HISTORICO_LIGADO = os.environ.get("HISTORICO", "1" if DEBUG else "0") == "1"

# A foto não é guardada, só o que o modelo viu nela, na memória e por uma hora.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "TIMEOUT": 60 * 60,
        "OPTIONS": {"MAX_ENTRIES": 200},
    }
}

FOTO_MAXIMA = 12 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 4 * 1024 * 1024

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_TZ = True
STATIC_URL = "static/"
STATICFILES_DIRS = [("esteira", BASE_DIR / "esteira")]
STATIC_ROOT = BASE_DIR / "estaticos"
X_FRAME_OPTIONS = "DENY"
