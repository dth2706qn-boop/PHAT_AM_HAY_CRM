"""Học viên tự đổi mật khẩu tại /hoc-vien/ho-so/."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.core.testing import PWD, make_team, running_class

URL = "/hoc-vien/ho-so/"
NEW = "PhatAmHay@2026"


class StudentChangePasswordTests(TestCase):
    def setUp(self):
        self.team = make_team()
        _, ens = running_class(self.team)
        self.user = ens[0].student.user
        self.client.login(username=self.user.username, password=PWD)

    def post(self, old, new1, new2):
        return self.client.post(URL, {"action": "change_password", "old_password": old,
                                      "new_password1": new1, "new_password2": new2})

    def test_button_and_modal_rendered(self):
        html = self.client.get(URL).content.decode()
        self.assertIn("Đổi mật khẩu", html)
        self.assertIn('name="old_password"', html)
        self.assertIn('id="passwordModal"', html)

    def test_change_success_keeps_session(self):
        r = self.post(PWD, NEW, NEW)
        self.assertRedirects(r, URL)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW))
        # vẫn đăng nhập sau khi đổi
        self.assertEqual(self.client.get(URL).status_code, 200)
        self.client.logout()
        self.assertFalse(self.client.login(username=self.user.username, password=PWD))
        self.assertTrue(self.client.login(username=self.user.username, password=NEW))

    def test_wrong_current_password(self):
        r = self.post("sai-mat-khau", NEW, NEW)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Mật khẩu hiện tại không đúng")
        self.assertContains(r, 'id="passwordModal"')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PWD))

    def test_mismatch_weak_and_same_password_rejected(self):
        self.assertContains(self.post(PWD, NEW, NEW + "x"), "không khớp")
        self.assertEqual(self.post(PWD, "12345678", "12345678").status_code, 200)
        self.assertContains(self.post(PWD, PWD, PWD), "phải khác mật khẩu hiện tại")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PWD))

    def test_only_changes_own_account(self):
        other = get_user_model().objects.exclude(pk=self.user.pk).filter(is_active=True).first()
        before = other.password
        self.client.post(URL, {"action": "change_password", "old_password": PWD, "new_password1": NEW,
                               "new_password2": NEW, "username": other.username, "user": other.pk})
        other.refresh_from_db()
        self.assertEqual(other.password, before)

    def test_staff_cannot_use_portal_form(self):
        self.client.logout()
        self.client.login(username="cskh", password=PWD)
        r = self.client.post(URL, {"action": "change_password", "old_password": PWD,
                                   "new_password1": NEW, "new_password2": NEW})
        self.assertNotEqual(r.status_code, 200)
        self.assertTrue(get_user_model().objects.get(username="cskh").check_password(PWD))
