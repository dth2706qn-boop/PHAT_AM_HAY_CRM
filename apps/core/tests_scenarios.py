"""Kịch bản nghiệp vụ A–D chạy qua giao diện web (HTTP client, POST thật vào view, không gọi service trực tiếp).

A. Tư vấn & đánh giá đầu vào · B. Facebook nhận/gửi · C. Lớp – buổi – bài tập – chấm · D. Care (hội thoại → Ticket → đóng)
"""
import hashlib
import hmac
import json
import shutil
import tempfile
from datetime import timedelta
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.core.testing import PWD, make_course, make_student, make_team

MEDIA = tempfile.mkdtemp(prefix="pah-scn-")


def login(client, username):
    client.logout()
    assert client.login(username=username, password=PWD), username


@override_settings(MEDIA_ROOT=MEDIA, FACEBOOK_VERIFY_TOKEN="tok", FACEBOOK_APP_SECRET="sec",
                   FACEBOOK_PAGE_ID="123", FACEBOOK_PAGE_ACCESS_TOKEN="EAA")
class BusinessScenarioTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.team = make_team()
        self.course = make_course("Phát Âm Trung Cấp")

    def test_A_consulting_and_placement_assessment(self):
        from apps.crm.models import Lead, PlacementAssessment
        c = self.client
        login(c, "cskh")
        r = c.post("/crm/new/", {"full_name": "Khách A", "phone": "0911222333", "lead_source": "WEBSITE",
                                 "lead_status": "NEW", "assigned_to": self.team["cskh"].pk, "learning_need": "Sửa âm cuối"})
        lead = Lead.objects.get(phone="0911222333")
        self.assertRedirects(r, f"/crm/{lead.pk}/")
        c.post(f"/crm/{lead.pk}/", {"add_log": "1", "log-interaction_type": "CONSULTATION", "log-channel": "PHONE",
                                    "log-content": "Tư vấn lộ trình"})
        lead.refresh_from_db()
        self.assertEqual(lead.lead_status, "CONSULTING")
        audio = SimpleUploadedFile("doc.m4a", b"fake-audio", content_type="audio/mp4")
        r = c.post(f"/crm/{lead.pk}/assessments/new/", {"assigned_teacher": self.team["gv"].pk,
                                                        "request_note": "Đánh giá âm cuối", "audio_file": audio})
        a = PlacementAssessment.objects.get(lead=lead)
        self.assertRedirects(r, f"/crm/assessments/{a.pk}/")
        login(c, "gv")
        self.assertEqual(c.get("/crm/assessments/").context["page_obj"].paginator.count, 1)
        c.post(f"/crm/assessments/{a.pk}/", {"accept": "1"})
        audio_resp = c.get(f"/crm/assessments/{a.pk}/file/audio/")
        self.assertEqual(audio_resp.status_code, 200)  # Giáo viên nghe được file ghi âm
        c.post(f"/crm/assessments/{a.pk}/", {"save_result": "send", "rs-pronunciation_score": "6.5",
                                             "rs-english_score": "6", "rs-recommended_level": "A2–B1",
                                             "rs-recommended_course": self.course.pk, "rs-teacher_comment": "Học Trung cấp"})
        a.refresh_from_db()
        self.assertEqual(a.assessment_status, "COMPLETED")
        login(c, "cskh")
        r = c.get(f"/crm/{lead.pk}/")
        self.assertContains(r, "Đề xuất")  # CSKH thấy kết quả và khóa học đề xuất để tư vấn tiếp
        self.assertContains(r, "Phát Âm Trung Cấp")

    def test_B_facebook_receive_and_reply(self):
        from apps.crm import facebook_api
        from apps.crm.models import FacebookInboundMessage, FacebookOutboundMessage
        c = self.client
        payload = {"object": "page", "entry": [{"messaging": [{"sender": {"id": "PSID9"}, "recipient": {"id": "123"},
                   "timestamp": int(timezone.now().timestamp() * 1000), "message": {"mid": "m.9", "text": "Lịch học tối?"}}]}]}
        body = json.dumps(payload).encode()
        sig = "sha256=" + hmac.new(b"sec", body, hashlib.sha256).hexdigest()
        self.assertEqual(c.post("/crm/facebook/webhook/", body, content_type="application/json",
                                HTTP_X_HUB_SIGNATURE_256=sig).status_code, 200)
        msg = FacebookInboundMessage.objects.get()
        self.assertEqual((msg.verification_status, msg.inquiry_type), ("UNVERIFIED", "SCHEDULE"))
        login(c, "cskh")
        c.post(f"/crm/facebook/{msg.pk}/", {"new_lead": "1", "nl-full_name": "Khách FB", "nl-phone": "0933444555"})
        msg.refresh_from_db()
        self.assertIsNotNone(msg.linked_lead_id)
        with mock.patch.object(facebook_api, "send_text", return_value="m.out.9"):
            r = c.post(f"/crm/facebook/{msg.pk}/", {"send_reply": "1", "text": "Lớp tối thứ 3, 5 bạn nhé"})
        self.assertEqual(r.status_code, 302)
        out = FacebookOutboundMessage.objects.get()
        self.assertEqual((out.send_status, out.external_message_id, out.linked_lead_id), ("SENT", "m.out.9", msg.linked_lead_id))
        r = c.get(f"/crm/facebook/{msg.pk}/")
        self.assertContains(r, "Lớp tối thứ 3, 5 bạn nhé")
        self.assertContains(r, "Lịch học tối?")

    def test_C_class_session_assignment_grading(self):
        from apps.feedback.models import Feedback
        from apps.learning.models import Assignment, AssignmentRecipient
        from apps.training import services as t
        from apps.training.models import Class, Lesson, Session
        c = self.client
        self.course.duration = 2
        self.course.save()
        lesson = Lesson.objects.create(course=self.course, lesson_number=1, title="Âm cuối /t/ /d/", content="Luyện âm cuối")
        Lesson.objects.create(course=self.course, lesson_number=2, title="Nối âm", content="Luyện nối âm")
        login(c, "ql")
        today = timezone.localdate()
        # Quản lý chỉ chọn khóa, ngày bắt đầu, thứ học, giờ học → hệ thống tự sinh 2 buổi theo chương trình.
        r = c.post("/training/new/", {"course": self.course.pk, "class_name": "TC-01", "start_date": today,
                                      "schedule_days": ["2", "3", "4", "5", "6", "7", "8"],
                                      "class_start_time": "19:00", "class_end_time": "20:30",
                                      "meeting_link": "https://meet.google.com/tc-01-chung",
                                      "min_capacity": 5, "max_capacity": 10})
        self.assertEqual(r.status_code, 302)
        cls = Class.objects.get(class_name="TC-01")
        self.assertEqual(list(cls.sessions.order_by("session_number").values_list("session_number", "lesson__lesson_number")),
                         [(1, 1), (2, 2)])
        c.post(f"/training/{cls.pk}/", {"assign_staff": "1", "st-staff": self.team["gv"].pk, "st-assignment_role": "TEACHER"})
        c.post(f"/training/{cls.pk}/", {"assign_staff": "1", "st-staff": self.team["ta"].pk, "st-assignment_role": "TEACHING_ASSISTANT"})
        session = Session.objects.get(class_obj=cls, session_number=1)
        login(c, "cskh")  # CSKH đặt link riêng cho buổi 1; buổi 2 dùng link chung
        c.post(f"/training/{cls.pk}/", {"set_session_link": "1", "session_id": session.pk,
                                        "meeting_link": "https://meet.google.com/tc-01-b1"})
        session.refresh_from_db()
        self.assertEqual(session.join_link, "https://meet.google.com/tc-01-b1")
        self.assertEqual(Session.objects.get(class_obj=cls, session_number=2).join_link, "https://meet.google.com/tc-01-chung")
        login(c, "gv")
        students = []
        for i in range(5):
            s = make_student(f"HV C{i}", f"09550000{i:02d}", with_user=f"hvc{i}")
            from apps.core.testing import confirmed_enrollment
            e = confirmed_enrollment(s, self.course, self.team)
            t.place_in_class(enrollment=e, class_obj=cls, performed_by=self.team["cskh"].user)
            students.append(s)
        t.open_class(class_obj=cls, performed_by=self.team["admin"].user)
        r = c.post("/learning/new/", {"class_obj": cls.pk, "session": session.pk, "lesson": lesson.pk,
                                      "title": "Shadowing âm cuối", "description": "Shadowing 5 câu",
                                      "due_at": (timezone.localtime() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")})
        a = Assignment.objects.get(title="Shadowing âm cuối")
        self.assertEqual(a.session_id, session.pk)
        c.post(f"/learning/{a.pk}/", {"publish": "1"})
        rec = AssignmentRecipient.objects.get(assignment=a, enrollment__student=students[0])
        login(c, "hvc0")
        r = c.get(f"/hoc-vien/lop-hoc/{cls.pk}/")
        self.assertContains(r, "https://meet.google.com/tc-01-b1")  # link riêng của buổi 1
        self.assertContains(r, "https://meet.google.com/tc-01-chung")  # buổi 2 dùng link chung
        self.assertContains(r, "Shadowing âm cuối")
        r = c.get(f"/hoc-vien/bai-tap/{rec.pk}/")
        self.assertContains(r, "Video hướng dẫn bài tập Shadowing")
        c.post(f"/hoc-vien/bai-tap/{rec.pk}/", {"file_url": "https://drive.google.com/file/d/abc/view"})
        sub = rec.submissions.get()
        login(c, "gv")
        c.post(f"/feedback/submissions/{sub.pk}/", {"save_feedback": "approve", "fb-score": "8.5", "fb-content": "Tốt"})
        fb = Feedback.objects.get(submission=sub)
        self.assertEqual((fb.feedback_status, str(fb.score)), ("APPROVED", "8.5"))
        login(c, "hvc0")
        r = c.get(f"/hoc-vien/bai-tap/{rec.pk}/")
        self.assertContains(r, "8,5/10")  # định dạng số tiếng Việt
        self.assertContains(r, "Đúng hạn")

    def test_D_care_conversation_to_closed_ticket(self):
        from apps.care.models import CareTicket
        c = self.client
        s = make_student("HV D", "0966000111", with_user="hvd")
        login(c, "hvd")
        c.post("/hoc-vien/tin-nhan/", {"first_message": "Em cần xin hóa đơn học phí"})
        conv = s.conversations.get()
        login(c, "cskh")
        r = c.get("/care/conversations/")
        self.assertContains(r, "1 tin mới")
        c.post(f"/care/conversations/{conv.pk}/", {"content": "Trung tâm đã nhận, sẽ gửi trong 2 ngày"})
        due = (timezone.localtime() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
        c.post(f"/care/tickets/new/?student={s.pk}&conversation={conv.pk}", {
            "student": s.pk, "conversation_id": conv.pk, "ticket_category": "TUITION", "title": "Xuất hóa đơn",
            "description": "Học viên cần hóa đơn", "priority": "MEDIUM", "due_at": due})
        t = CareTicket.objects.get()
        self.assertIsNotNone(t.due_at)
        c.post(f"/care/tickets/{t.pk}/", {"assign": "1", "as-assignee": self.team["cskh"].pk, "as-note": "Tự xử lý"})
        for st, note in (("RESOLVED", "Đã gửi hóa đơn"), ("CLOSED", "")):
            t.refresh_from_db()
            if t.ticket_status == "NEW":
                c.post(f"/care/tickets/{t.pk}/", {"new_status": "IN_PROGRESS"})
            c.post(f"/care/tickets/{t.pk}/", {"new_status": st, "note": note})
        t.refresh_from_db()
        self.assertEqual(t.ticket_status, "CLOSED")
        self.assertGreaterEqual(t.history.count(), 3)
