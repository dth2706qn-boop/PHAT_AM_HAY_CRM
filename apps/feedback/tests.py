from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.core.testing import make_team, running_class
from apps.learning import services as L
from apps.learning.models import Assignment
from apps.training.models import Lesson

from . import services as F
from .models import Feedback


class FeedbackTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team, students=2)
        lesson = Lesson.objects.create(course=self.cls.course, lesson_number=1, title="Bài học 1")
        a = Assignment(class_obj=self.cls, lesson=lesson, title="Bài 1")
        L.save_assignment(assignment=a, performed_by=self.team["gv"].user)
        L.publish_assignment(assignment=a, performed_by=self.team["gv"].user)
        self.rec = a.recipients.get(enrollment=self.ens[0])
        self.sub = L.submit(recipient=self.rec, performed_by=self.ens[0].student.user, submission_content="audio")

    def test_ta_draft_review_teacher_approve(self):
        fb = F.create_feedback(enrollment=self.ens[0], submission=self.sub, content="Âm /θ/ chưa chuẩn",
                               performed_by=self.team["ta"].user, submit_for_review=True)
        self.sub.refresh_from_db()
        self.assertEqual((fb.feedback_type, fb.feedback_status, self.sub.submission_status), ("SUBMISSION", "PENDING_REVIEW", "UNDER_REVIEW"))
        with self.assertRaises(PermissionDenied):  # TA không tự duyệt
            F.approve_feedback(feedback=fb, performed_by=self.team["ta"].user)
        F.approve_feedback(feedback=fb, performed_by=self.team["gv"].user)
        fb.refresh_from_db(); self.sub.refresh_from_db()
        self.assertEqual((fb.feedback_status, fb.reviewed_by, self.sub.submission_status), ("APPROVED", self.team["gv"], "REVIEWED"))
        with self.assertRaises(ValidationError):  # đã duyệt thì không ghi đè
            F.update_feedback(feedback=fb, performed_by=self.team["ta"].user, content="sửa")

    def test_reject_then_edit(self):
        fb = F.create_feedback(enrollment=self.ens[0], content="Tiến độ", performed_by=self.team["ta"].user, submit_for_review=True)
        self.assertEqual(fb.feedback_type, "PROGRESS")
        F.reject_feedback(feedback=fb, performed_by=self.team["gv"].user)
        F.update_feedback(feedback=fb, performed_by=self.team["ta"].user, content="Tiến độ (sửa)")
        fb.refresh_from_db()
        self.assertEqual((fb.feedback_status, fb.reviewed_by), ("DRAFT", None))

    def test_submission_must_match_enrollment(self):
        with self.assertRaises(ValidationError):
            F.create_feedback(enrollment=self.ens[1], submission=self.sub, content="x", performed_by=self.team["gv"].user)

    def test_cskh_cannot_create_feedback(self):
        with self.assertRaises(PermissionDenied):
            F.create_feedback(enrollment=self.ens[0], content="x", performed_by=self.team["cskh"].user)

    def test_student_portal_shows_approved_only(self):
        F.create_feedback(enrollment=self.ens[0], content="NHAP-NOI-BO", performed_by=self.team["ta"].user)
        fb = F.create_feedback(enrollment=self.ens[0], content="DA-DUYET-OK", performed_by=self.team["gv"].user)
        F.approve_feedback(feedback=fb, performed_by=self.team["gv"].user)
        self.client.login(username=self.ens[0].student.user.username, password="Test@12345")
        html = self.client.get("/hoc-vien/feedback/").content.decode()
        self.assertIn("DA-DUYET-OK", html)
        self.assertNotIn("NHAP-NOI-BO", html)
