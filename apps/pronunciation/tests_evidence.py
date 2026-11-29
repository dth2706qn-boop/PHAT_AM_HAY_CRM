"""Hành trình cải thiện: GV cập nhật trạng thái lỗi ngay trên trang chấm bài, lưu bài nộp làm căn cứ."""
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.core.testing import PWD, make_team, running_class
from apps.learning import services as L
from apps.learning.models import Assignment
from apps.training.models import Lesson

from . import services as P
from .models import PronunciationError, PronunciationHistory


class ImprovementEvidenceTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team, students=2)
        lesson = Lesson.objects.create(course=self.cls.course, lesson_number=1, title="Bài học 1")
        a = Assignment(class_obj=self.cls, lesson=lesson, title="Đọc đoạn văn /θ/", allow_resubmission=True)
        L.save_assignment(assignment=a, performed_by=self.team["gv"].user)
        L.publish_assignment(assignment=a, performed_by=self.team["gv"].user)
        self.student = self.ens[0].student
        rec = a.recipients.get(enrollment=self.ens[0])
        self.sub1 = L.submit(recipient=rec, performed_by=self.student.user, submission_content="lần 1")
        self.sub2 = L.submit(recipient=rec, performed_by=self.student.user, submission_content="lần 2")
        other_rec = a.recipients.get(enrollment=self.ens[1])
        self.other_sub = L.submit(recipient=other_rec, performed_by=self.ens[1].student.user, submission_content="x")
        cat = P.save_catalog_error(error=PronunciationError(error_code="TH-01", error_name="Âm /θ/",
                                                            error_category="CONSONANT"),
                                   performed_by=self.team["admin"].user)
        self.err = P.record_student_error(student=self.student, pronunciation_error=cat,
                                          performed_by=self.team["gv"].user, source_submission=self.sub1)

    def test_first_history_uses_source_submission(self):
        h = PronunciationHistory.objects.get(new_status="NEW")
        self.assertEqual(h.evidence_submission, self.sub1)

    def test_progress_from_review_page_saves_evidence(self):
        self.client.login(username="gv", password=PWD)
        url = f"/feedback/submissions/{self.sub2.pk}/"
        page = self.client.get(url).content.decode()
        self.assertIn("Lần này đã tiến bộ", page)
        r = self.client.post(url, {"progress_error": "", "error_id": self.err.pk, "new_status": "IMPROVING",
                                   "note": "đã rõ hơn"})
        self.assertEqual(r.status_code, 302)
        self.err.refresh_from_db()
        self.assertEqual(self.err.current_status, "IMPROVING")
        h = PronunciationHistory.objects.get(new_status="IMPROVING")
        self.assertEqual((h.evidence_submission, h.note), (self.sub2, "đã rõ hơn"))
        self.assertIn("Đã sửa được", self.client.get(url).content.decode())

    def test_ta_cannot_progress(self):
        self.client.login(username="ta", password=PWD)
        self.client.post(f"/feedback/submissions/{self.sub2.pk}/",
                         {"progress_error": "", "error_id": self.err.pk, "new_status": "IMPROVING"})
        self.err.refresh_from_db()
        self.assertEqual(self.err.current_status, "NEW")

    def test_evidence_must_belong_to_student(self):
        with self.assertRaises(ValidationError):
            P.change_error_status(student_error=self.err, new_status="IMPROVING", performed_by=self.team["gv"].user,
                                  evidence_submission=self.other_sub)
        # Không đổi được lỗi của học viên A qua trang bài nộp của học viên B
        self.client.login(username="gv", password=PWD)
        r = self.client.post(f"/feedback/submissions/{self.other_sub.pk}/",
                             {"progress_error": "", "error_id": self.err.pk, "new_status": "IMPROVING"})
        self.assertEqual(r.status_code, 404)

    def test_student_sees_evidence_link(self):
        P.change_error_status(student_error=self.err, new_status="IMPROVING", performed_by=self.team["gv"].user,
                              evidence_submission=self.sub2)
        self.client.login(username=self.student.user.username, password=PWD)
        html = self.client.get("/hoc-vien/phat-am/").content.decode()
        self.assertIn(f"/hoc-vien/bai-tap/{self.sub2.recipient_id}/", html)
        self.assertIn("Căn cứ:", html)
