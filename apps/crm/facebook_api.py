"""
Kết nối Facebook Graph API (Messenger Platform) cho Phát Âm Hay CRM.

Tách riêng khỏi services.py vì đây là lớp giao tiếp với hệ thống bên ngoài:
- Đọc cấu hình từ biến môi trường (không hardcode token/secret).
- Gọi Send API để gửi tin trả lời và đọc thông tin Trang để kiểm tra kết nối.
- Chuyển mã lỗi của Meta thành thông báo nghiệp vụ dễ hiểu cho CSKH.

Không có chế độ "giả lập gửi thành công": nếu API không trả message_id thì coi là thất bại.
"""
import hashlib
import hmac
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

GRAPH_HOST = "https://graph.facebook.com"
MESSAGE_MAX_LENGTH = 2000          # giới hạn ký tự của Messenger cho một tin văn bản
STANDARD_WINDOW = timedelta(hours=24)   # cửa sổ trả lời tiêu chuẩn của Meta
HUMAN_AGENT_WINDOW = timedelta(days=7)  # chỉ khi App được duyệt quyền Human Agent

# Mã lỗi phổ biến của Graph API → thông báo cho người dùng CRM.
ERROR_HINTS = {
    "190": "Page Access Token không hợp lệ hoặc đã hết hạn. Hãy tạo token mới và cập nhật FACEBOOK_PAGE_ACCESS_TOKEN.",
    "102": "Phiên đăng nhập Facebook của token đã hết hiệu lực. Hãy tạo lại Page Access Token.",
    "10": "Ứng dụng chưa có quyền gửi tin nhắn cho Trang (cần pages_messaging và quyền quản trị Trang).",
    "200": "Thiếu quyền truy cập (pages_messaging / pages_manage_metadata) hoặc ứng dụng chưa được Meta duyệt.",
    "230": "Trang yêu cầu quyền pages_messaging_subscriptions hoặc ứng dụng chưa được duyệt quyền nâng cao.",
    "100": "Tham số gửi không hợp lệ (PSID sai, PSID thuộc Trang khác hoặc nội dung trống).",
    "551": "Người nhận hiện không thể nhận tin nhắn (đã chặn Trang hoặc không khả dụng).",
    "2018278": "Đã quá 24 giờ kể từ tin nhắn cuối của khách. Theo chính sách Meta, không gửi tin thường ngoài khung thời gian này.",
    "2018108": "Khách hàng chưa từng nhắn cho Trang nên không thể gửi tin.",
    "368": "Trang đang bị Meta tạm hạn chế gửi tin nhắn do vi phạm chính sách.",
    "1893063": "Trang đang bị Meta tạm thời hạn chế gửi tin nhắn. Kiểm tra Page Quality / Account Quality trên Meta Business Suite.",
    "4": "Ứng dụng gửi quá nhiều yêu cầu; vui lòng thử lại sau ít phút.",
    "613": "Vượt giới hạn tốc độ gửi tin; vui lòng thử lại sau ít phút.",
    "NETWORK": "Không kết nối được tới máy chủ Facebook (mạng/DNS/timeout).",
    "NO_MESSAGE_ID": "Facebook không trả về mã tin nhắn nên hệ thống không xác nhận là đã gửi.",
}


class GraphAPIError(Exception):
    def __init__(self, message, code=None, subcode=None, http_status=None):
        super().__init__(message)
        self.code = str(code) if code is not None else None
        self.subcode = str(subcode) if subcode is not None else None
        self.http_status = http_status
        self.raw_message = message

    @property
    def error_key(self):
        """Ưu tiên subcode (ví dụ 2018278 ngoài cửa sổ 24h), sau đó mới tới code."""
        if self.subcode and self.subcode in ERROR_HINTS:
            return self.subcode
        return self.code or "UNKNOWN"

    @property
    def specific_hint(self):
        """Nhận diện các lỗi cấu hình hay gặp dựa vào nội dung thông báo của Meta."""
        msg = (self.raw_message or "").lower()
        if "appsecret_proof" in msg:
            return ("FACEBOOK_APP_SECRET không khớp với App đã tạo Page Access Token. Thường do token được tạo từ "
                    "App khác (ví dụ Graph API Explorer) hoặc App Secret bị dán thiếu/thừa ký tự. Lấy App Secret ở "
                    "App settings → Basic của ĐÚNG App đã sinh token, hoặc tạo lại token trong chính App đó.")
        if "does not exist" in msg and "missing permission" in msg:
            return ("Token không đọc được Trang này: FACEBOOK_PAGE_ID không khớp với Trang của token, hoặc đang dùng "
                    "User Access Token thay cho Page Access Token. Dùng Page Access Token của chính Fanpage "
                    "(Messenger API Settings → Generate token) và Page ID của Trang đó.")
        if "session has expired" in msg or "error validating access token" in msg:
            return ERROR_HINTS["190"]
        return None

    @property
    def user_message(self):
        specific = self.specific_hint
        if specific:
            return f"{specific} (Mã lỗi Meta: {self.error_key}. Chi tiết: {self.raw_message})"
        hint = ERROR_HINTS.get(self.error_key)
        return f"{hint} (Mã lỗi Meta: {self.error_key}. Chi tiết: {self.raw_message})" if hint else \
            f"Facebook từ chối yêu cầu (mã {self.error_key}): {self.raw_message}"


# ---------------------------------------------------------------------------
# Cấu hình
# ---------------------------------------------------------------------------
REQUIRED_RECEIVE = ("FACEBOOK_VERIFY_TOKEN", "FACEBOOK_APP_SECRET")
REQUIRED_SEND = ("FACEBOOK_PAGE_ID", "FACEBOOK_PAGE_ACCESS_TOKEN")


def missing_settings(names):
    return [n for n in names if not getattr(settings, n, "")]


def can_receive():
    return not missing_settings(REQUIRED_RECEIVE)


def can_send():
    return not missing_settings(REQUIRED_SEND)


def config_status():
    """Tình trạng tích hợp để hiển thị trên giao diện (không bao giờ trả về giá trị bí mật)."""
    from .models import FacebookOutboundMessage, FacebookWebhookEvent

    now = timezone.now()
    last_event = FacebookWebhookEvent.objects.order_by("-last_received_at").first()
    failed_events = FacebookWebhookEvent.objects.filter(process_status="FAILED",
                                                        last_received_at__gte=now - timedelta(days=1)).count()
    last_failed_send = FacebookOutboundMessage.objects.filter(source="CRM", send_status="FAILED", is_demo=False) \
        .order_by("-created_at").first()
    missing_receive = missing_settings(REQUIRED_RECEIVE)
    missing_send = missing_settings(REQUIRED_SEND)
    warnings = []
    if missing_receive:
        warnings.append("Chưa cấu hình nhận tin (Webhook): thiếu " + ", ".join(missing_receive) + ".")
    if missing_send:
        warnings.append("Chưa cấu hình gửi tin (Send API): thiếu " + ", ".join(missing_send) + ".")
    if not missing_receive and last_event is None:
        warnings.append("Chưa nhận được sự kiện webhook nào từ Meta. Meta không gọi được địa chỉ 127.0.0.1/localhost: "
                        "cần địa chỉ HTTPS công khai (ngrok/Cloudflare Tunnel hoặc tên miền), khai báo Callback URL "
                        "…/crm/facebook/webhook/, Verify Token, bật field messages và đăng ký Trang (Add subscriptions).")
    elif not missing_receive and last_event and now - last_event.last_received_at > timedelta(days=3):
        warnings.append(f"Không nhận được sự kiện webhook từ {timezone.localtime(last_event.last_received_at):%d/%m/%Y %H:%M}. "
                        "Webhook có thể đã ngừng hoạt động.")
    if failed_events:
        warnings.append(f"Có {failed_events} sự kiện webhook xử lý lỗi trong 24 giờ qua.")
    if last_failed_send and last_failed_send.error_code in ("190", "102"):
        warnings.append("Lần gửi gần nhất thất bại do token không hợp lệ/hết hạn.")
    return {
        "can_receive": not missing_receive,
        "can_send": not missing_send,
        "missing_receive": missing_receive,
        "missing_send": missing_send,
        "page_id": settings.FACEBOOK_PAGE_ID or "",
        "api_version": settings.FACEBOOK_GRAPH_API_VERSION,
        "human_agent": settings.FACEBOOK_ALLOW_HUMAN_AGENT_TAG,
        "last_event": last_event,
        "failed_events": failed_events,
        "last_failed_send": last_failed_send,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Gọi API
# ---------------------------------------------------------------------------
def _appsecret_proof(token):
    secret = settings.FACEBOOK_APP_SECRET
    if not secret or not token:
        return None
    return hmac.new(secret.encode(), token.encode(), hashlib.sha256).hexdigest()


def graph_request(method, path, *, params=None, body=None):
    """Gọi Graph API và trả JSON; ném GraphAPIError với code/subcode của Meta khi lỗi."""
    token = settings.FACEBOOK_PAGE_ACCESS_TOKEN
    query = dict(params or {})
    query["access_token"] = token
    proof = _appsecret_proof(token) if settings.FACEBOOK_USE_APPSECRET_PROOF else None
    if proof:
        query["appsecret_proof"] = proof
    url = f"{GRAPH_HOST}/{settings.FACEBOOK_GRAPH_API_VERSION}/{path.lstrip('/')}?{urllib.parse.urlencode(query)}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=settings.FACEBOOK_GRAPH_TIMEOUT) as resp:
            raw = resp.read().decode("utf-8") or "{}"
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        try:
            err = json.loads(exc.read().decode("utf-8")).get("error", {})
        except (ValueError, UnicodeDecodeError):
            err = {}
        raise GraphAPIError(err.get("message") or f"HTTP {exc.code}", code=err.get("code"),
                            subcode=err.get("error_subcode"), http_status=exc.code) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise GraphAPIError(str(getattr(exc, "reason", exc)), code="NETWORK") from exc


def send_text(psid, text, *, tag=None):
    """Send API: POST /{page-id}/messages. Trả message_id khi Meta xác nhận đã nhận yêu cầu gửi."""
    body = {"recipient": {"id": psid}, "message": {"text": text},
            "messaging_type": "MESSAGE_TAG" if tag else "RESPONSE"}
    if tag:
        body["tag"] = tag
    # Gửi qua /me/messages: "me" là chính Trang sở hữu Page Access Token, tránh lỗi lệch Page ID.
    result = graph_request("POST", "me/messages", body=body)
    message_id = result.get("message_id")
    if not message_id:
        raise GraphAPIError("Phản hồi không có message_id", code="NO_MESSAGE_ID")
    return message_id


class ConnectionMismatch(Exception):
    """Token hợp lệ nhưng cấu hình chưa khớp (sai loại token / sai Page ID)."""


def check_connection():
    """Nút 'Kiểm tra kết nối': đọc /me bằng token, xác nhận đây là Page token của đúng FACEBOOK_PAGE_ID.

    Trả dict {id, name}. Ném GraphAPIError (Meta từ chối) hoặc ConnectionMismatch (cấu hình lệch).
    """
    me = graph_request("GET", "me", params={"fields": "id,name"})
    page_id = str(settings.FACEBOOK_PAGE_ID)
    if str(me.get("id")) != page_id:
        try:
            accounts = graph_request("GET", "me/accounts", params={"fields": "id,name", "limit": 50}).get("data", [])
        except GraphAPIError:
            accounts = None
        if accounts is not None:
            names = ", ".join(f"{a.get('name')} (ID {a.get('id')})" for a in accounts) or "không có Trang nào"
            raise ConnectionMismatch(
                f"Đang dùng User Access Token của “{me.get('name')}”, không phải Page Access Token. "
                f"Các Trang tài khoản này quản lý: {names}. Hãy tạo Page Access Token cho Trang có ID {page_id} "
                "(Messenger API Settings → Generate token) rồi cập nhật FACEBOOK_PAGE_ACCESS_TOKEN.")
        raise ConnectionMismatch(
            f"Token thuộc Trang “{me.get('name')}” (ID {me.get('id')}) nhưng FACEBOOK_PAGE_ID đang là {page_id}. "
            f"Sửa FACEBOOK_PAGE_ID={me.get('id')} hoặc tạo token cho đúng Trang.")
    return me


def fetch_sender_name(psid):
    """Lấy tên hiển thị của người nhắn (cần quyền phù hợp). Lỗi thì bỏ qua, không chặn nghiệp vụ."""
    if not can_send():
        return None
    try:
        data = graph_request("GET", psid, params={"fields": "first_name,last_name,name"})
    except GraphAPIError:
        return None
    name = data.get("name") or " ".join(x for x in (data.get("first_name"), data.get("last_name")) if x)
    return name or None
