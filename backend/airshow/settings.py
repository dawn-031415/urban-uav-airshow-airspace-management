"""
Django settings for airshow project.

城市无人机飞行表演空域管理系统。
数据库账号以 docker-compose.yml 为准（work_db / gaussdb / dev_pass）。
"""

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

# 生产化 P1（T-A06）：SECRET_KEY 从环境变量读取。
# 开发环境（DJANGO_DEBUG=1）保留内置默认值，保证本地容器开箱即用；
# 生产环境（DJANGO_DEBUG=0）若缺值或仍为占位符则直接报错，避免带弱密钥上线。
_DEV_SECRET_KEY = "django-insecure-4)4+6b8v9s2%0mbj!!^bx*#7$pjh$6z-1)shd#jq_qfp4d*mg2"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if DEBUG:
    SECRET_KEY = SECRET_KEY or _DEV_SECRET_KEY
elif not SECRET_KEY or SECRET_KEY.upper().startswith(("REPLACE_WITH", "CHANGE_ME")):
    raise RuntimeError(
        "DJANGO_SECRET_KEY 未设置或仍为占位符：生产环境（DJANGO_DEBUG=0）必须配置强随机密钥。"
    )

# 生产化 P2（B2-01）：开发环境保持宽松；生产（DEBUG=0）必须从 DJANGO_ALLOWED_HOSTS
# （逗号分隔）注入主机名，缺省为空列表会在请求时返回 400 DisallowedHost。
if DEBUG:
    ALLOWED_HOSTS = ["localhost", "127.0.0.1", "0.0.0.0", "*"]
else:
    ALLOWED_HOSTS = [
        host.strip()
        for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")
        if host.strip()
    ]


# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # GIS 必须在业务 app 之前，且数据库使用 postgis backend
    "django.contrib.gis",
    "rest_framework",
    "rest_framework_simplejwt",
    "corsheaders",
    # 业务应用
    "accounts",
    "airspace",
    "applications",
    "audit",
    "compliance",       # 合规规则引擎（参考江西低空运行平台 rules.js / db.js）
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # 操作日志兜底：记录写请求，业务动作由 audit.services.log_action 显式记录
    "audit.middleware.OperationLogMiddleware",
]

ROOT_URLCONF = "airshow.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "airshow.wsgi.application"


# Database
# 容器内 DB_HOST=postgis；本机直连用 127.0.0.1

DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": os.environ.get("DB_NAME", "work_db"),
        "USER": os.environ.get("DB_USER", "gaussdb"),
        "PASSWORD": os.environ.get("DB_PASSWORD", "dev_pass"),
        "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("DB_PORT", "5432"),
        "CONN_MAX_AGE": 60,
    }
}

# 自定义用户模型：必须在第一次 migrate 之前生效
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Internationalization

LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True  # 不可关闭：全部时间按 UTC 存储，展示层转本地时区


# Static & media

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# 附件存储对象化（B2-02）：可切换 STORAGES。
# - 默认 local：FileSystemStorage，DEBUG=1 本地上传下载行为不变。
# - 生产 s3：django-storages 的 S3 后端兼容 MinIO/S3，凭据与端点全部读环境变量，
#   代码里不写任何厂商密钥。下载统一经 API 流式返回，不暴露存储桶直链。
STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local").strip().lower()
if STORAGE_BACKEND == "s3":
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": os.environ.get("S3_BUCKET_NAME", ""),
                "endpoint_url": os.environ.get("S3_ENDPOINT_URL", ""),
                "access_key": os.environ.get("S3_ACCESS_KEY", ""),
                "secret_key": os.environ.get("S3_SECRET_KEY", ""),
                "region_name": os.environ.get("S3_REGION_NAME", "us-east-1"),
                "default_acl": None,
                "querystring_auth": False,  # 统一走 API 下载，不签发对象直链
            },
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
else:
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }

FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10MB
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024


# Email

MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.console.EmailBackend",
    },
}


# REST framework

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=2),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "AUTH_HEADER_TYPES": ("Bearer",),
}


# CORS（前端 Vite 开发服务器）

if DEBUG:
    # 开发环境：Vite 本地联调白名单，保持现状。
    CORS_ALLOWED_ORIGINS = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    CSRF_TRUSTED_ORIGINS = []
else:
    # 生产化安全收尾（B2-09）：CORS / CSRF 只认环境变量白名单，禁止通配符。
    _cors = os.environ.get("CORS_ALLOWED_ORIGINS", "")
    CORS_ALLOWED_ORIGINS = [o.strip() for o in _cors.split(",") if o.strip()]
    if "*" in CORS_ALLOWED_ORIGINS:
        raise RuntimeError("生产环境 CORS_ALLOWED_ORIGINS 禁止使用通配符 *")
    # CSRF 可信来源同源收紧；缺省跟随 CORS 白名单。
    _csrf = os.environ.get("CSRF_TRUSTED_ORIGINS", _cors)
    CSRF_TRUSTED_ORIGINS = [o.strip() for o in _csrf.split(",") if o.strip()]
CORS_ALLOW_CREDENTIALS = True

# 上传白名单（B2-09）：MIME 与扩展名双白名单；超尺寸 / 非白名单类型返回 400。
# 默认覆盖回归使用的 text/plain 与常见材料类型；生产可按需收紧。
_DEFAULT_UPLOAD_MIME = (
    "text/plain,application/pdf,"
    "application/msword,"
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document,"
    "application/vnd.ms-excel,"
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,"
    "image/jpeg,image/png"
)
UPLOAD_ALLOWED_MIME = {
    m.strip()
    for m in (os.environ.get("UPLOAD_ALLOWED_MIME") or _DEFAULT_UPLOAD_MIME).split(",")
    if m.strip()
}
UPLOAD_ALLOWED_EXT = {
    e.strip().lower().lstrip(".")
    for e in (os.environ.get("UPLOAD_ALLOWED_EXT") or
              "txt,pdf,doc,docx,xls,xlsx,jpg,jpeg,png").split(",")
    if e.strip()
}
