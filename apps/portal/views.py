
"""
Cổng Học viên (EE-01)
Chỉ hiển thị và xử lý dữ liệu của học viên đang đăng nhập.

Chức năng:
- Trang chủ học viên.
- Xem lớp, lịch học, điểm danh.
- Nhận và nộp bài tập.
- Xem Feedback đã duyệt.
- Theo dõi tiến độ phát âm.
- Nhắn tin và gửi yêu cầu hỗ trợ.
- Xem hồ sơ học tập 360°.
- Tự cập nhật thông tin cá nhân bằng popup.
- Xem danh mục và đăng ký khóa học.
"""

from functools import wraps

from django import forms
from django.db.models import Q
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from apps.care import services as care_services
from apps.care.models import CareTicket, Conversation, ConversationType
from apps.core.crud import BootstrapForm, apply_errors
from apps.core.rbac import RoleCode, get_student, has_role
from apps.feedback.models import Feedback, FeedbackStatus
from apps.learning import services as learning_services
from apps.learning.models import AssignmentRecipient
from apps.training.models import Attendance, Enrollment, Session, Course, Class, Lesson
from apps.students.models import Student


# ======================================================
# 1. FORM HỌC VIÊN TỰ CẬP NHẬT THÔNG TIN
# ======================================================

_STUDENT_PROFILE_EDITABLE_CANDIDATES = (
    "full_name",
    "phone",
    "email",
    "date_of_birth",
    "contact_preference",
)

_STUDENT_MODEL_FIELD_NAMES = {
    field.name for field in Student._meta.concrete_fields
}

STUDENT_PROFILE_EDITABLE_FIELDS = tuple(
    field_name
    for field_name in _STUDENT_PROFILE_EDITABLE_CANDIDATES
    if field_name in _STUDENT_MODEL_FIELD_NAMES
)

_STUDENT_PROFILE_LABELS = {
    "full_name": "Họ và tên",
    "phone": "Số điện thoại",
    "email": "Email",
    "date_of_birth": "Ngày sinh",
    "contact_preference": "Kênh liên hệ ưu tiên",
}

_STUDENT_PROFILE_WIDGETS = {
    "full_name": forms.TextInput(attrs={
        "class": "pe-input",
        "placeholder": "Nhập họ và tên",
    }),

    "phone": forms.TextInput(attrs={
        "class": "pe-input",
        "type": "tel",
        "placeholder": "Nhập số điện thoại",
    }),

    "email": forms.EmailInput(attrs={
        "class": "pe-input",
        "placeholder": "Nhập email",
    }),

    "date_of_birth": forms.DateInput(
        format="%Y-%m-%d",
        attrs={
            "class": "pe-input",
            "type": "date",
        },
    ),

    "contact_preference": forms.Select(attrs={
        "class": "pe-input",
    }),
}


class StudentProfileUpdateForm(forms.ModelForm):

    class Meta:
        model = Student
        fields = STUDENT_PROFILE_EDITABLE_FIELDS

        labels = {
            name: label
            for name, label in _STUDENT_PROFILE_LABELS.items()
            if name in STUDENT_PROFILE_EDITABLE_FIELDS
        }

        widgets = {
            name: widget
            for name, widget in _STUDENT_PROFILE_WIDGETS.items()
            if name in STUDENT_PROFILE_EDITABLE_FIELDS
        }

    def clean_full_name(self):
        value = self.cleaned_data.get("full_name", "")
        return value.strip()

    def clean_phone(self):
        value = self.cleaned_data.get("phone")
        return value.strip() if value else value

    def clean_email(self):
        value = self.cleaned_data.get("email")
        return value.strip() if value else value

    def clean_date_of_birth(self):
        value = self.cleaned_data.get("date_of_birth")

        if value and value > timezone.localdate():
            raise forms.ValidationError(
                "Ngày sinh không thể lớn hơn ngày hiện tại."
            )

        return value


# ======================================================
# 2. PHÂN QUYỀN CỔNG HỌC VIÊN
# ======================================================

def student_required(view):

    @wraps(view)
    @login_required
    def wrapped(request, *args, **kwargs):

        student = get_student(request.user)

        if student is None or not has_role(
            request.user,
            RoleCode.STUDENT
        ):
            raise PermissionDenied(
                "Cổng học viên chỉ dành cho tài khoản học viên."
            )

        request.student = student

        return view(request, *args, **kwargs)

    return wrapped


# ======================================================
# 3. HÀM DÙNG CHUNG
# ======================================================

def _my_recipients(student):

    return (
        AssignmentRecipient.objects
        .filter(
            enrollment__student=student,
            recipient_status="ASSIGNED"
        )
        .exclude(
            assignment__assignment_status__in=[
                "DRAFT",
                "CANCELLED"
            ]
        )
        .filter(Q(assignment__lesson__isnull=False) | Q(assignment__assignment_type__in=["MIDTERM", "FINAL"]))
        .select_related("assignment__class_obj", "assignment__lesson", "assignment__lesson__course", "assignment__session")
        .prefetch_related("submissions")
    )


def _approved_feedback(student):

    return (
        Feedback.objects
        .filter(
            enrollment__student=student,
            feedback_status=FeedbackStatus.APPROVED
        )
        .select_related(
            "submission__recipient__assignment",
            "reviewed_by",
            "enrollment__course"
        )
    )


# ======================================================
# 4. TRANG CHỦ HỌC VIÊN
# ======================================================

@student_required
def home(request):

    s = request.student

    # Bài tập

    recips = list(_my_recipients(s))

    open_recips = [
        r for r in recips
        if r.assignment.assignment_status == "PUBLISHED"
    ]

    todo = [
        r for r in open_recips
        if not any(
            sub.is_final
            for sub in r.submissions.all()
        )
    ]

    done = sum(
        1 for r in recips
        if any(
            sub.is_final
            for sub in r.submissions.all()
        )
    )

    total = len(recips)
    pct = round(done * 100 / total) if total else 0

    # Khóa học đang học

    study_enrollment = (
        s.enrollments
        .filter(enrollment_status="ACTIVE")
        .select_related("course", "class_obj")
        .first()
    )

    active_enrollment = study_enrollment

    if active_enrollment is None:

        active_enrollment = (
            s.enrollments
            .filter(enrollment_status="WAITLISTED")
            .select_related("course", "class_obj")
            .first()
        )

    # Tiến độ khóa học

    course_total = 0
    course_done = 0
    course_pct = 0

    if study_enrollment and study_enrollment.class_obj:

        course_total = study_enrollment.course.duration or 0

        course_done = (
            Session.objects
            .filter(class_obj=study_enrollment.class_obj)
            .exclude(session_status="CANCELLED")
            # Tiến độ khóa học chỉ tính buổi đã diễn ra; điểm danh không làm tăng tiến độ.
            .filter(session_status="COMPLETED")
            .count()
        )

        course_done = min(course_done, course_total)

        if course_total:
            course_pct = round(
                course_done * 100 / course_total
            )

    # Lịch học sắp tới

    today = timezone.localdate()

    sessions = (
        Session.objects
        .filter(
            class_obj__enrollments__student=s,
            class_obj__enrollments__enrollment_status="ACTIVE",
            session_date__gte=today,
            session_status="SCHEDULED",
        )
        .select_related("class_obj")
        .distinct()
        .order_by("session_date", "start_time")[:4]
    )

    # Tiến độ phát âm

    pronunciation_profile = getattr(
        s,
        "pronunciation_profile",
        None
    )

    improving = (
        pronunciation_profile.errors.exclude(
            current_status="IMPROVED"
        ).count()
        if pronunciation_profile else 0
    )

    improved = (
        pronunciation_profile.errors.filter(
            current_status="IMPROVED"
        ).count()
        if pronunciation_profile else 0
    )

    # Feedback

    feedbacks = _approved_feedback(s)

    return render(
        request,
        "portal/home.html",
        {
            "todo": todo[:4],
            "todo_count": len(todo),

            "done": done,
            "total": total,
            "pct": pct,

            "course_total": course_total,
            "course_done": course_done,
            "course_pct": course_pct,

            "active_enrollment": active_enrollment,

            "sessions": sessions,
            "next_session": sessions[0] if sessions else None,

            "feedbacks": feedbacks[:3],
            "feedback_count": feedbacks.count(),

            "improving": improving,
            "improved": improved,

            "open_tickets": CareTicket.objects.filter(
                student=s,
                ticket_status__in=CareTicket.OPEN_STATUSES
            ).count(),
        }
    )


# ======================================================
# 5. LỚP HỌC VÀ LỊCH HỌC
# ======================================================

@student_required
def course_detail(request, pk):
    course = get_object_or_404(Course, pk=pk, course_status="ACTIVE")
    enrollments = (
        request.student.enrollments.filter(course=course)
        .exclude(enrollment_status="CANCELLED")
        .select_related("class_obj")
        .order_by("-registration_date")
    )
    lessons = course.lessons.filter(lesson_status="ACTIVE").order_by("lesson_number")
    return render(request, "portal/course_detail.html", {
        "course": course, "enrollments": enrollments, "lessons": lessons,
    })


# Video mẫu hướng dẫn cách làm bài Shadowing – chỉ hiển thị cho bài tập dạng shadowing.
SHADOWING_VIDEO_URL = "https://www.youtube.com/watch?v=wekz30LAbIU"


def youtube_embed_url(url):
    """Chuyển link YouTube (watch/youtu.be/shorts) sang link nhúng youtube-nocookie; None nếu không phải YouTube."""
    from urllib.parse import parse_qs, urlparse
    if not url:
        return None
    u = urlparse(url)
    host = (u.hostname or "").lower()
    vid = None
    if host.endswith("youtu.be"):
        vid = u.path.strip("/").split("/")[0]
    elif "youtube.com" in host:
        if u.path == "/watch":
            vid = (parse_qs(u.query).get("v") or [None])[0]
        elif u.path.startswith(("/shorts/", "/embed/")):
            vid = u.path.split("/")[2]
    if vid and all(c.isalnum() or c in "-_" for c in vid):
        return f"https://www.youtube-nocookie.com/embed/{vid}"
    return None


@student_required
def class_detail(request, pk):
    enrollment = get_object_or_404(
        Enrollment.objects.select_related("course", "class_obj"),
        student=request.student, class_obj_id=pk,
        enrollment_status__in=["ACTIVE", "COMPLETED", "WAITLISTED"],
    )
    class_obj = enrollment.class_obj
    sessions = list(class_obj.sessions.select_related("lesson", "class_obj").order_by("session_date", "start_time", "session_number"))
    recipients = list(
        _my_recipients(request.student).filter(assignment__class_obj=class_obj)
        .select_related("assignment__lesson", "assignment", "assignment__session")
        .order_by("assignment__due_at", "assignment__assigned_at")
    )
    approved = {f.submission_id: f for f in _approved_feedback(request.student).filter(submission__recipient__in=recipients)}
    by_session, by_lesson = {}, {}
    unplaced_tests = []
    for r in recipients:
        final = next((x for x in r.submissions.all() if x.is_final), None)
        row = {"r": r, "a": r.assignment, "final": final,
               "state": learning_services.submission_state(r.assignment, final, approved.get(final.pk) if final else None)}
        if r.assignment.session_id:
            by_session.setdefault(r.assignment.session_id, []).append(row)
        elif r.assignment.lesson_id:
            by_lesson.setdefault(r.assignment.lesson_id, []).append(row)
        elif r.assignment.is_pronunciation_test:
            unplaced_tests.append(row)
    attendance = {
        item.session_id: item
        for item in Attendance.objects.filter(enrollment=enrollment).select_related("session")
    }
    today = timezone.localdate()
    next_session = next((s for s in sessions if s.session_status == "SCHEDULED" and s.session_date >= today), None)
    used_lessons = set()
    rows = []
    for s in sessions:
        items = list(by_session.get(s.pk, []))
        # Bài tập cũ chưa gắn buổi: hiển thị tại buổi đầu tiên dạy đúng bài học đó (không nhân bản).
        if s.lesson_id and s.lesson_id not in used_lessons and s.lesson_id in by_lesson:
            items += by_lesson[s.lesson_id]
            used_lessons.add(s.lesson_id)
        material = s.lesson.material_url if s.lesson else None
        rows.append({"s": s, "assignments": items, "attendance": attendance.get(s.pk),
                     "material_url": material, "video_embed": youtube_embed_url(material),
                     "is_next": next_session is not None and s.pk == next_session.pk})
    return render(request, "portal/class_detail.html", {
        "enrollment": enrollment, "class_obj": class_obj, "rows": rows, "next_session": next_session,
        "schedule_display": _class_schedule_display(class_obj, sessions), "today": today,
        "unplaced_assignments": unplaced_tests + [row for lid, items in by_lesson.items() if lid not in used_lessons for row in items],
    })


@student_required
def lesson_detail(request, pk):
    accessible_lessons = (
        Lesson.objects.select_related("course")
        .filter(
            lesson_status="ACTIVE",
            course__enrollments__student=request.student,
            course__enrollments__enrollment_status__in=["ACTIVE", "COMPLETED", "WAITLISTED"],
        )
        .distinct()
    )
    lesson = get_object_or_404(accessible_lessons, pk=pk)
    recipients = (
        _my_recipients(request.student).filter(assignment__lesson=lesson)
        .select_related("assignment", "enrollment__class_obj")
        .order_by("-assignment__assigned_at")
    )
    return render(request, "portal/lesson_detail.html", {"lesson": lesson, "recipients": recipients})


def _class_schedule_display(class_obj, sessions):
    if class_obj and class_obj.schedule_label:
        return class_obj.schedule_label
    times = {(s.start_time, s.end_time) for s in sessions if s.session_status != "CANCELLED"}
    if len(times) == 1:
        start, end = times.pop()
        if start and end:
            return f"{start:%H:%M}–{end:%H:%M} · Theo từng buổi"
    return "Theo lịch từng buổi" if sessions else "Chưa xếp lịch"


@student_required
def classes(request):

    s = request.student

    enrollments = (
        s.enrollments
        .exclude(enrollment_status="CANCELLED")
        .select_related("course", "class_obj")
    )

    rows = []
    today = timezone.localdate()

    for e in enrollments:

        sessions = (
            list(e.class_obj.sessions.select_related("lesson", "class_obj").order_by(
                "session_date", "start_time", "session_number"
            ))
            if e.class_obj and e.enrollment_status in (
                "ACTIVE",
                "COMPLETED"
            )
            else []
        )

        att = {
            a.session_id: a
            for a in Attendance.objects.filter(
                enrollment=e
            )
        }

        schedule_display = _class_schedule_display(e.class_obj, sessions)
        first, separator, second = schedule_display.partition(" · ")
        if e.class_obj and e.class_obj.schedule_label:
            schedule_time, schedule_days = second or "Chưa có giờ học", first
        elif separator:
            schedule_time, schedule_days = first, second
        else:
            schedule_time, schedule_days = first, ""

        rows.append({
            "e": e,
            "schedule_time": schedule_time,
            "schedule_days": schedule_days,
            "sessions": [
                (x, att.get(x.pk))
                for x in sessions
            ],
            "next_session": next((x for x in sessions
                                  if x.session_status == "SCHEDULED" and x.session_date >= today), None),
            "schedule_display": schedule_display,
            "scheduled_count": sum(x.session_status != "CANCELLED" for x in sessions),
            "cancelled_count": sum(x.session_status == "CANCELLED" for x in sessions),
            "present": sum(
                1 for a in att.values()
                if a.attendance_status in ("PRESENT", "LATE")
            ),
            "recorded": len(att),
        })

    return render(
        request,
        "portal/classes.html",
        {
            "rows": rows,
            "today": today
        }
    )


# ======================================================
# 6. DANH SÁCH BÀI TẬP
# ======================================================

@student_required
def assignments(request):

    recips = (
        _my_recipients(request.student)
        .order_by("-assignment__assigned_at")
    )

    rows = []

    for r in recips:

        subs = sorted(
            r.submissions.all(),
            key=lambda x: x.submitted_at
        )

        final = next(
            (x for x in subs if x.is_final),
            None
        )

        rows.append({
            "r": r,
            "a": r.assignment,
            "final": final,
            "count": len(subs)
        })

    return render(
        request,
        "portal/assignments.html",
        {
            "rows": rows,
            "now": timezone.now()
        }
    )


# ======================================================
# 7. FORM NỘP BÀI
# ======================================================

class SubmitForm(BootstrapForm):

    file_url = forms.URLField(
        label="Link tệp ghi âm/video (Google Drive/Cloud)",
        required=False,
        widget=forms.URLInput(attrs={
            "placeholder": "https://drive.google.com/..."
        })
    )

    submission_content = forms.CharField(
        label="Ghi chú / nội dung bài làm",
        required=False,
        widget=forms.Textarea(attrs={
            "rows": 3
        })
    )


# ======================================================
# 8. CHI TIẾT BÀI TẬP VÀ NỘP BÀI
# ======================================================

@student_required
def assignment_detail(request, recipient_id):

    r = get_object_or_404(
        _my_recipients(request.student),
        pk=recipient_id
    )

    form = SubmitForm(request.POST or None)

    if request.method == "POST" and form.is_valid():

        try:

            learning_services.submit(
                recipient=r,
                performed_by=request.user,
                **form.cleaned_data
            )

        except (ValidationError, PermissionDenied) as exc:

            apply_errors(form, exc)

        else:

            messages.success(
                request,
                "Nộp bài thành công! Giáo viên sẽ phản hồi sớm nhé 🎧"
            )

            return redirect(
                "portal:assignment_detail",
                recipient_id=r.pk
            )

    subs = r.submissions.order_by("submitted_at")
    final = next((x for x in subs if x.is_final), None)

    approved = {
        f.submission_id: f
        for f in _approved_feedback(
            request.student
        ).filter(submission__recipient=r)
    }

    return render(
        request,
        "portal/assignment_detail.html",
        {
            "r": r,
            "a": r.assignment,
            "form": form,
            "subs": [
                (x, approved.get(x.pk))
                for x in subs
            ],
            "remaining": learning_services.remaining_attempts(r),
            "state": learning_services.submission_state(r.assignment, final, approved.get(final.pk) if final else None),
            "final": final,
            "shadowing_video_url": SHADOWING_VIDEO_URL,
            "shadowing_video_embed": youtube_embed_url(SHADOWING_VIDEO_URL),
            # Được nộp lại không giới hạn số lần, kể cả sau khi đã có nhận xét.
            "can_submit": (
                r.assignment.assignment_status == "PUBLISHED"
                and r.enrollment.enrollment_status == "ACTIVE"
                and r.recipient_status == "ASSIGNED"
            )
        }
    )


# ======================================================
# 9. FEEDBACK GIÁO VIÊN
# ======================================================

@student_required
def feedback(request):

    feedbacks = list(
        _approved_feedback(request.student)
        .order_by("-reviewed_at", "-feedback_id")
    )

    unread_count = sum(
        1 for f in feedbacks
        if f.student_read_at is None
    )

    return render(
        request,
        "portal/feedback.html",
        {
            "feedbacks": feedbacks,
            "unread_count": unread_count,
            "read_count": len(feedbacks) - unread_count,
        }
    )


# ======================================================
# 10. ĐÁNH DẤU FEEDBACK ĐÃ ĐỌC
# ======================================================

@student_required
@require_POST
def feedback_mark_read(request, feedback_id):

    item = get_object_or_404(
        Feedback,
        pk=feedback_id,
        enrollment__student=request.student,
        feedback_status=FeedbackStatus.APPROVED,
    )

    if item.student_read_at is None:

        item.student_read_at = timezone.now()

        item.save(
            update_fields=["student_read_at"]
        )

    return JsonResponse({
        "ok": True,
        "read": True,
    })


# ======================================================
# 11. HỒ SƠ PHÁT ÂM
# ======================================================

@student_required
def pronunciation(request):

    profile = getattr(
        request.student,
        "pronunciation_profile",
        None
    )

    errors = (
        profile.errors
        .select_related("pronunciation_error")
        .prefetch_related("history__updated_by", "history__evidence_submission__recipient__assignment")
        if profile else []
    )

    counts = {
        "NEW": 0,
        "IMPROVING": 0,
        "IMPROVED": 0
    }

    for e in errors:
        counts[e.current_status] += 1

    total = sum(counts.values())

    # Vòng tổng quan chia 3 màu theo trạng thái (giống màu thẻ lỗi):
    # xanh = đã cải thiện, vàng = đang luyện, tím = mới ghi nhận.
    seg_improved = round(counts["IMPROVED"] * 100 / total, 2) if total else 0
    seg_improving = round((counts["IMPROVED"] + counts["IMPROVING"]) * 100 / total, 2) if total else 0
    # Tiến độ theo nấc (giống 3 thanh trên mỗi thẻ): Mới = 0, Đang luyện = 1/2, Đã cải thiện = trọn vẹn.
    progress = round((counts["IMPROVED"] * 2 + counts["IMPROVING"]) * 100 / (total * 2)) if total else 0

    from apps.students.assessment_results import pronunciation_comparisons
    return render(
        request,
        "portal/pronunciation.html",
        {
            "profile": profile,
            "pronunciation_comparisons": pronunciation_comparisons(request.student),
            "errors": errors,
            "counts": counts,
            "total": total,
            "seg_improved": seg_improved,
            "seg_improving": seg_improving,
            "progress": progress,
            "pct": (
                round(counts["IMPROVED"] * 100 / total)
                if total else 0
            )
        }
    )


# ======================================================
# 12. FORM YÊU CẦU HỖ TRỢ
# ======================================================

# ======================================================
# 13. GỬI YÊU CẦU HỖ TRỢ
# ======================================================

@student_required
def support(request):
    """Học viên chỉ theo dõi Ticket do CSKH/Trợ giảng tạo và xử lý."""
    if request.method == "POST":
        messages.info(
            request,
            "Hãy trao đổi với CSKH qua Hội thoại nội bộ trước; nhân viên sẽ tạo Ticket khi cần theo dõi xử lý."
        )
        return redirect("portal:messages")
    tickets = (
        request.student.care_tickets
        .select_related("assigned_to", "conversation")
        .prefetch_related("history__changed_by")
        .order_by("-created_at")
    )
    return render(request, "portal/support.html", {"tickets": tickets})


class StudentConversationForm(BootstrapForm):
    first_message = forms.CharField(
        label="Tin nhắn",
        widget=forms.Textarea(attrs={
            "rows": 2,
            "placeholder": "Nhập nội dung bạn muốn trao đổi với trung tâm...",
        }),
    )


@student_required
def conversation_create(request):
    # Giữ URL cũ để các liên kết/bookmark không bị 404.
    # Học viên không tạo nhiều hội thoại; chỉ dùng một kênh trao đổi lâu dài.
    return redirect("portal:messages")


# ======================================================
# 14. HỘI THOẠI NỘI BỘ – MỘT ĐIỂM TRUY CẬP DUY NHẤT
# ======================================================

@student_required
def messages_list(request):
    """
    Trang /hoc-vien/tin-nhan/ là màn hình chat duy nhất.
    Nếu học viên đã có hội thoại CRM thì mở thẳng hội thoại đó; nếu chưa có,
    hiển thị ô gửi tin nhắn đầu tiên và tạo hội thoại khi gửi.
    """
    conversation = (
        request.student.conversations
        .filter(channel="CRM_CHAT")
        .order_by("-started_at", "-conversation_id")
        .first()
    )

    if request.method == "POST":
        if conversation:
            try:
                care_services.send_message(
                    conversation=conversation,
                    performed_by=request.user,
                    content=request.POST.get("content"),
                    attachment_url=request.POST.get("attachment_url"),
                )
            except (ValidationError, PermissionDenied) as exc:
                messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
            return redirect("portal:messages")

        form = StudentConversationForm(request.POST)
        if form.is_valid():
            try:
                conversation = care_services.student_open_conversation(
                    student=request.student,
                    conversation_type=ConversationType.SERVICE_SUPPORT,
                    performed_by=request.user,
                    first_message=form.cleaned_data["first_message"],
                )
            except (ValidationError, PermissionDenied) as exc:
                messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
            else:
                return redirect("portal:messages")
    else:
        form = StudentConversationForm()

    if conversation:
        care_services.mark_conversation_read(conversation=conversation, user=request.user)
        chat_messages = conversation.messages.select_related("sender").order_by("sent_at", "pk")
    else:
        chat_messages = []

    return render(request, "portal/conversation.html", {
        "c": conversation,
        "msgs": chat_messages,
        "first_message_form": form,
    })


@student_required
def conversation(request, pk):
    # URL chi tiết cũ chỉ là URL tương thích; không còn tách màn hình danh sách/chat.
    get_object_or_404(Conversation, pk=pk, student=request.student, channel="CRM_CHAT")
    return redirect("portal:messages")


# ======================================================
# 16. HỒ SƠ HỌC VIÊN 360°
# DASHBOARD + POPUP CHỈNH SỬA THÔNG TIN
# ======================================================

class StudentPasswordChangeForm(PasswordChangeForm):
    """Học viên tự đổi mật khẩu: phải nhập đúng mật khẩu hiện tại;
    mật khẩu mới phải qua bộ kiểm tra AUTH_PASSWORD_VALIDATORS của hệ thống."""

    error_messages = {
        **PasswordChangeForm.error_messages,
        "password_incorrect": "Mật khẩu hiện tại không đúng. Vui lòng nhập lại.",
        "password_mismatch": "Hai lần nhập mật khẩu mới không khớp nhau.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        labels = {
            "old_password": "Mật khẩu hiện tại",
            "new_password1": "Mật khẩu mới",
            "new_password2": "Nhập lại mật khẩu mới",
        }
        for name, label in labels.items():
            self.fields[name].label = label
            self.fields[name].widget.attrs.update({"autocomplete": "current-password" if name == "old_password"
                                                   else "new-password"})
        self.fields["old_password"].widget.attrs["autofocus"] = False
        self.fields["new_password1"].help_text = (
            "Ít nhất 8 ký tự, không toàn chữ số, không quá giống tên đăng nhập "
            "và không phải mật khẩu quá phổ biến."
        )

    def clean_new_password1(self):
        new = self.cleaned_data.get("new_password1")
        if new and self.user.check_password(new):
            raise ValidationError("Mật khẩu mới phải khác mật khẩu hiện tại.")
        return new


@student_required
def profile(request):

    s = request.student

    # --------------------------------------------------
    # 0. FORM CHỈNH SỬA THÔNG TIN CÁ NHÂN
    # --------------------------------------------------

    profile_form = StudentProfileUpdateForm(instance=s)

    # Nếu truy cập URL có ?edit=1 thì mở popup
    open_edit_modal = request.GET.get("edit") == "1"

    # Đổi mật khẩu của chính học viên (?password=1 để mở sẵn popup)
    password_form = StudentPasswordChangeForm(user=request.user)
    open_password_modal = request.GET.get("password") == "1"

    if (
        request.method == "POST"
        and request.POST.get("action") == "change_password"
    ):

        password_form = StudentPasswordChangeForm(
            user=request.user,
            data=request.POST
        )

        if password_form.is_valid():

            password_form.save()

            # Giữ phiên đăng nhập hiện tại sau khi đổi mật khẩu
            # (các phiên đăng nhập ở máy khác sẽ tự đăng xuất).
            update_session_auth_hash(request, password_form.user)

            messages.success(
                request,
                "Đổi mật khẩu thành công! Lần đăng nhập sau hãy dùng mật khẩu mới."
            )

            return redirect("portal:profile")

        open_password_modal = True

    # Xử lý lưu thông tin từ popup
    if (
        request.method == "POST"
        and request.POST.get("action") == "update_profile"
    ):

        profile_form = StudentProfileUpdateForm(
            request.POST,
            instance=s
        )

        if profile_form.is_valid():

            profile_form.save()

            messages.success(
                request,
                "Thông tin cá nhân đã được cập nhật thành công!"
            )

            return redirect("portal:profile")

        # Có lỗi thì giữ popup mở
        open_edit_modal = True

        # Khôi phục dữ liệu hồ sơ gốc để không ảnh hưởng
        # thông tin đang hiển thị ở phần Dashboard
        s.refresh_from_db()

    # --------------------------------------------------
    # 1. DANH SÁCH ĐĂNG KÝ VÀ KHÓA HỌC
    # --------------------------------------------------

    enrollments = list(
        s.enrollments
        .select_related("course", "class_obj")
        .prefetch_related(
            "attendances__session",
            "assignment_recipients__submissions",
            "feedbacks",
        )
        .order_by("-registration_date")
    )

    # --------------------------------------------------
    # 2. TIẾN ĐỘ TỪNG KHÓA HỌC
    # --------------------------------------------------

    course_rows = []

    for e in enrollments:

        total = e.course.duration or 0
        done = 0

        if e.class_obj and e.enrollment_status in (
            "ACTIVE",
            "COMPLETED"
        ):

            done = (
                Session.objects
                .filter(class_obj=e.class_obj)
                .exclude(session_status="CANCELLED")
                .filter(
                    Q(session_status="COMPLETED")
                    | Q(attendances__enrollment=e)
                )
                .distinct()
                .count()
            )

        if total:

            done = min(done, total)

            progress = round(
                done * 100 / total
            )

        else:

            progress = 0

        course_rows.append({
            "enrollment": e,
            "total": total,
            "done": done,
            "progress": progress,
        })

    # Khóa học đang học

    active_course_row = next(
        (
            row for row in course_rows
            if row["enrollment"].enrollment_status == "ACTIVE"
        ),
        None
    )

    # --------------------------------------------------
    # 3. THỐNG KÊ CHUYÊN CẦN
    # --------------------------------------------------

    attendance_rows = []

    attendance_total = 0
    attendance_on_time = 0
    attendance_late = 0
    attendance_absent = 0

    for e in enrollments:

        for a in e.attendances.all():

            attendance_total += 1

            if a.attendance_status == "PRESENT":

                attendance_on_time += 1

            elif a.attendance_status == "LATE":

                attendance_late += 1

            elif a.attendance_status == "ABSENT":

                attendance_absent += 1

            attendance_rows.append({
                "enrollment": e,
                "attendance": a,
            })

    attendance_present = (
        attendance_on_time + attendance_late
    )

    attendance_pct = (
        round(
            attendance_present * 100 / attendance_total
        )
        if attendance_total else 0
    )

    attendance_other = max(
        attendance_total
        - attendance_on_time
        - attendance_late
        - attendance_absent,
        0
    )

    attendance_chart = [

        {
            "label": "Đúng giờ",
            "count": attendance_on_time,
            "pct": (
                round(
                    attendance_on_time * 100 / attendance_total
                )
                if attendance_total else 0
            ),
            "color": "green",
        },

        {
            "label": "Đi muộn",
            "count": attendance_late,
            "pct": (
                round(
                    attendance_late * 100 / attendance_total
                )
                if attendance_total else 0
            ),
            "color": "yellow",
        },

        {
            "label": "Vắng",
            "count": attendance_absent,
            "pct": (
                round(
                    attendance_absent * 100 / attendance_total
                )
                if attendance_total else 0
            ),
            "color": "red",
        },

    ]

    attendance_rows.sort(
        key=lambda item: (
            item["attendance"].session.session_date
            or timezone.localdate()
        ),
        reverse=True
    )

    # --------------------------------------------------
    # 4. THỐNG KÊ BÀI TẬP
    # --------------------------------------------------

    recipients = list(
        _my_recipients(s)
    )

    assignment_total = len(recipients)

    assignment_done = sum(
        1 for r in recipients
        if any(
            sub.is_final
            for sub in r.submissions.all()
        )
    )

    assignment_pending = (
        assignment_total - assignment_done
    )

    assignment_pct = (
        round(
            assignment_done * 100 / assignment_total
        )
        if assignment_total else 0
    )

    # --------------------------------------------------
    # 5. TIẾN ĐỘ PHÁT ÂM
    # --------------------------------------------------

    pronunciation_profile = getattr(
        s,
        "pronunciation_profile",
        None
    )

    pronunciation_errors = (
        list(
            pronunciation_profile.errors
            .select_related("pronunciation_error")
            .order_by("-identified_at")
        )
        if pronunciation_profile else []
    )

    pronunciation_counts = {
        "NEW": 0,
        "IMPROVING": 0,
        "IMPROVED": 0,
    }

    for error in pronunciation_errors:

        if error.current_status in pronunciation_counts:

            pronunciation_counts[
                error.current_status
            ] += 1

    pronunciation_total = sum(
        pronunciation_counts.values()
    )

    # Tiến độ theo nấc (giống trang Phát âm): Mới = 0, Đang luyện = 1/2, Đã cải thiện = trọn vẹn.
    pronunciation_pct = (
        round(
            (pronunciation_counts["IMPROVED"] * 2 + pronunciation_counts["IMPROVING"])
            * 100 / (pronunciation_total * 2)
        )
        if pronunciation_total else 0
    )
    # Ranh giới các màu trên vòng: xanh (đã cải thiện) → vàng (đang luyện) → tím (mới ghi nhận).
    pronunciation_seg_a = (
        round(pronunciation_counts["IMPROVED"] * 100 / pronunciation_total, 2)
        if pronunciation_total else 0
    )
    pronunciation_seg_b = (
        round((pronunciation_counts["IMPROVED"] + pronunciation_counts["IMPROVING"]) * 100 / pronunciation_total, 2)
        if pronunciation_total else 0
    )

    pronunciation_bars = [

        {
            "label": "Đã cải thiện",
            "count": pronunciation_counts["IMPROVED"],
            "pct": (
                round(
                    pronunciation_counts["IMPROVED"]
                    * 100 / pronunciation_total
                )
                if pronunciation_total else 0
            ),
            "color": "pron-improved",
        },

        {
            "label": "Đang luyện tập",
            "count": pronunciation_counts["IMPROVING"],
            "pct": (
                round(
                    pronunciation_counts["IMPROVING"]
                    * 100 / pronunciation_total
                )
                if pronunciation_total else 0
            ),
            "color": "pron-improving",
        },

        {
            "label": "Mới ghi nhận",
            "count": pronunciation_counts["NEW"],
            "pct": (
                round(
                    pronunciation_counts["NEW"]
                    * 100 / pronunciation_total
                )
                if pronunciation_total else 0
            ),
            "color": "pron-new",
        },

    ]

    # --------------------------------------------------
    # 6. FEEDBACK GIÁO VIÊN
    # --------------------------------------------------

    feedback_qs = (
        _approved_feedback(s)
        .order_by("-reviewed_at", "-feedback_id")
    )

    feedback_count = feedback_qs.count()

    feedbacks = list(
        feedback_qs[:4]
    )

    # --------------------------------------------------
    # 7. LỊCH SỬ CHĂM SÓC
    # --------------------------------------------------

    care_tickets = list(
        s.care_tickets
        .select_related("assigned_to", "conversation")
        .prefetch_related("history__changed_by")
        .order_by("-created_at")[:5]
    )

    open_tickets = (
        s.care_tickets
        .filter(
            ticket_status__in=CareTicket.OPEN_STATUSES
        )
        .count()
    )

    # --------------------------------------------------
    # 8. DỮ LIỆU DASHBOARD VÀ POPUP
    # --------------------------------------------------

    context = {

        "s": s,

        "enrollments": enrollments,

        # Popup chỉnh sửa thông tin cá nhân
        "profile_form": profile_form,
        "open_edit_modal": open_edit_modal,
        "password_form": password_form,
        "open_password_modal": open_password_modal,

        # Khóa học
        "course_rows": course_rows,
        "active_course_row": active_course_row,

        "active_course_pct": (
            active_course_row["progress"]
            if active_course_row else 0
        ),

        # Chuyên cần
        "attendance_total": attendance_total,
        "attendance_present": attendance_present,
        "attendance_pct": attendance_pct,
        "attendance_other": attendance_other,
        "attendance_chart": attendance_chart,
        "attendance_rows": attendance_rows[:6],

        # Bài tập
        "assignment_total": assignment_total,
        "assignment_done": assignment_done,
        "assignment_pending": assignment_pending,
        "assignment_pct": assignment_pct,

        # Phát âm
        "pronunciation_errors": pronunciation_errors[:5],
        "pronunciation_counts": pronunciation_counts,
        "pronunciation_total": pronunciation_total,
        "pronunciation_pct": pronunciation_pct,
        "pronunciation_seg_a": pronunciation_seg_a,
        "pronunciation_seg_b": pronunciation_seg_b,
        "pronunciation_bars": pronunciation_bars,

        # Feedback
        "feedbacks": feedbacks,
        "feedback_count": feedback_count,

        # Chăm sóc
        "care_tickets": care_tickets,
        "open_tickets": open_tickets,
    }

    from apps.students.assessment_results import pronunciation_comparisons
    context["pronunciation_comparisons"] = pronunciation_comparisons(request.student)
    return render(
        request,
        "portal/profile.html",
        context
    )


# ======================================================
# 17. ĐIỀU HƯỚNG CŨ SANG POPUP CHỈNH SỬA HỒ SƠ
# ======================================================

@student_required
def profile_edit(request):

    # Giữ URL cũ để không làm hỏng các liên kết hiện tại.
    # Truy cập URL này sẽ quay về hồ sơ 360° và mở popup.

    return redirect(
        f"{reverse('portal:profile')}?edit=1"
    )


# ======================================================
# 18. PHÂN LOẠI KHÓA HỌC THEO DỮ LIỆU COURSE.category
# ======================================================

# ======================================================
# 19. DANH MỤC KHÓA HỌC
# ======================================================

@student_required
def courses(request):
    """
    Danh mục khóa học cho học viên.

    GET:
        - Xem khóa học và các lớp thuộc khóa.
        - Lọc đúng hai nhóm Người lớn / Thiếu nhi theo Course.category.
        - Xem trạng thái đăng ký.

    POST:
        - Gửi yêu cầu đăng ký học tiếp cho CSKH.
        - Không tự tạo Enrollment.
        - Không tự kích hoạt khóa học.
    """

    student = request.student

    # Khóa học đang theo học

    active_enrollment = (
        student.enrollments
        .filter(enrollment_status="ACTIVE")
        .select_related("course", "class_obj")
        .first()
    )

    # Các đăng ký đang còn hiệu lực / chờ xử lý

    enrollments = (
        student.enrollments
        .filter(
            enrollment_status__in=[
                "PENDING",
                "WAITLISTED",
                "ACTIVE",
            ]
        )
        .select_related("course", "class_obj")
        .order_by("-registration_date")
    )

    enrollment_by_course = {}

    for enrollment in enrollments:

        enrollment_by_course.setdefault(
            enrollment.course_id,
            enrollment
        )

    # Yêu cầu đăng ký chưa được giải quyết

    request_titles = set(
        CareTicket.objects.filter(
            student=student,
            ticket_category="REGISTRATION",
            ticket_status__in=CareTicket.OPEN_STATUSES,
        ).values_list("title", flat=True)
    )
    request_titles.update(
        student.conversations.filter(
            channel="CRM_CHAT",
            subject__startswith="Đăng ký học tiếp:",
        ).values_list("subject", flat=True)
    )

    # Xử lý đăng ký khóa học

    if request.method == "POST":

        course_id = request.POST.get("course_id")
        class_id = request.POST.get("class_id")

        note = (
            request.POST.get("ghi_chu") or ""
        ).strip()[:1000]

        course = get_object_or_404(
            Course,
            pk=course_id,
            course_status="ACTIVE",
        )

        if course.pk in enrollment_by_course:

            messages.info(
                request,
                "Bạn đã có đăng ký cho khóa học này. "
                "Vui lòng xem trạng thái trong Hồ sơ 360°."
            )

            return redirect("portal:courses")

        title = f"Đăng ký học tiếp: {course.course_name}"

        if title in request_titles:

            messages.info(
                request,
                "Bạn đã gửi yêu cầu cho khóa học này. "
                "CSKH sẽ tiếp nhận và tư vấn."
            )

            return redirect("portal:courses")

        # Lớp mong muốn chỉ là nguyện vọng

        selected_class = None

        if class_id:

            selected_class = (
                course.classes
                .filter(pk=class_id)
                .exclude(class_status="CANCELLED")
                .first()
            )

            if selected_class is None:

                messages.error(
                    request,
                    "Lớp đã chọn không hợp lệ."
                )

                return redirect("portal:courses")

        description = (
            f"Học viên muốn đăng ký khóa: "
            f"{course.course_name}.\n"
        )

        if selected_class:

            description += (
                f"Lớp mong muốn: "
                f"{selected_class.class_name}.\n"
            )

        else:

            description += (
                "Lớp mong muốn: CSKH tư vấn.\n"
            )

        if active_enrollment:

            description += (
                "Khóa đang học: "
                f"{active_enrollment.course.course_name}.\n"
                "Chỉ xếp khóa mới sau khi đủ điều kiện.\n"
            )

        if note:

            description += f"Ghi chú học viên: {note}\n"

        description += (
            "Đây là yêu cầu tư vấn/đăng ký, "
            "không phải lượt ghi danh đã xác nhận. "
            "CSKH cần kiểm tra sĩ số, lịch học "
            "và điều kiện bắt đầu khóa."
        )

        try:
            conversation = care_services.student_open_conversation(
                student=student,
                conversation_type=ConversationType.SERVICE_SUPPORT,
                subject=title,
                first_message=description,
                performed_by=request.user,
            )
        except (ValidationError, PermissionDenied) as exc:
            messages.error(
                request,
                "Không gửi được yêu cầu: "
                + " ".join(getattr(exc, "messages", [str(exc)]))
            )
            return redirect("portal:courses")

        messages.success(
            request,
            "Đã gửi yêu cầu tư vấn đến CSKH qua hội thoại nội bộ. "
            "Nhân viên sẽ kiểm tra và tạo Ticket nếu cần theo dõi nhiều bước."
        )
        return redirect("portal:conversation", pk=conversation.pk)

    # Danh sách khóa học

    keyword = (
        request.GET.get("q") or ""
    ).strip()

    selected_category = request.GET.get("nhom", "ALL")

    if selected_category not in ("ALL", "ADULT", "CHILDREN"):
        selected_category = "ALL"

    courses_qs = (
        Course.objects
        .filter(course_status="ACTIVE")
        .prefetch_related("classes")
        .order_by("course_name")
    )

    if keyword:

        courses_qs = courses_qs.filter(
            course_name__icontains=keyword
        )

    course_rows = []

    for course in courses_qs:

        # Phân loại bằng trường category đã có trong Course, tuyệt đối không
        # suy đoán theo tên khóa. Dữ liệu legacy NULL chỉ xuất hiện ở Tất cả.
        category = course.category

        if selected_category != "ALL" and category != selected_category:
            continue

        # Không hiển thị lớp đã hủy

        class_list = [
            cls
            for cls in course.classes.all()
            if cls.class_status != "CANCELLED"
        ]

        current_registration = (
            enrollment_by_course.get(course.pk)
        )

        title = f"Đăng ký học tiếp: {course.course_name}"

        has_request = title in request_titles

        course_rows.append({
            "course": course,
            "category": category,
            "category_label": course.get_category_display() if category else "Chưa phân loại",
            "classes": class_list,
            "registration": current_registration,
            "has_request": has_request,

            "can_request": (
                current_registration is None
                and not has_request
            ),
        })

    return render(
        request,
        "portal/courses.html",
        {
            "course_rows": course_rows,
            "active_enrollment": active_enrollment,
            "selected_category": selected_category,
            "keyword": keyword,
        }
    )


# ======================================================
# THÔNG BÁO (bài tập mới, bài đã chấm, trung tâm trả lời tin nhắn)
# ======================================================

@student_required
def notifications(request):
    from apps.learning.views import notification_page_context

    return render(request, "portal/notifications.html", notification_page_context(request))
