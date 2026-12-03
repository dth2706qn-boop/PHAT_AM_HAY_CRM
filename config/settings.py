"""
Cấu hình Django – Hệ thống CRM quản lý Hành trình Khách hàng và Học viên – Phát Âm Hay.

Các giá trị nhạy cảm (SECRET_KEY, DEBUG, ALLOWED_HOSTS) đọc từ biến môi trường.
Khi chạy ở máy cá nhân có thể dùng giá trị mặc định bên dưới.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path):
    """Nạp file .env (KEY=VALUE) ở thư mục dự án nếu có – không cần cài thêm thư viện.

    Biến đã đặt sẵn trong terminal/hệ thống được ưu tiên (không bị ghi đè).
    """
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        value = value.strip()
        if value == "":
            continue  # dòng để trống giá trị = dùng mặc định của hệ thống
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].strip()
        os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")

# ---------------------------------------------------------------------------
# Bảo mật – KHÔNG dùng SECRET_KEY mặc định khi triển khai thật
# ---------------------------------------------------------------------------
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-only-insecure-key-change-me-before-deploy",
)
DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() in ("1", "true", "yes")
ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if h.strip()
]
CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if o.strip()
]

# ---------------------------------------------------------------------------
# Ứng dụng
# ---------------------------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

# Các Django App nghiệp vụ – mỗi app tương ứng một kho dữ liệu DFD (D1–D7)
LOCAL_APPS = [
    "apps.core",           # Tiện ích dùng chung: RBAC, form, view, lệnh quản trị
    "apps.accounts",       # STAFF (Bảng 24) – hồ sơ nhân sự; tài khoản dùng auth.User + Group
    "apps.crm",            # D1 – LEAD, CONSULTATION_LOG, FACEBOOK_INBOUND_MESSAGE
    "apps.students",       # D2 – STUDENT (+ Student 360° tổng hợp)
    "apps.training",       # D3 – COURSE, CLASS, ENROLLMENT, CLASS_STAFF, SESSION, ATTENDANCE
    "apps.learning",       # D4 – ASSIGNMENT, ASSIGNMENT_RECIPIENT, SUBMISSION
    "apps.feedback",       # D5 – FEEDBACK
    "apps.pronunciation",  # D6 – PRONUNCIATION_ERROR, STUDENT_PRONUNCIATION_PROFILE/ERROR, PRONUNCIATION_HISTORY
    "apps.care",           # D7 – CONVERSATION, MESSAGE, CARE_TICKET, TICKET_HISTORY, CARE_ACTIVITY
    "apps.portal",         # Giao diện Học viên (không có model)
    "apps.dashboard",      # Dashboard nhân sự + báo cáo tổng hợp (không có model)
]

INSTALLED_APPS = DJANGO_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.user_roles",
                "apps.care.context_processors.care_unread_count",
                "apps.learning.context_processors.notification_badges",
            ],
            "builtins": ["apps.core.templatetags.pah_tags"],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ---------------------------------------------------------------------------
# Database – SQLite
# ---------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / os.environ.get("DJANGO_SQLITE_NAME", "db.sqlite3"),
        "OPTIONS": {
            # SQLite chỉ thực thi FOREIGN KEY khi bật PRAGMA – Django bật sẵn.
            "timeout": 20,
        },
    }
}

# ---------------------------------------------------------------------------
# Xác thực – dùng model USER theo ERD
# ---------------------------------------------------------------------------
# Tài khoản: django.contrib.auth.User mặc định (không khai báo AUTH_USER_MODEL riêng).
# Vai trò: Django Group ADMIN, CSKH, TEACHER, TA, STUDENT.
LOGIN_URL = "login"
AUTHENTICATION_BACKENDS = ["apps.core.rbac.StaffStatusBackend"]
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "login"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------------------------------------------------------
# Ngôn ngữ & thời gian
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static files
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Bài nộp âm thanh/video KHÔNG lưu trên máy chủ: chỉ lưu đường dẫn (file_url)
# tới Google Drive/Cloud Storage. Danh sách tên miền được chấp nhận:
SUBMISSION_ALLOWED_URL_HOSTS = [
    h.strip()
    for h in os.environ.get(
        "SUBMISSION_ALLOWED_URL_HOSTS",
        "drive.google.com,docs.google.com,storage.googleapis.com,onedrive.live.com,1drv.ms,dropbox.com,www.dropbox.com",
    ).split(",")
    if h.strip()
]

# ---------------------------------------------------------------------------
# Tệp tải lên (file ghi âm/tài liệu đánh giá đầu vào)
# Tệp KHÔNG được phục vụ công khai qua /media/: chỉ tải qua view có kiểm tra quyền.
# ---------------------------------------------------------------------------
MEDIA_ROOT = Path(os.environ.get("DJANGO_MEDIA_ROOT") or BASE_DIR / "media")
MEDIA_URL = "/media/"
ASSESSMENT_MAX_AUDIO_MB = int(os.environ.get("ASSESSMENT_MAX_AUDIO_MB", "20"))
ASSESSMENT_MAX_ATTACHMENT_MB = int(os.environ.get("ASSESSMENT_MAX_ATTACHMENT_MB", "10"))
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# ---------------------------------------------------------------------------
# Facebook Page Messenger (Graph API) – nhận tin qua Webhook, gửi trả lời qua Send API.
# Không hardcode token/secret: chỉ đọc từ biến môi trường (xem FACEBOOK_META_SETUP_GUIDE.md).
# ---------------------------------------------------------------------------
FACEBOOK_VERIFY_TOKEN = os.environ.get("FACEBOOK_VERIFY_TOKEN", "").strip()
FACEBOOK_APP_SECRET = os.environ.get("FACEBOOK_APP_SECRET", "").strip()
FACEBOOK_PAGE_ID = os.environ.get("FACEBOOK_PAGE_ID", "").strip()
FACEBOOK_PAGE_ACCESS_TOKEN = os.environ.get("FACEBOOK_PAGE_ACCESS_TOKEN", "").strip()
FACEBOOK_GRAPH_API_VERSION = os.environ.get("FACEBOOK_GRAPH_API_VERSION", "v26.0").strip()
# Gửi appsecret_proof kèm mọi lệnh gọi Graph API (khuyến nghị). Đặt False chỉ khi cần chẩn đoán.
FACEBOOK_USE_APPSECRET_PROOF = os.environ.get("FACEBOOK_USE_APPSECRET_PROOF", "True").lower() in ("1", "true", "yes")
FACEBOOK_GRAPH_TIMEOUT = int(os.environ.get("FACEBOOK_GRAPH_TIMEOUT", "15"))
# Chỉ bật khi App đã được Meta duyệt quyền "Human Agent" (cho phép trả lời trong 7 ngày bằng tag HUMAN_AGENT).
FACEBOOK_ALLOW_HUMAN_AGENT_TAG = os.environ.get("FACEBOOK_ALLOW_HUMAN_AGENT_TAG", "False").lower() in ("1", "true", "yes")

# Bảo mật cookie khi chạy production (DEBUG=False)

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# YouTube bắt buộc trình duyệt gửi header Referer khi nhúng video (nếu thiếu sẽ báo
# "Lỗi 153 – Lỗi cấu hình trình phát"). Mặc định của Django là "same-origin" nên không
# gửi Referer sang youtube.com. "strict-origin-when-cross-origin" chỉ gửi tên miền
# (không gửi đường dẫn/tham số) khi sang site khác – an toàn và đúng khuyến nghị của YouTube.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
