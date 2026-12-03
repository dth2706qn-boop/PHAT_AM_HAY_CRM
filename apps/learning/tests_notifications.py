"""Thông báo bài nộp mới/nộp lại cho GV/TA; trạng thái thông báo độc lập với trạng thái chấm bài."""
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from apps.core.testing import PWD, make_staff, make_team, running_class
from apps.feedback import services as F
from apps.training import services as T

from . import services as L
from .models import Notification, Submission
from .tests import make_assignment


@override_settings(SUBMISSION_ALLOWED_URL_HOSTS=["drive.google.com"])
class SubmissionNotificationTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team, students=2)
        self.a = make_assignment(self.team, self.cls)
        self.r = self.a.recipients.get(enrollment=self.ens[0])
        self.hv = self.ens[0].student.user

    def submit(self, n=1):
        return L.submit(recipient=self.r, performed_by=self.hv, file_url=f"https://drive.google.com/file/d/ghi-am-{n}")

    def test_submit_notifies_class_teacher_and_ta_only(self):
        outsider = make_staff("gv2", "TEACHER", "TEACHER")
        sub = self.submit()
        notes = Notification.objects.filter(submission=sub)
        self.assertEqual({n.recipient_id for n in notes}, {self.team["gv"].user_id, self.team["ta"].user_id})
        self.assertFalse(Notification.objects.filter(recipient=outsider.user).exists())
        n = notes.get(recipient=self.team["gv"].user)
        self.assertEqual((n.notification_type, n.is_read), ("NEW_SUBMISSION", False))
        self.assertIn(self.ens[0].student.full_name, n.title)
        self.assertIn(self.a.title, n.title)
        self.assertIn(self.cls.class_name, n.message)

    def test_open_marks_read_but_submission_stays_ungraded(self):
        sub = self.submit()
        n = Notification.objects.get(recipient=self.team["gv"].user, submission=sub)
        self.client.login(username="gv", password=PWD)
        r = self.client.get(f"/learning/notifications/{n.pk}/")
        self.assertRedirects(r, f"/feedback/submissions/{sub.pk}/", fetch_redirect_response=False)
        n.refresh_from_db(); sub.refresh_from_db()
        self.assertTrue(n.is_read)
        self.assertEqual(sub.grading_label, "Chưa chấm")
        # thông báo của TA vẫn chưa xem (mỗi người một trạng thái)
        self.assertFalse(Notification.objects.get(recipient=self.team["ta"].user, submission=sub).is_read)

    def test_cannot_open_someone_elses_notification(self):
        sub = self.submit()
        n = Notification.objects.get(recipient=self.team["ta"].user, submission=sub)
        self.client.login(username="gv", password=PWD)
        self.assertEqual(self.client.get(f"/learning/notifications/{n.pk}/").status_code, 404)
        n.refresh_from_db()
        self.assertFalse(n.is_read)

    def test_grade_then_resubmit_goes_back_to_ungraded_with_new_notification(self):
        first = self.submit(1)
        fb = F.create_feedback(enrollment=self.ens[0], submission=first, performed_by=self.team["gv"].user,
                               content="Âm /θ/ còn yếu", score=6)
        F.approve_feedback(feedback=fb, performed_by=self.team["gv"].user)
        first.refresh_from_db()
        self.assertEqual(first.grading_label, "Đã chấm")
        L.mark_all_notifications_read(self.team["gv"].user)
        second = self.submit(2)
        first.refresh_from_db()
        self.assertEqual(first.submission_status, "REVIEWED")  # lượt cũ giữ nguyên kết quả chấm
        self.assertEqual((second.submission_status, second.is_final), ("SUBMITTED", True))
        newest = L.notifications_for(self.team["gv"].user).first()
        self.assertEqual((newest.submission_id, newest.notification_type, newest.is_read), (second.pk, "RESUBMISSION", False))
        self.assertEqual(L.unread_notification_count(self.team["gv"].user), 1)
        self.assertEqual(L.pending_review_count(self.team["gv"].user), 1)

    def test_bell_list_and_review_queue_order(self):
        older = self.submit(1)
        Submission.objects.filter(pk=older.pk).update(submitted_at=timezone.now() - timedelta(hours=2))
        other = L.submit(recipient=self.a.recipients.get(enrollment=self.ens[1]), performed_by=self.ens[1].student.user,
                         file_url="https://drive.google.com/file/d/hv2")
        self.client.login(username="gv", password=PWD)
        r = self.client.get("/learning/notifications/")
        self.assertContains(r, "notif-count")  # chuông có số chưa xem
        self.assertContains(r, "Chưa xem", count=None)
        body = r.content.decode()
        self.assertLess(body.index(self.ens[1].student.full_name), body.index(self.ens[0].student.full_name))
        queue = self.client.get("/feedback/").content.decode()
        self.assertIn("2 bài cần xử lý", queue)
        self.assertLess(queue.index(self.ens[1].student.full_name), queue.index(self.ens[0].student.full_name))
        self.assertEqual(other.grading_label, "Chưa chấm")

    def test_student_sees_full_history_and_can_always_resubmit(self):
        for i in range(1, 4):
            self.submit(i)
        self.client.login(username=self.hv.username, password=PWD)
        r = self.client.get(f"/hoc-vien/bai-tap/{self.r.pk}/")
        for i in range(1, 4):
            self.assertContains(r, f"ghi-am-{i}")
        self.assertTrue(r.context["can_submit"])


@override_settings(SUBMISSION_ALLOWED_URL_HOSTS=["drive.google.com"])
class GeneralNotificationTests(TestCase):
    """Thông báo chung: học viên (bài tập mới, đã chấm, trả lời tin nhắn), CSKH (tin nhắn, Facebook)."""

    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team, students=1)
        self.student = self.ens[0].student
        self.hv = self.student.user

    def test_student_gets_new_assignment_and_graded_notifications(self):
        a = make_assignment(self.team, self.cls)
        rec = a.recipients.get(enrollment=self.ens[0])
        n = Notification.objects.get(recipient=self.hv, notification_type="NEW_ASSIGNMENT")
        self.assertIn(a.title, n.title)
        self.assertEqual(n.target(), f"/hoc-vien/bai-tap/{rec.pk}/")
        sub = L.submit(recipient=rec, performed_by=self.hv, file_url="https://drive.google.com/file/d/x")
        fb = F.create_feedback(enrollment=self.ens[0], submission=sub, performed_by=self.team["gv"].user,
                               content="Tốt", score=8)
        F.approve_feedback(feedback=fb, performed_by=self.team["gv"].user)
        g = Notification.objects.get(recipient=self.hv, notification_type="SUBMISSION_GRADED")
        self.assertIn("8/10", g.message)
        self.client.login(username=self.hv.username, password=PWD)
        r = self.client.get("/hoc-vien/thong-bao/")
        self.assertContains(r, "đã được chấm")
        self.assertContains(r, "Bài tập mới")
        self.assertContains(r, "notif-count")  # chuông trên Cổng Học viên
        r = self.client.get(f"/learning/notifications/{g.pk}/")
        self.assertRedirects(r, f"/hoc-vien/bai-tap/{rec.pk}/", fetch_redirect_response=False)
        g.refresh_from_db()
        self.assertTrue(g.is_read)

    def test_cskh_gets_grouped_message_notification_and_student_gets_reply(self):
        from apps.care import services as C
        conv = C.student_open_conversation(student=self.student, conversation_type="SERVICE_SUPPORT",
                                           first_message="Cho em hỏi lịch học bù", performed_by=self.hv)
        C.send_message(conversation=conv, performed_by=self.hv, content="Em bận buổi 5 ạ")
        notes = Notification.objects.filter(recipient=self.team["cskh"].user, notification_type="NEW_MESSAGE")
        self.assertEqual(notes.count(), 1)  # gom các tin liên tiếp của cùng hội thoại
        self.assertIn(self.student.full_name, notes.get().title)
        self.assertEqual(notes.get().message, "Em bận buổi 5 ạ")
        self.assertFalse(Notification.objects.filter(recipient=self.team["gv"].user, notification_type="NEW_MESSAGE").exists())
        C.send_message(conversation=conv, performed_by=self.team["cskh"].user, content="Trung tâm đã xếp lịch bù")
        reply = Notification.objects.get(recipient=self.hv, notification_type="STAFF_REPLY")
        self.assertEqual(reply.target(), f"/hoc-vien/tin-nhan/{conv.pk}/")
        self.client.login(username="cskh", password=PWD)
        r = self.client.get("/learning/notifications/")
        self.assertContains(r, "Tin nhắn mới từ")
        self.assertNotContains(r, 'href="/learning/notifications/" class="side-link')  # không còn mục menu riêng

    def test_facebook_inbound_notifies_cskh(self):
        import json
        from apps.crm.services import ingest_webhook_payload
        payload = {"object": "page", "entry": [{"messaging": [{"sender": {"id": "PSID7"}, "recipient": {"id": "1"},
                   "timestamp": int(timezone.now().timestamp() * 1000), "message": {"mid": "m.7", "text": "Học phí bao nhiêu?"}}]}]}
        from unittest import mock
        with mock.patch("apps.crm.facebook_api.fetch_sender_name", return_value="Minh Anh"):
            ingest_webhook_payload(json.loads(json.dumps(payload)))
        n = Notification.objects.get(recipient=self.team["cskh"].user, notification_type="FACEBOOK_MESSAGE")
        self.assertIn("Minh Anh", n.title)
        self.assertEqual(n.message, "Học phí bao nhiêu?")

    def test_admin_has_no_bell(self):
        self.client.login(username="ql", password=PWD)
        r = self.client.get("/dashboard/")
        self.assertNotContains(r, "notif-dropdown")
