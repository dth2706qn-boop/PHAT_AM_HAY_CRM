from django.test import TestCase

from apps.core.testing import PWD, make_staff, make_student, make_team, running_class


class Student360Tests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team)
        self.student = self.ens[0].student

    def test_cskh_sees_360(self):
        self.client.login(username="cskh", password=PWD)
        r = self.client.get(f"/students/{self.student.pk}/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, self.student.full_name)

    def test_teacher_limited_to_assigned_classes(self):
        other = make_student("Ngoài lớp", "0999999999")
        self.client.login(username="gv", password=PWD)
        self.assertEqual(self.client.get(f"/students/{self.student.pk}/").status_code, 200)
        self.assertEqual(self.client.get(f"/students/{other.pk}/").status_code, 403)
        make_staff("gv2", "TEACHER", "TEACHER")
        self.client.logout()
        self.client.login(username="gv2", password=PWD)
        self.assertEqual(self.client.get(f"/students/{self.student.pk}/").status_code, 403)

    def test_duplicate_phone_blocked_on_create(self):
        self.client.login(username="cskh", password=PWD)
        r = self.client.post("/students/new/", {"full_name": "Trùng", "phone": self.student.phone, "student_status": "ACTIVE",
                                                "contact_preference": "PHONE"})
        self.assertEqual(r.status_code, 200)  # form trả lỗi, không tạo
        from apps.students.models import Student
        self.assertEqual(Student.objects.filter(phone=self.student.phone).count(), 1)
    def test_manager_can_view_all_students(self):
        other = make_student("Học viên ngoài lớp", "0988888888")

        self.client.login(username="ql", password=PWD)

        response = self.client.get("/students/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.student.full_name)
        self.assertContains(response, other.full_name)

        response = self.client.get(f"/students/{other.pk}/")
        self.assertEqual(response.status_code, 200)


    def test_manager_cannot_create_student_from_student360(self):
        self.client.login(username="ql", password=PWD)

        response = self.client.post(
            f"/students/{self.student.pk}/",
            {"enroll": "1"}
        )

        self.assertEqual(response.status_code, 403)
class ReportTests(TestCase):
    def test_reports_admin_with_real_counts(self):
        team = make_team()
        running_class(team, students=3)
        self.client.login(username="ql", password=PWD)
        r = self.client.get("/dashboard/reports/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "IPA-01")


class StudentAccountManagementTests(TestCase):
    """CSKH cấp, đặt lại mật khẩu, khóa/mở tài khoản cổng học viên ngay trên hồ sơ học viên."""

    def setUp(self):
        from apps.core.testing import make_team
        self.team = make_team()
        self.s = make_student("HV Tài khoản", "0977000111")
        self.client.login(username="cskh", password=PWD)

    def test_provision_reset_lock_unlock(self):
        url = f"/students/{self.s.pk}/"
        r = self.client.get(url)
        self.assertContains(r, "Tài khoản cổng học viên")
        self.assertContains(r, 'value="0977000111"')  # gợi ý tên đăng nhập = SĐT
        self.client.post(url, {"provision": "1", "acc-username": "hv0977", "acc-password": "HocVien@2026"})
        self.s.refresh_from_db()
        self.assertEqual(self.s.user.username, "hv0977")
        r = self.client.post(url, {"reset_password": "1", "rp-new_password": "123"})
        self.assertEqual(r.status_code, 200)  # mật khẩu yếu bị từ chối
        self.client.post(url, {"reset_password": "1", "rp-new_password": "MatKhauMoi@2026"})
        self.s.user.refresh_from_db()
        self.assertTrue(self.s.user.check_password("MatKhauMoi@2026"))
        self.client.post(url, {"toggle_account": "lock"})
        self.s.user.refresh_from_db()
        self.assertFalse(self.s.user.is_active)
        self.client.post(url, {"toggle_account": "unlock"})
        self.s.user.refresh_from_db()
        self.assertTrue(self.s.user.is_active)

    def test_teacher_cannot_manage_account(self):
        self.client.login(username="gv", password=PWD)
        self.assertNotIn(self.client.get(f"/students/{self.s.pk}/").status_code, [200])
