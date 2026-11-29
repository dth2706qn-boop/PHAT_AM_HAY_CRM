from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.core.testing import make_team, running_class

from . import services as L
from .models import Assignment, AssignmentRecipient, Submission
from apps.training.models import Lesson


def make_assignment(team, cls, **kw):
    lesson = kw.pop("lesson", None) or Lesson.objects.create(course=cls.course, lesson_number=1, title="Bài học demo")
    a = Assignment(class_obj=cls, lesson=lesson, title="Luyện /θ/", due_at=timezone.now() + timedelta(days=3), **kw)
    L.save_assignment(assignment=a, performed_by=team["gv"].user)
    return L.publish_assignment(assignment=a, performed_by=team["gv"].user)


@override_settings(SUBMISSION_ALLOWED_URL_HOSTS=["drive.google.com"])
class AssignmentTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team, students=2)

    def test_only_assigned_teacher_creates(self):
        with self.assertRaises(PermissionDenied):
            L.save_assignment(assignment=Assignment(class_obj=self.cls, title="x"), performed_by=self.team["ta"].user)

    def test_assignment_keeps_short_requirement_and_detailed_instructions(self):
        lesson = Lesson.objects.create(course=self.cls.course, lesson_number=1, title="Bài phát âm")
        assignment = Assignment(
            class_obj=self.cls,
            lesson=lesson,
            title="Bài phát âm",
            description="Ghi âm đoạn hội thoại ngắn",
            instructions="Đọc chậm, chú ý trọng âm và gửi link ghi âm.",
            due_at=timezone.now() + timedelta(days=3),
        )
        L.save_assignment(assignment=assignment, performed_by=self.team["gv"].user)
        assignment.refresh_from_db()
        self.assertEqual(assignment.description, "Ghi âm đoạn hội thoại ngắn")
        self.assertIn("chú ý trọng âm", assignment.instructions)

    def test_assignment_can_be_linked_to_lesson_of_class_course(self):
        lesson = Lesson.objects.create(course=self.cls.course, lesson_number=1, title="Nguyên âm đơn")
        assignment = Assignment(class_obj=self.cls, lesson=lesson, title="Luyện nguyên âm",
                                expected_output="01 file ghi âm", grading_criteria="Độ chính xác và trọng âm")
        L.save_assignment(assignment=assignment, performed_by=self.team["gv"].user)
        assignment.refresh_from_db()
        self.assertEqual(assignment.lesson_id, lesson.pk)
        self.assertEqual(assignment.expected_output, "01 file ghi âm")


    def test_assignment_requires_a_specific_lesson(self):
        assignment = Assignment(class_obj=self.cls, title="Thiếu bài học")
        with self.assertRaises(ValidationError):
            L.save_assignment(assignment=assignment, performed_by=self.team["gv"].user)

    def test_assignment_rejects_lesson_from_another_course(self):
        other = __import__("apps.core.testing", fromlist=["make_course"]).make_course("Giao tiếp")
        lesson = Lesson.objects.create(course=other, lesson_number=1, title="Chào hỏi")
        assignment = Assignment(class_obj=self.cls, lesson=lesson, title="Bài không hợp lệ")
        with self.assertRaises(ValidationError):
            L.save_assignment(assignment=assignment, performed_by=self.team["gv"].user)

    def test_publish_creates_recipient_per_active_enrollment(self):
        a = make_assignment(self.team, self.cls)
        self.assertEqual(a.assignment_status, "PUBLISHED")
        self.assertEqual(AssignmentRecipient.objects.filter(assignment=a).count(), 2)

    def test_submit_own_only_and_file_host_check(self):
        a = make_assignment(self.team, self.cls)
        r0 = a.recipients.get(enrollment=self.ens[0])
        u1 = self.ens[1].student.user
        with self.assertRaises(PermissionDenied):
            L.submit(recipient=r0, performed_by=u1, submission_content="x")
        u0 = self.ens[0].student.user
        with self.assertRaises(ValidationError):
            L.submit(recipient=r0, performed_by=u0, file_url="https://evil.example.com/a.mp3")
        with self.assertRaises(ValidationError):
            L.submit(recipient=r0, performed_by=u0)
        s = L.submit(recipient=r0, performed_by=u0, file_url="https://drive.google.com/file/d/abc")
        self.assertTrue(s.is_final)
        self.assertEqual(s.submission_status, "SUBMITTED")

    def test_resubmission_limits_and_single_final(self):
        a = make_assignment(self.team, self.cls, allow_resubmission=True, max_attempts=2)
        r = a.recipients.get(enrollment=self.ens[0])
        u = self.ens[0].student.user
        s1 = L.submit(recipient=r, performed_by=u, submission_content="lần 1")
        s2 = L.submit(recipient=r, performed_by=u, submission_content="lần 2")
        s1.refresh_from_db()
        self.assertFalse(s1.is_final)
        self.assertTrue(s2.is_final)
        self.assertEqual(s2.attempt_number, 2)
        with self.assertRaises(ValidationError):
            L.submit(recipient=r, performed_by=u, submission_content="lần 3")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Submission.objects.filter(pk=s1.pk).update(is_final=True)

    def test_no_resubmission_when_not_allowed(self):
        a = make_assignment(self.team, self.cls)
        r = a.recipients.get(enrollment=self.ens[0])
        u = self.ens[0].student.user
        L.submit(recipient=r, performed_by=u, submission_content="1")
        with self.assertRaises(ValidationError):
            L.submit(recipient=r, performed_by=u, submission_content="2")

    def test_late_submission_marked_late(self):
        a = make_assignment(self.team, self.cls)
        Assignment.objects.filter(pk=a.pk).update(due_at=timezone.now() - timedelta(minutes=1), assigned_at=timezone.now() - timedelta(days=1))
        r = a.recipients.get(enrollment=self.ens[0])
        s = L.submit(recipient=r, performed_by=self.ens[0].student.user, submission_content="x")
        self.assertEqual(s.submission_status, "LATE")


class AssignmentDetailDisplayTests(TestCase):
    def test_teacher_sees_structured_assignment_fields(self):
        team = make_team()
        class_obj, _ = running_class(team, students=1)
        lesson = Lesson.objects.create(course=class_obj.course, lesson_number=1, title="Trọng âm")
        assignment = Assignment(
            class_obj=class_obj,
            lesson=lesson,
            title="Luyện trọng âm",
            description="Đánh dấu trọng âm từ vựng.",
            instructions="Nghe mẫu, đọc lại và ghi âm.",
            expected_output="01 link ghi âm.",
            grading_criteria="Đúng trọng âm, âm rõ, nhịp tự nhiên.",
        )
        L.save_assignment(assignment=assignment, performed_by=team["gv"].user)
        self.client.force_login(team["gv"].user)
        response = self.client.get(f"/learning/{assignment.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "01 link ghi âm.")
        self.assertContains(response, "Đúng trọng âm, âm rõ, nhịp tự nhiên.")


class AssignmentLessonFormTests(TestCase):
    def test_lesson_field_is_required(self):
        team = make_team()
        class_obj, _ = running_class(team, students=1)
        self.client.force_login(team["gv"].user)
        response = self.client.get("/learning/new/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].fields["lesson"].required)

    def test_teacher_only_sees_lessons_for_assigned_course(self):
        from apps.core.testing import make_course
        from apps.training.models import Lesson
        team = make_team()
        class_obj, _ = running_class(team, students=1)
        own_lesson = Lesson.objects.create(course=class_obj.course, lesson_number=1, title="Bài thuộc lớp phụ trách")
        other_course = make_course("Khóa khác")
        other_lesson = Lesson.objects.create(course=other_course, lesson_number=1, title="Bài khóa khác")
        self.client.force_login(team["gv"].user)
        response = self.client.get("/learning/new/")
        self.assertEqual(response.status_code, 200)
        offered_ids = set(response.context["form"].fields["lesson"].queryset.values_list("pk", flat=True))
        self.assertIn(own_lesson.pk, offered_ids)
        self.assertNotIn(other_lesson.pk, offered_ids)
        self.assertContains(response, "Bước 1 · Phạm vi giao bài")
        self.assertContains(response, "Bước 4 · Kết quả cần nộp")
        self.assertContains(response, "Học viên sẽ nhìn thấy")
