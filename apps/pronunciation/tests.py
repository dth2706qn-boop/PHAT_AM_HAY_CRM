from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.core.testing import make_team, running_class

from . import services as P
from .models import PronunciationError, PronunciationHistory, StudentPronunciationError


class PronunciationTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team)
        self.student = self.ens[0].student
        self.err = P.save_catalog_error(error=PronunciationError(error_code="th-01", error_name="Âm /θ/", error_category="CONSONANT"),
                                        performed_by=self.team["admin"].user)

    def test_catalog_admin_only_code_upper(self):
        self.assertEqual(self.err.error_code, "TH-01")
        with self.assertRaises(PermissionDenied):
            P.save_catalog_error(error=PronunciationError(error_code="X", error_name="x", error_category="OTHER"), performed_by=self.team["gv"].user)

    def test_record_no_duplicate_open_error_and_history(self):
        e1 = P.record_student_error(student=self.student, pronunciation_error=self.err, performed_by=self.team["gv"].user, note="lần 1")
        e2 = P.record_student_error(student=self.student, pronunciation_error=self.err, performed_by=self.team["gv"].user, note="lần 2")
        self.assertEqual(e1.pk, e2.pk)
        self.assertEqual(StudentPronunciationError.objects.count(), 1)
        h = PronunciationHistory.objects.get()
        self.assertEqual((h.old_status, h.new_status), (None, "NEW"))

    def test_status_flow_new_improving_improved(self):
        e = P.record_student_error(student=self.student, pronunciation_error=self.err, performed_by=self.team["gv"].user)
        with self.assertRaises(ValidationError):
            P.change_error_status(student_error=e, new_status="IMPROVED", performed_by=self.team["gv"].user)
        P.change_error_status(student_error=e, new_status="IMPROVING", performed_by=self.team["gv"].user)
        P.change_error_status(student_error=e, new_status="IMPROVED", performed_by=self.team["gv"].user)
        self.assertEqual(PronunciationHistory.objects.count(), 3)
        # Lỗi đã cải thiện → có thể ghi nhận lại thành bản ghi mới
        e2 = P.record_student_error(student=self.student, pronunciation_error=self.err, performed_by=self.team["gv"].user)
        self.assertNotEqual(e.pk, e2.pk)

    def test_ta_and_cskh_cannot_record(self):
        for k in ("ta", "cskh"):
            with self.assertRaises(PermissionDenied):
                P.record_student_error(student=self.student, pronunciation_error=self.err, performed_by=self.team[k].user)

    def test_invalid_transition_rejected_by_db(self):
        e = P.record_student_error(student=self.student, pronunciation_error=self.err, performed_by=self.team["gv"].user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            PronunciationHistory.objects.create(student_pronunciation_error=e, old_status="IMPROVED", new_status="NEW",
                                                updated_by=self.team["gv"])
