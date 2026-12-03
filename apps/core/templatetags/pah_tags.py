"""Bộ lọc hiển thị dùng chung (trạng thái → màu, tiền tệ)."""
from django import template
from django.utils.html import format_html

register = template.Library()

# Quy ước màu dùng chung cho Admin, Giáo viên, Trợ giảng và CSKH:
# xanh = hoàn tất/đang hoạt động; vàng = đang chờ; đỏ = hủy/từ chối/rủi ro;
# xanh dương = mới/lên lịch/nháp; xám = đóng/không xử lý/mức thấp.
GREEN = {
    "DELIVERED", "ACTIVE", "PAID", "CONVERTED", "OPEN", "IN_PROGRESS", "COMPLETED",
    "PRESENT", "PUBLISHED", "REVIEWED", "APPROVED", "IMPROVED", "RESOLVED",
    "STUDENT", "LEAD", "ASSIGNED", "READ", "VERIFIED", "IN_PROGRESS",
    "OPEN", "ACTIVE", "PAID", "CONVERTED", "COMPLETED", "APPROVED",
}
AMBER = {
    "PENDING", "WAITLISTED", "WAITING", "WAITING_WORK", "CONSULTING", "REGISTERED", "LATE",
    "UNDER_REVIEW", "PENDING_REVIEW", "IMPROVING", "WAITING_RESPONSE",
    "SUBMITTED", "EXCUSED", "UNVERIFIED", "WAITING", "PENDING",
    "CONSULTING", "REGISTERED", "LATE", "NEW_REQUEST",
}
RED = {
    "CANCELLED", "UNPAID", "ABSENT", "REJECTED", "NOT_CONTINUING", "INACTIVE",
    "HIGH", "FAILED", "EXPIRED", "DECLINED", "BLOCKED",
}
BLUE = {"NEW", "PLANNED", "SCHEDULED", "DRAFT", "MEDIUM", "CREATED", "ACCEPTED", "UNKNOWN"}
GRAY = {"CLOSED", "IGNORED", "LOW", "SENT", "ARCHIVED"}


@register.filter
def badge(obj, field):
    """{{ obj|badge:"lead_status" }} → nhãn tiếng Việt có màu theo mã trạng thái."""
    value = getattr(obj, field, None)
    label = getattr(obj, f"get_{field}_display", lambda: value)()
    return status_badge(value, label)


@register.simple_tag
def status_badge(value, label=None):
    if value in (None, ""):
        return "–"
    cls = ("s-green" if value in GREEN else "s-amber" if value in AMBER else "s-red" if value in RED
           else "s-blue" if value in BLUE else "s-gray")
    return format_html('<span class="status-badge {}">{}</span>', cls, label or value)


@register.filter
def vnd(value):
    try:
        return f"{int(value):,}".replace(",", ".") + " đ"
    except (TypeError, ValueError):
        return "–"


@register.filter
def get_item(d, key):
    return d.get(key) if hasattr(d, "get") else None


@register.filter
def chip(obj, field):
    """Nhãn trạng thái kiểu 'chip' cho giao diện Học viên."""
    value = getattr(obj, field, None)
    label = getattr(obj, f"get_{field}_display", lambda: value)()
    cls = ("green" if value in GREEN else "amber" if value in AMBER else "" if value in RED
           else "purple" if value in BLUE else "gray")
    return format_html('<span class="chip {}">{}</span>', cls, label)
