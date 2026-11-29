"""D7 – Yêu cầu hỗ trợ và hội thoại nội bộ (giao diện nhân sự)."""
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.models import Staff
from apps.core.crud import BootstrapForm, apply_errors, run_action
from apps.core.rbac import RoleCode, get_staff, has_role, role_required
from apps.core.services import staff_teaches_student
from apps.core.views import SkeletonListView
from apps.students.models import Student

from . import services
from .models import (CareTicket, Conversation, ConversationType,
                     Message, Priority, TicketCategory, TicketStatus)

CARE_ROLES = (RoleCode.CSKH, RoleCode.TA, RoleCode.ADMIN)  # [UI-REDESIGN] D7 do CSKH/TA tác nghiệp; Quản lý chỉ theo dõi tổng hợp.


def _students_for(user):
    qs = Student.objects.filter(student_status="ACTIVE")
    if has_role(user, RoleCode.CSKH):
        return qs
    staff = get_staff(user)
    return qs.filter(enrollments__class_obj__staff_assignments__staff=staff,
                     enrollments__class_obj__staff_assignments__assignment_status="ACTIVE").distinct()



# ---------------------------------------------------------------------------
# Care Ticket
# ---------------------------------------------------------------------------
class TicketListView(SkeletonListView):
    allowed_roles = CARE_ROLES
    page_title = "Yêu cầu hỗ trợ"
    page_eyebrow = "Chăm sóc học viên"
    page_description = "Theo dõi các yêu cầu cần xử lý có trách nhiệm: phân công, cập nhật tiến độ và ghi nhận kết quả."
    default_sort = "care_ticket_id"
    create_url_name = "care:ticket_create"
    create_allowed_roles = (RoleCode.CSKH,)
    detail_url_name = "care:ticket_detail"
    columns = [("Mã", "care_ticket_id"), ("Học viên", "student.full_name"), ("Tiêu đề", "title"),
               ("Nhóm yêu cầu", "get_ticket_category_display"), ("Phụ trách", "assigned_to.staff_name"),
               ("Ưu tiên", "get_priority_display"), ("Trạng thái", "get_ticket_status_display"),
               ("Tạo lúc", "created_at"), ("Hạn xử lý", "due_at")]
    filters = [("ticket_status", "Trạng thái", TicketStatus.choices), ("ticket_category", "Nhóm", TicketCategory.choices),
               ("priority", "Ưu tiên", Priority.choices)]

    def get_queryset(self):
        qs = services.tickets_for_user(self.request.user)
        if self.request.GET.get("mine"):
            qs = qs.filter(assigned_to=get_staff(self.request.user))
        q = (self.request.GET.get("q") or "").strip()
        if q:
            cond = Q(title__icontains=q) | Q(student__full_name__icontains=q)
            digits = q.upper().removeprefix("CT")
            if digits.isdigit():
                cond |= Q(care_ticket_id=int(digits))
            qs = qs.filter(cond)
        return self.apply_filters(qs)


class TicketForm(BootstrapForm):
    student = forms.ModelChoiceField(label="Học viên", queryset=Student.objects.none())
    conversation_id = forms.IntegerField(required=False, widget=forms.HiddenInput())
    ticket_category = forms.ChoiceField(label="Nhóm yêu cầu", choices=TicketCategory.choices)
    title = forms.CharField(label="Tiêu đề", max_length=200)
    description = forms.CharField(label="Nội dung yêu cầu", widget=forms.Textarea(attrs={"rows": 4}))
    priority = forms.ChoiceField(label="Mức ưu tiên", choices=Priority.choices, initial="MEDIUM")
    due_at = forms.DateTimeField(label="Hạn xử lý (nếu có)", required=False, widget=forms.DateTimeInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.core.crud import style_form
        style_form(self)
        order = ["student", "ticket_category", "title", "priority", "due_at", "description", "conversation_id"]
        self.order_fields(order)


@login_required
@role_required(RoleCode.CSKH)
def ticket_create(request):
    form = TicketForm(request.POST or None, initial={"student": request.GET.get("student"), "conversation_id": request.GET.get("conversation")})
    form.fields["student"].queryset = _students_for(request.user)
    if request.method == "POST" and form.is_valid():
        try:
            data = form.cleaned_data
            conversation_id = data.pop("conversation_id", None)
            conversation = get_object_or_404(Conversation, pk=conversation_id) if conversation_id else None
            if conversation and not services.can_view_conversation(request.user, conversation):
                raise PermissionDenied("Bạn không có quyền liên kết hội thoại này.")
            t = services.create_ticket(performed_by=request.user, conversation=conversation, **data)
        except (ValidationError, PermissionDenied) as exc:
            apply_errors(form, exc)
        else:
            messages.success(request, f"Đã tạo yêu cầu CT{t.pk}.")
            return redirect("care:ticket_detail", pk=t.pk)
    return render(request, "core/model_form.html", {"form": form, "page_title": "Tạo yêu cầu hỗ trợ",
                  "subtitle": "Nhân sự tạo thay học viên khi tiếp nhận qua điện thoại, Zalo, Facebook hoặc trực tiếp."})


class AssignForm(BootstrapForm):
    assignee = forms.ModelChoiceField(label="Người phụ trách (CSKH chọn thủ công)", queryset=Staff.objects.filter(
        staff_status="ACTIVE", user__is_active=True, staff_type__in=["CSKH", "TEACHING_ASSISTANT", "MANAGER"]))
    new_category = forms.ChoiceField(label="Phân loại lại (tùy chọn)", required=False, choices=[("", "Giữ nguyên")] + TicketCategory.choices)
    note = forms.CharField(label="Ghi chú bàn giao", required=False)


@login_required
@role_required(*CARE_ROLES)
def ticket_detail(request, pk):
    t = get_object_or_404(CareTicket.objects.select_related("student", "assigned_to", "conversation"), pk=pk)
    if not services.can_view_ticket(request.user, t):
        raise PermissionDenied("Bạn không phụ trách yêu cầu này.")
    is_cskh = has_role(request.user, RoleCode.CSKH, RoleCode.ADMIN)
    assign_form = AssignForm(request.POST if "assign" in request.POST else None, prefix="as")
    # Không tự động gán người xử lý. CSKH chủ động chọn người phù hợp;
    # với Ticket học tập chỉ hiển thị Trợ giảng đang được phân công vào lớp của học viên.
    active_staff = Staff.objects.filter(staff_status="ACTIVE", user__is_active=True)
    if t.ticket_category in services.LEARNING_CATEGORIES:
        eligible_ids = [
            staff.pk for staff in active_staff.filter(staff_type="TEACHING_ASSISTANT").select_related("user")
            if has_role(staff.user, RoleCode.TA)
            and staff_teaches_student(staff, t.student, "TEACHING_ASSISTANT")
        ]
        assign_form.fields["assignee"].queryset = Staff.objects.filter(pk__in=eligible_ids).order_by("staff_name")
        assign_form.fields["assignee"].label = "Chọn Trợ giảng phụ trách lớp học viên"
    else:
        eligible_ids = [
            staff.pk for staff in active_staff.filter(staff_type="CSKH").select_related("user")
            if has_role(staff.user, RoleCode.CSKH)
        ]
        assign_form.fields["assignee"].queryset = Staff.objects.filter(pk__in=eligible_ids).order_by("staff_name")
        assign_form.fields["assignee"].label = "Chọn nhân viên CSKH phụ trách"
    if request.method == "POST":
        try:
            if "assign" in request.POST and is_cskh and assign_form.is_valid():
                d = assign_form.cleaned_data
                services.assign_ticket(ticket=t, assignee=d["assignee"], new_category=d["new_category"] or None,
                                       note=d["note"] or None, performed_by=request.user)
                messages.success(request, "Đã phân công/chuyển yêu cầu.")
                return redirect("care:ticket_detail", pk=pk)
        except (ValidationError, PermissionDenied) as exc:
            apply_errors(assign_form, exc)
        if "set_due" in request.POST and is_cskh:
            from django.utils.dateparse import parse_datetime
            raw = (request.POST.get("due_at") or "").strip()
            due = parse_datetime(raw) if raw else None
            if raw and due is None:
                messages.error(request, "Hạn xử lý không hợp lệ.")
            else:
                if due is not None and timezone.is_naive(due):
                    due = timezone.make_aware(due)
                run_action(request, services.set_ticket_due, "Đã cập nhật hạn xử lý.", ticket=t, due_at=due,
                           performed_by=request.user)
            return redirect("care:ticket_detail", pk=pk)
        if request.POST.get("new_status"):
            run_action(request, services.change_ticket_status, "Đã cập nhật trạng thái.", ticket=t,
                       new_status=request.POST["new_status"], note=(request.POST.get("note") or "").strip() or None,
                       performed_by=request.user)
            return redirect("care:ticket_detail", pk=pk)
    next_statuses = [(s, TicketStatus(s).label) for s in services.ALLOWED_TICKET_TRANSITIONS[TicketStatus(t.ticket_status)]]
    return render(request, "care/ticket_detail.html", {
        "t": t, "history": t.history.select_related("changed_by", "old_assigned_to", "new_assigned_to"),
        "assign_form": assign_form,
        "is_cskh": is_cskh,
        "next_statuses": next_statuses,
        "can_update": is_cskh or (t.assigned_to_id and get_staff(request.user) and t.assigned_to_id == get_staff(request.user).pk)})


# ---------------------------------------------------------------------------
# Hội thoại nội bộ
# ---------------------------------------------------------------------------
class ConversationListView(SkeletonListView):
    allowed_roles = CARE_ROLES
    page_title = "Hội thoại nội bộ"
    page_eyebrow = "Chăm sóc học viên"
    page_description = "Trao đổi trực tiếp giữa học viên và trung tâm. Việc cần theo dõi lâu dài được chuyển thành Yêu cầu hỗ trợ."
    detail_url_name = "care:conversation_detail"
    detail_label = "Mở hội thoại"
    columns = [("Mã", "conversation_id"), ("Học viên", "student.full_name"), ("Loại hội thoại", "get_conversation_type_display"),
               ("Nhân viên tham gia", "participants_label"), ("Tin nhắn gần nhất", "last_message_preview"),
               ("Cập nhật lúc", "last_message_at"), ("Trạng thái đọc", "unread_label")]
    sortable = {"last_message_at": "last_message_at"}
    filters = []

    def decorate_objects(self, objects):
        user = self.request.user
        for c in objects:
            n = services.conversation_unread_count(user, c)
            c.unread_label = f"{n} tin mới" if n else "Đã đọc"
            names = list(Message.objects.filter(conversation=c, sender__staff_profile__isnull=False)
                         .values_list("sender__staff_profile__staff_name", flat=True).distinct()[:4])
            c.participants_label = ", ".join(names) or "Chưa có nhân viên trả lời"

    def get_queryset(self):
        latest = Message.objects.filter(conversation_id=OuterRef("pk")).order_by("-sent_at", "-pk")
        qs = Conversation.objects.select_related("student").annotate(
            last_message_preview=Subquery(latest.values("content")[:1]),
            last_message_at=Subquery(latest.values("sent_at")[:1]))
        qs = qs.filter(channel="CRM_CHAT")
        if has_role(self.request.user, RoleCode.ADMIN, RoleCode.CSKH):
            pass
        elif has_role(self.request.user, RoleCode.TA):
            staff = get_staff(self.request.user)
            qs = qs.filter(tickets__ticket_category__in=services.LEARNING_CATEGORIES,
                           tickets__assigned_to=staff).distinct()
        else:
            qs = qs.none()
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(student__full_name__icontains=q))
        return qs.order_by("-last_message_at", "-conversation_id")


@login_required
@role_required(RoleCode.CSKH)
def conversation_create(request):
    # Conversation là kênh trao đổi lâu dài do học viên khởi tạo một lần.
    # Nhân viên không tạo thêm Conversation; công việc phát sinh được quản lý bằng Ticket.
    return redirect("care:conversation_list")


@login_required
def conversation_detail(request, pk):
    """Mọi trao đổi tiếp tục trong cùng Conversation; không tiếp nhận/đóng/phân công chat."""
    if not has_role(request.user, *CARE_ROLES):
        raise PermissionDenied
    c = get_object_or_404(Conversation.objects.select_related("student"), pk=pk)
    if not services.can_view_conversation(request.user, c):
        raise PermissionDenied("Bạn chưa được cấp quyền xem hội thoại này. Trợ giảng chỉ xem hội thoại có Ticket học tập được giao.")
    if request.method == "POST":
        try:
            services.send_message(conversation=c, performed_by=request.user,
                                  content=request.POST.get("content"),
                                  attachment_url=request.POST.get("attachment_url"))
            messages.success(request, "Đã gửi tin nhắn.")
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
        return redirect("care:conversation_detail", pk=pk)
    first_unread_id = (c.read_cursors or {}).get(str(request.user.pk), 0)
    services.mark_conversation_read(conversation=c, user=request.user)
    return render(request, "care/conversation_detail.html", {
        "c": c, "first_unread_after": int(first_unread_id or 0),
        "can_see_contact": has_role(request.user, RoleCode.CSKH, RoleCode.ADMIN),
        "msgs": c.messages.select_related("sender", "sender__staff_profile"),
        "tickets": c.tickets.select_related("assigned_to"),
        "fb_messages": c.facebook_messages.all(),
        "can_create_ticket": has_role(request.user, RoleCode.CSKH),
        "unread_count": services.conversation_unread_count(request.user, c),
    })
