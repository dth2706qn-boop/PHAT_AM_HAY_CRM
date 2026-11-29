"""GV/TA chỉ được xem lớp mình được phân công (CLASS_STAFF ACTIVE)."""
from django.test import TestCase

from apps.core.testing import PWD, make_course, make_staff, make_team, running_class
from apps.training import services as t


class OwnClassVisibilityTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.course = make_course()
        # Lớp A: gv/ta của team. Lớp B: cặp GV/TA khác.
        self.cls_a, self.ens_a = running_class(self.team, course=self.course, students=1, name="LOP-A")
        team_b = dict(self.team, gv=make_staff("gvb", "TEACHER", "TEACHER"),
                      ta=make_staff("tab", "TA", "TEACHING_ASSISTANT"))
        self.cls_b, self.ens_b = running_class(team_b, course=self.course, students=1, name="LOP-B")
        self.student_b = self.ens_b[0].student

    def _login(self, username):
        self.client.logout()
        self.assertTrue(self.client.login(username=username, password=PWD))

    def test_class_list_only_shows_own_classes(self):
        for user in ("gv", "ta"):
            self._login(user)
            names = {c.class_name for c in self.client.get("/training/?per_page=100").context["object_list"]}
            self.assertEqual(names, {"LOP-A"})

    def test_other_class_pages_forbidden(self):
        session_b = self.cls_b.sessions.first()
        for user in ("gv", "ta"):
            self._login(user)
            self.assertEqual(self.client.get(f"/training/{self.cls_b.pk}/").status_code, 403)
            self.assertEqual(self.client.get(f"/training/sessions/{session_b.pk}/attendance/").status_code, 403)
            self.assertEqual(self.client.get(f"/students/{self.student_b.pk}/").status_code, 403)
            self.assertEqual(self.client.get(f"/training/{self.cls_a.pk}/").status_code, 200)

    def test_course_detail_lists_only_own_classes(self):
        for user in ("gv", "ta"):
            self._login(user)
            html = self.client.get(f"/training/courses/{self.course.pk}/").content.decode()
            self.assertIn("LOP-A", html)
            self.assertNotIn("LOP-B", html)
        self._login("cskh")
        html = self.client.get(f"/training/courses/{self.course.pk}/").content.decode()
        self.assertIn("LOP-A", html)
        self.assertIn("LOP-B", html)

    def test_ended_assignment_loses_access(self):
        cs = self.cls_a.staff_assignments.get(staff=self.team["gv"], assignment_role="TEACHER")
        t.end_staff_assignment(class_staff=cs, performed_by=self.team["admin"].user)
        self._login("gv")
        self.assertEqual(self.client.get(f"/training/{self.cls_a.pk}/").status_code, 403)
        self.assertFalse(self.client.get("/training/?per_page=100").context["object_list"])

    def test_student_360_hides_other_class_data(self):
        # Học viên lớp A từng học xong lớp B (lịch sử) → GV lớp A không thấy dữ liệu lớp B.
        from apps.training.models import Enrollment
        student = self.ens_a[0].student
        cls_b2 = self.cls_b
        Enrollment.objects.filter(pk=self.ens_b[0].pk).update(student=student, enrollment_status="COMPLETED")
        self._login("gv")
        r = self.client.get(f"/students/{student.pk}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual({en.class_obj_id for en in r.context["enrollments"]}, {self.cls_a.pk})
        self.assertNotIn("LOP-B", r.content.decode())
        self._login("cskh")
        r = self.client.get(f"/students/{student.pk}/")
        self.assertIn(cls_b2.pk, {en.class_obj_id for en in r.context["enrollments"]})
