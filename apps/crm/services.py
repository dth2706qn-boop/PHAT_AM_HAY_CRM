"""
Tầng nghiệp vụ D1 – Tiến trình 1.1–1.4 và tiếp nhận Facebook Messenger.

- 1.1 Tạo/cập nhật Lead, kiểm tra trùng theo SĐT chuẩn hóa/email; tiếp nhận tin nhắn Facebook.
- 1.2 Ghi nhật ký tư vấn (CONSULTATION_LOG – chỉ thêm mới).
- 1.3 Giáo viên ghi kết quả đánh giá đầu vào (LEAD.initial_assessment).
- 1.4 Xác nhận đăng ký & thanh toán (REGISTERED) → chuyển đổi tạo/liên kết Student (CONVERTED).
"""
import hashlib
import hmac
import json
from datetime import datetime, timezone as dt_timezone

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q as models_Q
from django.utils import timezone

from apps.core.rbac import RoleCode, has_role
from apps.core.services import require_staff

from .models import (ConsultationLog, FacebookInboundMessage, InteractionType, Lead, LeadStatus,
                     VerificationStatus, normalize_phone)

LEAD_EDITABLE_STATUSES = (LeadStatus.NEW, LeadStatus.CONSULTING, LeadStatus.NOT_CONTINUING)


# ---------------------------------------------------------------------------
# 1.1 Lead
# ---------------------------------------------------------------------------
def find_duplicates(phone, email=None, exclude_lead=None):
    """Lead/Student có thể trùng (SĐT chuẩn hóa hoặc email) – chỉ cảnh báo, không chặn."""
    from apps.students.models import Student

    key = normalize_phone(phone)
    leads = [l for l in Lead.objects.all() if key and normalize_phone(l.phone) == key]
    students = [s for s in Student.objects.all() if key and normalize_phone(s.phone) == key]
    if email:
        leads += list(Lead.objects.filter(email__iexact=email))
        students += list(Student.objects.filter(email__iexact=email))
    if exclude_lead is not None:
        leads = [l for l in leads if l.pk != exclude_lead.pk]
    return list({l.pk: l for l in leads}.values()), list({s.pk: s for s in students}.values())


@transaction.atomic
def save_lead(*, lead, performed_by):
    """Tạo/cập nhật Lead. Trạng thái REGISTERED/CONVERTED chỉ đổi qua service riêng."""
    # [UI-REDESIGN] P1 là tác nghiệp CSKH; Quản lý nhận báo cáo tổng hợp, không sửa Lead.
    require_staff(performed_by, RoleCode.CSKH)
    if lead.pk:
        old = Lead.objects.get(pk=lead.pk)
        if old.lead_status in (LeadStatus.REGISTERED, LeadStatus.CONVERTED) and lead.lead_status != old.lead_status:
            raise ValidationError("Lead đã xác nhận đăng ký/đã chuyển đổi – không đổi trạng thái thủ công.")
        if old.lead_status not in (LeadStatus.REGISTERED, LeadStatus.CONVERTED) and \
                lead.lead_status in (LeadStatus.REGISTERED, LeadStatus.CONVERTED):
            raise ValidationError("Dùng chức năng 'Xác nhận đăng ký & thanh toán' / 'Chuyển đổi'.")
    elif lead.lead_status not in LEAD_EDITABLE_STATUSES:
        raise ValidationError("Lead mới chỉ được ở trạng thái Mới/Đang tư vấn.")
    if lead.assigned_to_id:
        is_new_assignment = not lead.pk or Lead.objects.filter(pk=lead.pk).exclude(assigned_to_id=lead.assigned_to_id).exists()
        if is_new_assignment:
            assignee = lead.assigned_to
            if assignee.staff_status != "ACTIVE" or not assignee.user.is_active:
                raise ValidationError({"assigned_to": "Chỉ được phân công nhân sự có hồ sơ và tài khoản đang hoạt động."})
            if not has_role(assignee.user, RoleCode.CSKH):
                raise ValidationError({"assigned_to": "Lead chỉ được phân công cho nhân sự thuộc Group CSKH."})
    lead.full_clean()
    lead.save()
    return lead


@transaction.atomic
def log_consultation(*, lead, performed_by, interaction_type, channel, content, result=None,
                     next_follow_up_at=None):
    """1.2 – mỗi lần tư vấn tạo một bản ghi mới; tự chuyển NEW → CONSULTING."""
    staff = require_staff(performed_by, RoleCode.CSKH)
    if interaction_type == InteractionType.REGISTRATION_CONFIRMED:
        raise ValidationError("Xác nhận đăng ký phải dùng chức năng riêng.")
    if lead.lead_status == LeadStatus.CONVERTED:
        raise ValidationError("Lead đã chuyển đổi; chăm sóc sau đăng ký thực hiện tại D7.")
    log = ConsultationLog(lead=lead, performed_by=staff, interaction_type=interaction_type, channel=channel,
                          content=content, result=result, next_follow_up_at=next_follow_up_at)
    log.full_clean()
    log.save()
    if lead.lead_status == LeadStatus.NEW:
        lead.lead_status = LeadStatus.CONSULTING
        lead.save(update_fields=["lead_status", "updated_at"])
    return log


@transaction.atomic
def record_initial_assessment(*, lead, assessment, performed_by):
    """1.3 – Giáo viên cung cấp kết quả đánh giá đầu vào, lưu tại D1."""
    staff = require_staff(performed_by, RoleCode.TEACHER,
                          message="Chỉ Giáo viên được ghi kết quả đánh giá đầu vào.")
    if lead.lead_status in (LeadStatus.CONVERTED, LeadStatus.NOT_CONTINUING):
        raise ValidationError("Lead không còn trong giai đoạn tư vấn.")
    if not (assessment or "").strip():
        raise ValidationError("Nội dung đánh giá là bắt buộc.")
    lead.initial_assessment = assessment.strip()
    lead.save(update_fields=["initial_assessment", "updated_at"])
    ConsultationLog.objects.create(lead=lead, performed_by=staff, interaction_type=InteractionType.PLACEMENT_TEST,
                                   channel="IN_PERSON", content="Kết quả đánh giá đầu vào", result=assessment.strip())
    return lead


# ---------------------------------------------------------------------------
# 1.4 Xác nhận đăng ký & thanh toán → chuyển đổi
# ---------------------------------------------------------------------------
@transaction.atomic
def confirm_registration(*, lead, performed_by, payment_confirmed, channel, note):
    """DB-02: REGISTERED chỉ khi đã xác nhận đăng ký VÀ thanh toán; lưu bằng chứng ở CONSULTATION_LOG."""
    staff = require_staff(performed_by, RoleCode.CSKH,
                          message="Chỉ CSKH được xác nhận đăng ký và thanh toán.")
    if lead.lead_status not in (LeadStatus.NEW, LeadStatus.CONSULTING):
        raise ValidationError("Chỉ xác nhận đăng ký cho Lead đang ở trạng thái Mới/Đang tư vấn.")
    if not payment_confirmed:
        raise ValidationError("Chưa xác nhận thanh toán – không thể chuyển sang REGISTERED.")
    if not (note or "").strip():
        raise ValidationError("Cần ghi nội dung xác nhận (khóa học, hình thức/chứng từ thanh toán).")
    ConsultationLog.objects.create(lead=lead, performed_by=staff,
                                   interaction_type=InteractionType.REGISTRATION_CONFIRMED,
                                   channel=channel, content=note.strip(), result="Đã xác nhận đăng ký và thanh toán")
    lead.lead_status = LeadStatus.REGISTERED
    lead.save(update_fields=["lead_status", "updated_at"])
    return lead


def registration_confirmation(lead):
    return lead.consultation_logs.filter(interaction_type=InteractionType.REGISTRATION_CONFIRMED) \
        .order_by("-interaction_at").first()


@transaction.atomic
def convert_lead(*, lead, course, performed_by, tuition_fee=None, existing_student=None, student_data=None):
    """DFD 1.4 → 2.2. DB-03: tạo hoặc liên kết Student rồi mới đặt CONVERTED; tạo Enrollment WAITLISTED/PAID.

    Trả về (student, enrollment). Lỗi ở bất kỳ bước nào → rollback toàn bộ.
    """
    staff = require_staff(performed_by, RoleCode.CSKH,
                          message="Chỉ CSKH được chuyển đổi Lead.")
    lead = Lead.objects.select_for_update().get(pk=lead.pk)
    if lead.lead_status == LeadStatus.CONVERTED:
        raise ValidationError("Lead đã được chuyển đổi.")
    if lead.lead_status != LeadStatus.REGISTERED:
        raise ValidationError("Lead phải ở trạng thái 'Đã xác nhận đăng ký & thanh toán'.")
    proof = registration_confirmation(lead)
    if proof is None:
        raise ValidationError("Không tìm thấy bản ghi xác nhận thanh toán của Lead.")
    if course.course_status != "ACTIVE":
        raise ValidationError("Chỉ khóa học đang hoạt động mới được dùng để tạo đăng ký mới.")

    # Tiến trình 2.2 (DFD): tạo/liên kết hồ sơ D2 + ghi danh D3 – cùng transaction với 1.4.
    from apps.training.services import admit_converted_lead
    student, enrollment, link_note = admit_converted_lead(
        lead=lead, course=course, performed_by=performed_by,
        confirmed_by=proof.performed_by, confirmed_at=proof.interaction_at,
        tuition_fee=tuition_fee, existing_student=existing_student,
        student_data=student_data)

    from .models import PlacementAssessment, AssessmentStatus
    baseline = PlacementAssessment.objects.filter(
        lead=lead, assessment_status=AssessmentStatus.COMPLETED,
        pronunciation_score__isnull=False,
    ).order_by("-result_sent_at", "-pk").first()
    if baseline is not None:
        enrollment.entry_assessment = baseline
        enrollment.save(update_fields=["entry_assessment", "updated_at"])

    # Khi Lead chuyển thành học viên, toàn bộ PSID đã xác minh được chuyển theo hồ sơ D2.
    FacebookInboundMessage.objects.filter(linked_lead=lead).update(
        linked_lead=None,
        linked_student=student,
        verification_status=VerificationStatus.STUDENT,
    )
    from .models import FacebookOutboundMessage
    FacebookOutboundMessage.objects.filter(linked_lead=lead).update(linked_lead=None, linked_student=student)

    lead.lead_status = LeadStatus.CONVERTED
    lead.save(update_fields=["lead_status", "updated_at"])
    ConsultationLog.objects.create(lead=lead, performed_by=staff, interaction_type=InteractionType.OTHER,
                                   channel="OTHER", content=f"Chuyển đổi Lead. {link_note}",
                                   result=f"Đăng ký ĐK{enrollment.pk} – {course} – danh sách chờ xếp lớp")
    return student, enrollment


# ---------------------------------------------------------------------------
# Facebook Page Messenger – chỉ tiếp nhận tin nhắn đến (EE-06)
# ---------------------------------------------------------------------------
def verify_signature(raw_body: bytes, signature_header: str) -> bool:
    """Kiểm tra X-Hub-Signature-256 bằng FACEBOOK_APP_SECRET."""
    secret = settings.FACEBOOK_APP_SECRET
    if not secret or not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.split("=", 1)[1])


INQUIRY_KEYWORDS = [
    ("TUITION", ("học phí", "hoc phi", "bao nhiêu tiền", "giá khóa", "giá khoá", "chi phí", "ưu đãi")),
    ("SCHEDULE", ("lịch học", "lich hoc", "mấy giờ", "thứ mấy", "khai giảng", "khi nào học")),
    ("REGISTRATION_CONFIRM", ("đã chuyển khoản", "xác nhận đăng ký", "đăng ký rồi", "đã đóng", "chuyển khoản")),
    ("CURRICULUM", ("chương trình", "lộ trình", "giáo trình", "nội dung khóa", "học những gì")),
    ("INFO_CONFIRM", ("xác nhận thông tin", "số điện thoại của em", "email của em", "sđt")),
    ("COURSE_CONSULT", ("tư vấn", "khóa học", "khoá học", "đăng ký học", "muốn học")),
]


def suggest_inquiry_type(text):
    """Gợi ý nhóm nội dung theo từ khóa – CSKH luôn có thể sửa lại."""
    low = (text or "").lower()
    for code, words in INQUIRY_KEYWORDS:
        if any(w in low for w in words):
            return code
    return None


def _event_key(kind, *parts):
    raw = "|".join(str(p) for p in parts)
    return f"{kind}:{hashlib.sha256(raw.encode()).hexdigest()[:40]}"


def _event_time(event):
    ts = event.get("timestamp")
    return datetime.fromtimestamp(ts / 1000, tz=dt_timezone.utc) if ts else timezone.now()


def _classify_event(event):
    """Trả (event_type, event_key, psid) cho một phần tử messaging[] của webhook."""
    sender = (event.get("sender") or {}).get("id")
    recipient = (event.get("recipient") or {}).get("id")
    if "message" in event:
        msg = event.get("message") or {}
        if msg.get("is_echo"):
            return "echo", _event_key("echo", msg.get("mid") or json.dumps(event, sort_keys=True)), recipient
        return "message", _event_key("msg", msg.get("mid") or json.dumps(event, sort_keys=True)), sender
    if "delivery" in event:
        d = event["delivery"]
        return "delivery", _event_key("dlv", sender, d.get("watermark"), ",".join(d.get("mids") or [])), sender
    if "read" in event:
        return "read", _event_key("read", sender, (event["read"] or {}).get("watermark")), sender
    if "postback" in event:
        pb = event["postback"] or {}
        return "postback", _event_key("pb", pb.get("mid") or f"{sender}-{event.get('timestamp')}"), sender
    return "other", _event_key("other", json.dumps(event, sort_keys=True)), sender


def _store_inbound(event, psid):
    message = event.get("message") or {}
    mid = message.get("mid")
    if not mid or not psid:
        return False
    if FacebookInboundMessage.objects.filter(external_message_id=mid).exists():
        return False
    attachment_url = attachment_type = None
    for att in message.get("attachments") or []:
        attachment_type = att.get("type") or "file"
        attachment_url = (att.get("payload") or {}).get("url")
        if attachment_url:
            break
    text = message.get("text")
    # Tin mới kế thừa định danh đã xác minh của PSID; không bắt CSKH xác minh lại từng tin.
    previous = FacebookInboundMessage.objects.filter(sender_id=psid).order_by("-received_at", "-pk").first()
    data = {
        "external_message_id": mid, "sender_id": psid, "content": text,
        "attachment_url": attachment_url, "attachment_type": attachment_type,
        "received_at": _event_time(event), "inquiry_type": suggest_inquiry_type(text),
    }
    if previous is not None:
        data.update(verification_status=previous.verification_status, linked_lead_id=previous.linked_lead_id,
                    linked_student_id=previous.linked_student_id, conversation_id=previous.conversation_id,
                    sender_name=previous.sender_name)
    else:
        from .facebook_api import fetch_sender_name
        data["sender_name"] = fetch_sender_name(psid)
    inbound = FacebookInboundMessage.objects.create(**data)
    from apps.learning.notifications import notify_facebook_message
    notify_facebook_message(inbound)
    return True


def _store_echo(event, psid):
    """Tin do Trang gửi. Nếu là tin CRM đã gửi (cùng mid) thì bỏ qua; nếu trả lời ngoài CRM thì lưu lịch sử."""
    from .models import FacebookOutboundMessage, OutboundSource, SendStatus
    message = event.get("message") or {}
    mid = message.get("mid")
    if not mid or not psid or FacebookOutboundMessage.objects.filter(external_message_id=mid).exists():
        return False
    latest = FacebookInboundMessage.objects.filter(sender_id=psid).order_by("-received_at", "-pk").first()
    FacebookOutboundMessage.objects.create(
        recipient_psid=psid, content=message.get("text") or "[Tệp/nội dung không phải văn bản]",
        source=OutboundSource.PAGE_ECHO, send_status=SendStatus.SENT, external_message_id=mid,
        sent_at=_event_time(event), created_at=_event_time(event),
        linked_lead_id=latest.linked_lead_id if latest else None,
        linked_student_id=latest.linked_student_id if latest else None)
    return True


def _apply_receipt(event, psid, kind):
    from .models import DeliveryStatus, FacebookOutboundMessage
    data = event.get(kind) or {}
    watermark = data.get("watermark")
    qs = FacebookOutboundMessage.objects.filter(recipient_psid=psid, send_status="SENT")
    when = _event_time(event)
    if kind == "delivery":
        targets = qs.exclude(delivery_status=DeliveryStatus.READ)
        mids = data.get("mids") or []
        if watermark:
            cutoff = datetime.fromtimestamp(watermark / 1000, tz=dt_timezone.utc)
            targets = targets.filter(models_Q(sent_at__lte=cutoff) | models_Q(external_message_id__in=mids))
        elif mids:
            targets = targets.filter(external_message_id__in=mids)
        return targets.update(delivery_status=DeliveryStatus.DELIVERED, delivered_at=when)
    if watermark:
        cutoff = datetime.fromtimestamp(watermark / 1000, tz=dt_timezone.utc)
        return qs.filter(sent_at__lte=cutoff).exclude(delivery_status=DeliveryStatus.READ).update(
            delivery_status=DeliveryStatus.READ, read_at=when)
    return 0


def ingest_webhook_payload(payload: dict) -> int:
    """Xử lý webhook Messenger an toàn và idempotent. Trả về số tin nhắn ĐẾN mới được lưu.

    - Mỗi sự kiện có khóa duy nhất (FACEBOOK_WEBHOOK_EVENT.event_key). Meta gửi lại → chỉ tăng delivery_count.
    - Tin đến: lưu FACEBOOK_INBOUND_MESSAGE (unique theo mid), kế thừa liên kết Lead/Học viên của PSID.
    - Echo: ghi nhận tin Trang trả lời ngoài CRM; delivery/read: cập nhật trạng thái nhận của tin gửi đi.
    - Lỗi của một sự kiện được lưu lại (FAILED) và không làm hỏng các sự kiện khác.
    """
    from .models import FacebookWebhookEvent, WebhookProcessStatus
    created = 0
    if not isinstance(payload, dict) or payload.get("object") != "page":
        return 0
    for entry in payload.get("entry") or []:
        for event in entry.get("messaging") or []:
            event_type, key, psid = _classify_event(event)
            now = timezone.now()
            try:
                with transaction.atomic():
                    log, is_new = FacebookWebhookEvent.objects.select_for_update().get_or_create(
                        event_key=key, defaults={"event_type": event_type, "sender_psid": psid, "payload": event})
                    if not is_new:
                        log.delivery_count += 1
                        log.last_received_at = now
                        log.save(update_fields=["delivery_count", "last_received_at"])
                        continue
            except IntegrityError:
                continue
            try:
                with transaction.atomic():
                    status = WebhookProcessStatus.PROCESSED
                    if event_type == "message":
                        if _store_inbound(event, psid):
                            created += 1
                        else:
                            status = WebhookProcessStatus.IGNORED
                    elif event_type == "echo":
                        status = WebhookProcessStatus.PROCESSED if _store_echo(event, psid) else WebhookProcessStatus.IGNORED
                    elif event_type in ("delivery", "read"):
                        _apply_receipt(event, psid, event_type)
                    else:
                        status = WebhookProcessStatus.IGNORED
                FacebookWebhookEvent.objects.filter(pk=log.pk).update(process_status=status)
            except Exception as exc:  # lưu lỗi để kiểm tra, không trả 500 cho Meta
                FacebookWebhookEvent.objects.filter(pk=log.pk).update(
                    process_status=WebhookProcessStatus.FAILED, error_message=f"{type(exc).__name__}: {exc}"[:2000])
    return created


def _require_unverified(msg):
    if msg.verification_status != VerificationStatus.UNVERIFIED:
        raise ValidationError("Tin nhắn đã được xử lý xác minh.")


@transaction.atomic
def link_message_to_lead(*, message, performed_by, lead=None, new_lead_data=None):
    """Xác minh người gửi là Lead (sẵn có hoặc tạo Lead mới từ nội dung tin nhắn)."""
    staff = require_staff(performed_by, RoleCode.CSKH)
    _require_unverified(message)
    if lead is None:
        if not new_lead_data or not new_lead_data.get("phone"):
            raise ValidationError("Cần số điện thoại để tạo Lead – không tạo Lead chỉ dựa trên tên Facebook.")
        lead = Lead(lead_source="FACEBOOK", learning_need=message.content, assigned_to=staff, **new_lead_data)
        save_lead(lead=lead, performed_by=performed_by)
    # Xác minh theo PSID, không theo từng message: toàn bộ lịch sử của cùng người gửi
    # phải trỏ về một hồ sơ duy nhất. Cho phép Lead đã chuyển đổi sang chính Student đó.
    sender_messages = FacebookInboundMessage.objects.filter(sender_id=message.sender_id).select_related(
        "linked_student"
    )
    for item in sender_messages:
        if item.linked_lead_id and item.linked_lead_id != lead.pk:
            raise ValidationError("PSID này đã được liên kết với một Lead khác.")
        if item.linked_student_id and item.linked_student.converted_from_lead_id != lead.pk:
            raise ValidationError("PSID này đã được xác minh là một học viên khác.")
    sender_messages.update(
        linked_lead=lead,
        linked_student=None,
        conversation=None,
        verification_status=VerificationStatus.LEAD,
    )
    from .models import FacebookOutboundMessage
    FacebookOutboundMessage.objects.filter(recipient_psid=message.sender_id).update(linked_lead=lead, linked_student=None)
    message.refresh_from_db()
    return message


@transaction.atomic
def link_message_to_student(*, message, student, performed_by, conversation=None):
    """Xác minh người gửi là học viên; có thể liên kết Conversation D7 cùng học viên (DB-23)."""
    require_staff(performed_by, RoleCode.CSKH)
    _require_unverified(message)
    if conversation is not None and conversation.student_id != student.pk:
        raise ValidationError("Hội thoại phải thuộc đúng học viên được xác minh.")
    sender_messages = FacebookInboundMessage.objects.filter(sender_id=message.sender_id).select_related(
        "linked_lead", "linked_student"
    )
    for item in sender_messages:
        if item.linked_student_id and item.linked_student_id != student.pk:
            raise ValidationError("PSID này đã được liên kết với một học viên khác.")
        if item.linked_lead_id:
            # Lead cũ chỉ được chấp nhận nếu chính Lead đó đã chuyển thành học viên đang chọn.
            linked_student = getattr(item.linked_lead, "converted_student", None)
            if not linked_student or linked_student.pk != student.pk:
                raise ValidationError("PSID này đã được liên kết với một Lead chưa chuyển thành học viên này.")
    existing_conversation_ids = set(sender_messages.exclude(conversation__isnull=True).values_list(
        "conversation_id", flat=True).distinct())
    target_conversation_id = conversation.pk if conversation is not None else message.conversation_id
    if target_conversation_id is None and len(existing_conversation_ids) == 1:
        target_conversation_id = next(iter(existing_conversation_ids))
    if len(existing_conversation_ids - ({target_conversation_id} if target_conversation_id else set())) > 0:
        raise ValidationError("Các tin nhắn của PSID đang gắn với nhiều hội thoại; cần rà soát trước khi gộp.")
    if target_conversation_id:
        from apps.care.models import Conversation
        if not Conversation.objects.filter(pk=target_conversation_id, student=student).exists():
            raise ValidationError("Hội thoại hiện có không thuộc học viên được xác minh.")
    sender_messages.update(
        linked_lead=None,
        linked_student=student,
        conversation_id=target_conversation_id,
        verification_status=VerificationStatus.STUDENT,
    )
    from .models import FacebookOutboundMessage
    FacebookOutboundMessage.objects.filter(recipient_psid=message.sender_id).update(linked_lead=None, linked_student=student)
    message.refresh_from_db()
    return message


@transaction.atomic
def ignore_message(*, message, performed_by):
    require_staff(performed_by, RoleCode.CSKH)
    _require_unverified(message)
    message.verification_status = VerificationStatus.IGNORED
    message.save(update_fields=["verification_status"])
    return message


def parse_json(raw: bytes):
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None


def can_manage_leads(user):
    return has_role(user, RoleCode.CSKH)



# ---------------------------------------------------------------------------
# Facebook – gửi trả lời từ CRM, tiếp nhận và phân loại
# ---------------------------------------------------------------------------
def reply_window(psid):
    """Trả (được_phép, messaging_tag, hạn_cuối, tin_đến_gần_nhất) theo chính sách cửa sổ phản hồi của Meta."""
    from . import facebook_api as fb
    last_in = FacebookInboundMessage.objects.filter(sender_id=psid, is_demo=False).order_by("-received_at", "-pk").first()
    if last_in is None:
        return False, None, None, None
    now = timezone.now()
    if now - last_in.received_at <= fb.STANDARD_WINDOW:
        return True, None, last_in.received_at + fb.STANDARD_WINDOW, last_in
    if settings.FACEBOOK_ALLOW_HUMAN_AGENT_TAG and now - last_in.received_at <= fb.HUMAN_AGENT_WINDOW:
        return True, "HUMAN_AGENT", last_in.received_at + fb.HUMAN_AGENT_WINDOW, last_in
    return False, None, last_in.received_at + fb.STANDARD_WINDOW, last_in


def send_facebook_reply(*, psid, text, performed_by, reply_to=None):
    """Gửi tin trả lời THỰC SỰ qua Graph API Send API.

    - Chỉ SENT khi Meta trả message_id; lỗi → FAILED kèm mã lỗi để kiểm tra.
    - Ngoài cửa sổ cho phép → BLOCKED, không gọi API (không gửi trái chính sách).
    - Chưa cấu hình token/Page ID → báo lỗi, không tạo bản ghi "đã gửi".
    """
    from . import facebook_api as fb
    from .models import FacebookOutboundMessage, SendStatus

    staff = require_staff(performed_by, RoleCode.CSKH, message="Chỉ CSKH được trả lời tin nhắn Facebook.")
    text = (text or "").strip()
    if not text:
        raise ValidationError("Nội dung trả lời không được để trống.")
    if len(text) > fb.MESSAGE_MAX_LENGTH:
        raise ValidationError(f"Tin nhắn tối đa {fb.MESSAGE_MAX_LENGTH} ký tự.")
    if not FacebookInboundMessage.objects.filter(sender_id=psid).exists():
        raise ValidationError("Không tìm thấy khách hàng Facebook (PSID) này.")
    if FacebookInboundMessage.objects.filter(sender_id=psid, is_demo=False).count() == 0:
        raise ValidationError("Đây là hội thoại DEMO (dữ liệu mô phỏng), không có người nhận thật trên Messenger.")
    if not fb.can_send():
        raise ValidationError("Chưa cấu hình gửi tin Facebook: thiếu " + ", ".join(fb.missing_settings(fb.REQUIRED_SEND))
                              + ". Xem FACEBOOK_META_SETUP_GUIDE.md.")
    allowed, tag, _deadline, last_in = reply_window(psid)
    out = FacebookOutboundMessage(
        recipient_psid=psid, content=text, sent_by=staff, reply_to=reply_to or last_in,
        linked_lead_id=last_in.linked_lead_id if last_in else None,
        linked_student_id=last_in.linked_student_id if last_in else None,
        messaging_type="MESSAGE_TAG" if tag else "RESPONSE", message_tag=tag)
    if not allowed:
        out.send_status = SendStatus.BLOCKED
        out.error_code = "OUTSIDE_WINDOW"
        out.error_message = ("Khách nhắn lần cuối quá 24 giờ trước. Theo chính sách Meta, CRM không gửi tin thường "
                             "ngoài cửa sổ 24 giờ. Hãy liên hệ khách qua kênh khác hoặc chờ khách nhắn lại.")
        out.save()
        return out
    out.save()
    try:
        mid = fb.send_text(psid, text, tag=tag)
    except fb.GraphAPIError as exc:
        FacebookOutboundMessage.objects.filter(pk=out.pk).update(
            send_status=SendStatus.FAILED, error_code=exc.error_key, error_message=exc.user_message[:2000])
    else:
        FacebookOutboundMessage.objects.filter(pk=out.pk).update(
            send_status=SendStatus.SENT, external_message_id=mid, sent_at=timezone.now(), error_code=None,
            error_message=None)
        acknowledge_sender(psid=psid, performed_by=performed_by)
    out.refresh_from_db()
    return out


def acknowledge_sender(*, psid, performed_by):
    """Đánh dấu CSKH đã tiếp nhận toàn bộ tin chưa tiếp nhận của PSID."""
    staff = require_staff(performed_by, RoleCode.CSKH)
    return FacebookInboundMessage.objects.filter(sender_id=psid, acknowledged_at__isnull=True).update(
        acknowledged_at=timezone.now(), acknowledged_by=staff)


def set_inquiry_type(*, message, inquiry_type, performed_by):
    from .models import InquiryType
    require_staff(performed_by, RoleCode.CSKH)
    if inquiry_type and inquiry_type not in InquiryType.values:
        raise ValidationError("Nhóm nội dung không hợp lệ.")
    message.inquiry_type = inquiry_type or None
    message.save(update_fields=["inquiry_type"])
    return message


def facebook_thread(psid):
    """Dòng thời gian hợp nhất tin đến + tin gửi đi của một PSID (sắp xếp theo thời gian)."""
    from .models import FacebookOutboundMessage
    items = [{"direction": "in", "at": m.received_at, "obj": m}
             for m in FacebookInboundMessage.objects.filter(sender_id=psid)]
    items += [{"direction": "out", "at": o.sent_at or o.created_at, "obj": o}
              for o in FacebookOutboundMessage.objects.filter(recipient_psid=psid).select_related("sent_by")]
    items.sort(key=lambda x: (x["at"], 0 if x["direction"] == "in" else 1))
    return items


# ---------------------------------------------------------------------------
# Nhật ký tư vấn – chỉnh sửa có lưu lịch sử
# ---------------------------------------------------------------------------
EDITABLE_LOG_TYPES = (InteractionType.CONSULTATION, InteractionType.FOLLOW_UP, InteractionType.OTHER)


@transaction.atomic
def edit_consultation_log(*, log, performed_by, content, result=None, next_follow_up_at=None, edit_reason=None):
    """CSKH sửa nội dung/kết quả tư vấn; bản trước và sau được lưu ở CONSULTATION_LOG_REVISION."""
    from .models import ConsultationLogRevision
    staff = require_staff(performed_by, RoleCode.CSKH, message="Chỉ CSKH được chỉnh sửa nhật ký tư vấn.")
    log = ConsultationLog.objects.select_for_update().get(pk=log.pk)
    if log.interaction_type not in EDITABLE_LOG_TYPES:
        raise ValidationError("Nhật ký xác nhận thanh toán và kết quả đánh giá đầu vào là chứng từ, không được sửa.")
    if not (content or "").strip():
        raise ValidationError({"content": "Nội dung trao đổi không được để trống."})
    content = content.strip()
    result = (result or "").strip() or None
    if (content, result, next_follow_up_at) == (log.content, log.result, log.next_follow_up_at):
        raise ValidationError("Nội dung không thay đổi.")
    ConsultationLogRevision.objects.create(
        consultation_log=log, edited_by=staff, old_content=log.content, old_result=log.result,
        old_next_follow_up_at=log.next_follow_up_at, new_content=content, new_result=result,
        new_next_follow_up_at=next_follow_up_at, edit_reason=(edit_reason or "").strip() or None)
    log.content, log.result, log.next_follow_up_at = content, result, next_follow_up_at
    log.updated_at, log.updated_by = timezone.now(), staff
    log.full_clean()
    log.save(update_fields=["content", "result", "next_follow_up_at", "updated_at", "updated_by"])
    return log


# ---------------------------------------------------------------------------
# Đánh giá đầu vào: CSKH tạo yêu cầu → Giáo viên tiếp nhận, đánh giá → trả kết quả CSKH
# ---------------------------------------------------------------------------
AUDIO_EXTENSIONS = (".mp3", ".m4a", ".wav", ".ogg", ".oga", ".webm", ".aac", ".amr", ".3gp")
ATTACHMENT_EXTENSIONS = (".pdf", ".doc", ".docx", ".txt", ".jpg", ".jpeg", ".png", ".webp", ".mp3", ".m4a", ".wav")


def validate_upload(f, *, allowed, max_mb, label):
    import os
    if not f:
        return
    ext = os.path.splitext(f.name or "")[1].lower()
    if ext not in allowed:
        raise ValidationError(f"{label}: chỉ chấp nhận {', '.join(allowed)}.")
    if f.size > max_mb * 1024 * 1024:
        raise ValidationError(f"{label}: dung lượng tối đa {max_mb} MB.")


def teacher_candidates():
    from apps.accounts.models import Staff
    return Staff.objects.filter(staff_status="ACTIVE", user__is_active=True, user__groups__name=RoleCode.TEACHER,
                                staff_type="TEACHER").distinct().order_by("staff_name")


def assessments_for_user(user):
    from apps.core.rbac import get_staff
    from .models import PlacementAssessment
    qs = PlacementAssessment.objects.select_related("lead", "requested_by", "assigned_teacher", "evaluated_by",
                                                    "recommended_course")
    if has_role(user, RoleCode.CSKH, RoleCode.ADMIN):
        return qs
    if has_role(user, RoleCode.TEACHER):
        return qs.filter(assigned_teacher=get_staff(user)).exclude(assessment_status="WAITING_WORK")
    return qs.none()


def can_view_assessment(user, assessment):
    return assessments_for_user(user).filter(pk=assessment.pk).exists()


def _assessment_snapshot(a):
    return {
        "pronunciation_score": str(a.pronunciation_score) if a.pronunciation_score is not None else None,
        "english_score": str(a.english_score) if a.english_score is not None else None,
        "pronunciation_result": a.pronunciation_result, "english_result": a.english_result,
        "recommended_level": a.recommended_level,
        "recommended_course": str(a.recommended_course) if a.recommended_course_id else None,
        "teacher_comment": a.teacher_comment,
        "evaluated_at": a.evaluated_at.isoformat() if a.evaluated_at else None,
    }


def _history(a, action, staff, old_status, note=None, snapshot=None):
    from .models import PlacementAssessmentHistory
    PlacementAssessmentHistory.objects.create(assessment=a, action=action, old_status=old_status,
                                              new_status=a.assessment_status, performed_by=staff,
                                              note=note, snapshot=snapshot)


def _require_assigned_teacher(user, a):
    from apps.core.rbac import get_staff
    staff = require_staff(user, RoleCode.TEACHER, message="Chỉ Giáo viên được xử lý yêu cầu đánh giá.")
    if a.assigned_teacher_id != staff.pk:
        raise PermissionDenied("Yêu cầu này không được phân công cho bạn.")
    return staff


@transaction.atomic
def create_assessment(*, lead, performed_by, assigned_teacher, request_note, candidate_work=None,
                      audio_file=None, audio_url=None, attachment_file=None, attachment_url=None, wait_for_work=False):
    from .models import AssessmentStatus, PlacementAssessment
    staff = require_staff(performed_by, RoleCode.CSKH, message="Chỉ CSKH được tạo yêu cầu đánh giá đầu vào.")
    lead = Lead.objects.select_for_update().get(pk=lead.pk)
    if lead.lead_status not in (LeadStatus.NEW, LeadStatus.CONSULTING):
        raise ValidationError("Chỉ gửi đánh giá đầu vào cho Lead đang ở giai đoạn Mới/Đang tư vấn.")
    if (assigned_teacher is None and not wait_for_work) or (assigned_teacher is not None and not teacher_candidates().filter(pk=assigned_teacher.pk).exists()):
        raise ValidationError({"assigned_teacher": "Phải chọn Giáo viên đang hoạt động trước khi gửi."})
    if not (request_note or "").strip():
        raise ValidationError({"request_note": "Vui lòng nhập nội dung cần đánh giá."})
    validate_upload(audio_file, allowed=AUDIO_EXTENSIONS, max_mb=settings.ASSESSMENT_MAX_AUDIO_MB, label="File ghi âm")
    validate_upload(attachment_file, allowed=ATTACHMENT_EXTENSIONS, max_mb=settings.ASSESSMENT_MAX_ATTACHMENT_MB,
                    label="Tài liệu đính kèm")
    if not wait_for_work and not (audio_file or (audio_url or "").strip()):
        raise ValidationError("Cần tải lên file ghi âm hoặc nhập link bài ghi âm/video của khách hàng trước khi gửi Giáo viên.")
    if PlacementAssessment.objects.filter(lead=lead, assessment_status=AssessmentStatus.WAITING_WORK).exists():
        raise ValidationError("Lead đã có yêu cầu chờ bài test. Hãy bổ sung và gửi từ yêu cầu hiện có.")
    if assigned_teacher and PlacementAssessment.objects.filter(lead=lead, assigned_teacher=assigned_teacher,
                                          assessment_status__in=PlacementAssessment.OPEN_STATUSES).exists():
        raise ValidationError("Lead đã có yêu cầu đang mở với Giáo viên này.")
    a = PlacementAssessment(lead=lead, requested_by=staff, assigned_teacher=assigned_teacher,
                            request_note=request_note.strip(), candidate_work=(candidate_work or "").strip() or None,
                            audio_file=audio_file or None, audio_url=audio_url or None,
                            attachment_file=attachment_file or None, attachment_url=attachment_url or None,
                            assessment_status=AssessmentStatus.WAITING_WORK if wait_for_work else AssessmentStatus.PENDING)
    a.full_clean()
    a.save()
    _history(a, "CREATED", staff, None, note="Lưu chờ bài test, chưa gửi Giáo viên." if wait_for_work else f"Phân công {assigned_teacher.staff_name}")
    if lead.lead_status == LeadStatus.NEW:
        lead.lead_status = LeadStatus.CONSULTING
        lead.save(update_fields=["lead_status", "updated_at"])
    return a


@transaction.atomic
def send_waiting_assessment(*, assessment, performed_by, teacher):
    from .models import AssessmentStatus, PlacementAssessment
    staff = require_staff(performed_by, RoleCode.CSKH)
    a = PlacementAssessment.objects.select_for_update().get(pk=assessment.pk)
    if a.assessment_status != AssessmentStatus.WAITING_WORK:
        raise ValidationError("Chỉ gửi yêu cầu đang chờ bài test.")
    if a.lead.lead_status not in (LeadStatus.NEW, LeadStatus.CONSULTING):
        raise ValidationError("Lead không còn ở giai đoạn tư vấn.")
    _require_assessment_audio(a)
    if not teacher or not teacher_candidates().filter(pk=teacher.pk).exists():
        raise ValidationError("Vui lòng chọn Giáo viên đang hoạt động.")
    if PlacementAssessment.objects.filter(lead=a.lead, assigned_teacher=teacher,
            assessment_status__in=PlacementAssessment.OPEN_STATUSES).exclude(pk=a.pk).exists():
        raise ValidationError("Lead đã có yêu cầu đang mở với Giáo viên này.")
    old = a.assessment_status
    a.assigned_teacher = teacher
    a.assessment_status, a.requested_at = AssessmentStatus.PENDING, timezone.now()
    a.full_clean()
    a.save(update_fields=["assigned_teacher", "assessment_status", "requested_at", "updated_at"])
    _history(a, "WORK_SENT", staff, old, note=f"Phân công {teacher.staff_name}")
    return a


@transaction.atomic
def update_assessment_audio(*, assessment, performed_by, audio_file=None, audio_url=None):
    """CSKH bổ sung hoặc thay bài ghi âm trước khi chấm; không ghi đè kết quả đã công bố."""
    from .models import AssessmentStatus, PlacementAssessment
    staff = require_staff(performed_by, RoleCode.CSKH)
    a = PlacementAssessment.objects.select_for_update().get(pk=assessment.pk)
    if not a.is_open or (a.has_audio and (a.assessment_status == AssessmentStatus.IN_PROGRESS or a.evaluated_at)):
        raise ValidationError("Không thể thay bài ghi âm khi đang chấm hoặc đã hoàn tất.")
    if not (audio_file or (audio_url or "").strip()):
        raise ValidationError("Vui lòng cung cấp file hoặc link ghi âm/video.")
    validate_upload(audio_file, allowed=AUDIO_EXTENSIONS, max_mb=settings.ASSESSMENT_MAX_AUDIO_MB, label="File ghi âm")
    a.audio_file, a.audio_url = audio_file or None, (audio_url or "").strip() or None
    a.full_clean()
    a.save(update_fields=["audio_file", "audio_url", "updated_at"])
    _history(a, "WORK_UPDATED", staff, a.assessment_status, note="CSKH bổ sung/thay bài ghi âm của khách hàng.")
    return a


def _require_assessment_audio(a):
    if not a.has_audio:
        raise ValidationError("Chưa có bài ghi âm/video của khách hàng. Yêu cầu CSKH bổ sung trước khi đánh giá.")


@transaction.atomic
def accept_assessment(*, assessment, performed_by):
    from .models import AssessmentStatus, PlacementAssessment
    a = PlacementAssessment.objects.select_for_update().get(pk=assessment.pk)
    staff = _require_assigned_teacher(performed_by, a)
    _require_assessment_audio(a)
    if a.assessment_status != AssessmentStatus.PENDING:
        raise ValidationError("Chỉ tiếp nhận yêu cầu đang chờ đánh giá.")
    old = a.assessment_status
    a.assessment_status, a.accepted_at = AssessmentStatus.ACCEPTED, timezone.now()
    a.save(update_fields=["assessment_status", "accepted_at", "updated_at"])
    _history(a, "ACCEPTED", staff, old)
    return a


@transaction.atomic
def start_assessment(*, assessment, performed_by):
    from .models import AssessmentStatus, PlacementAssessment
    a = PlacementAssessment.objects.select_for_update().get(pk=assessment.pk)
    staff = _require_assigned_teacher(performed_by, a)
    _require_assessment_audio(a)
    if a.assessment_status not in (AssessmentStatus.PENDING, AssessmentStatus.ACCEPTED):
        raise ValidationError("Yêu cầu không ở trạng thái có thể bắt đầu đánh giá.")
    old = a.assessment_status
    now = timezone.now()
    a.accepted_at = a.accepted_at or now
    a.assessment_status, a.started_at = AssessmentStatus.IN_PROGRESS, now
    a.save(update_fields=["assessment_status", "accepted_at", "started_at", "updated_at"])
    _history(a, "STARTED", staff, old)
    return a


RESULT_FIELDS = ("pronunciation_score", "english_score", "pronunciation_result", "english_result",
                 "recommended_level", "recommended_course", "teacher_comment")


@transaction.atomic
def save_assessment_result(*, assessment, performed_by, send=False, **data):
    """Giáo viên lưu nháp hoặc gửi kết quả. Đã gửi (COMPLETED) thì khóa – chỉ Quản lý được mở lại."""
    from .models import AssessmentStatus, PlacementAssessment
    a = PlacementAssessment.objects.select_for_update().get(pk=assessment.pk)
    staff = _require_assigned_teacher(performed_by, a)
    _require_assessment_audio(a)
    if a.assessment_status not in (AssessmentStatus.PENDING, AssessmentStatus.ACCEPTED, AssessmentStatus.IN_PROGRESS):
        raise ValidationError("Yêu cầu chưa gửi, đã hoàn tất hoặc đã hủy – không thể sửa kết quả.")
    old = a.assessment_status
    now = timezone.now()
    for field in RESULT_FIELDS:
        if field in data:
            value = data[field]
            setattr(a, field, value.strip() if isinstance(value, str) else value)
    if a.assessment_status in (AssessmentStatus.PENDING, AssessmentStatus.ACCEPTED):
        a.accepted_at = a.accepted_at or now
        a.started_at = a.started_at or now
        a.assessment_status = AssessmentStatus.IN_PROGRESS
    a.evaluated_by, a.evaluated_at = staff, now
    if send:
        missing = [label for field, label in (("pronunciation_score", "Điểm phát âm"),
                                              ("english_score", "Điểm năng lực tiếng Anh"),
                                              ("recommended_level", "Trình độ đề xuất"),
                                              ("teacher_comment", "Nhận xét chung"))
                   if getattr(a, field) in (None, "")]
        if missing:
            raise ValidationError("Cần nhập đủ trước khi gửi kết quả: " + ", ".join(missing) + ".")
        a.assessment_status, a.result_sent_at = AssessmentStatus.COMPLETED, now
    a.full_clean()
    a.save()
    _history(a, "RESULT_SENT" if send else "DRAFT_SAVED", staff, old)
    if send:
        summary = (f"Phát âm {a.pronunciation_score}/10 · Tiếng Anh {a.english_score}/10 · "
                   f"Đề xuất: {a.recommended_level}"
                   + (f" · Khóa: {a.recommended_course}" if a.recommended_course_id else "")
                   + f"\n{a.teacher_comment}")
        lead = a.lead
        lead.initial_assessment = summary
        lead.save(update_fields=["initial_assessment", "updated_at"])
        ConsultationLog.objects.create(lead=lead, performed_by=staff, interaction_type=InteractionType.PLACEMENT_TEST,
                                       channel="OTHER", content=f"Kết quả đánh giá đầu vào {a.code}", result=summary)
    return a


@transaction.atomic
def reopen_assessment(*, assessment, performed_by, reason):
    """Quản lý mở lại kết quả đã gửi để Giáo viên chỉnh sửa; kết quả cũ lưu trong lịch sử."""
    from .models import AssessmentStatus, PlacementAssessment
    staff = require_staff(performed_by, RoleCode.ADMIN, message="Chỉ Quản lý được mở lại kết quả đã gửi.")
    a = PlacementAssessment.objects.select_for_update().get(pk=assessment.pk)
    if a.assessment_status != AssessmentStatus.COMPLETED:
        raise ValidationError("Chỉ mở lại yêu cầu đã có kết quả.")
    if not (reason or "").strip():
        raise ValidationError("Vui lòng nhập lý do mở lại.")
    snapshot = _assessment_snapshot(a)
    old = a.assessment_status
    a.assessment_status, a.result_sent_at = AssessmentStatus.IN_PROGRESS, None
    a.save(update_fields=["assessment_status", "result_sent_at", "updated_at"])
    _history(a, "REOPENED", staff, old, note=reason.strip(), snapshot=snapshot)
    return a


@transaction.atomic
def cancel_assessment(*, assessment, performed_by, reason):
    from .models import AssessmentStatus, PlacementAssessment
    staff = require_staff(performed_by, RoleCode.CSKH, message="Chỉ CSKH được hủy yêu cầu đánh giá.")
    a = PlacementAssessment.objects.select_for_update().get(pk=assessment.pk)
    if a.assessment_status not in PlacementAssessment.OPEN_STATUSES:
        raise ValidationError("Chỉ hủy yêu cầu chưa có kết quả.")
    if not (reason or "").strip():
        raise ValidationError("Vui lòng nhập lý do hủy.")
    old = a.assessment_status
    a.assessment_status, a.cancelled_at, a.cancel_reason = AssessmentStatus.CANCELLED, timezone.now(), reason.strip()[:255]
    a.save(update_fields=["assessment_status", "cancelled_at", "cancel_reason", "updated_at"])
    _history(a, "CANCELLED", staff, old, note=reason.strip())
    return a


@transaction.atomic
def reassign_assessment(*, assessment, performed_by, teacher):
    from .models import PlacementAssessment
    staff = require_staff(performed_by, RoleCode.CSKH, message="Chỉ CSKH được đổi Giáo viên phụ trách.")
    a = PlacementAssessment.objects.select_for_update().get(pk=assessment.pk)
    if a.assessment_status not in PlacementAssessment.OPEN_STATUSES or a.assessment_status == "WAITING_WORK":
        raise ValidationError("Chỉ đổi Giáo viên cho yêu cầu đã gửi và chưa có kết quả.")
    if not teacher_candidates().filter(pk=teacher.pk).exists():
        raise ValidationError("Giáo viên không hợp lệ hoặc không còn hoạt động.")
    if teacher.pk == a.assigned_teacher_id:
        raise ValidationError("Giáo viên được chọn đang phụ trách yêu cầu này.")
    old_name = a.assigned_teacher.staff_name
    old = a.assessment_status
    a.assigned_teacher = teacher
    a.assessment_status, a.accepted_at, a.started_at = "PENDING", None, None
    a.save(update_fields=["assigned_teacher", "assessment_status", "accepted_at", "started_at", "updated_at"])
    _history(a, "REASSIGNED", staff, old, note=f"{old_name} → {teacher.staff_name}")
    return a
