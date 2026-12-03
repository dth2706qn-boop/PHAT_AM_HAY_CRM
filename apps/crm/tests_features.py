"""Kiểm thử các chức năng bổ sung 11/2026: đánh giá đầu vào, Facebook Graph API (nhận/gửi), sửa nhật ký tư vấn."""
import hashlib
import hmac
import json
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.core.testing import PWD, make_staff, make_student, make_team

from . import facebook_api, services
from .models import (ConsultationLog, ConsultationLogRevision, FacebookInboundMessage, FacebookOutboundMessage,
                     FacebookWebhookEvent, Lead, PlacementAssessment)

MEDIA = tempfile.mkdtemp(prefix="pah-test-media-")


@override_settings(MEDIA_ROOT=MEDIA)
class PlacementAssessmentTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.team = make_team()
        self.gv2 = make_staff("gv2", "TEACHER", "TEACHER")
        self.C, self.T = self.team["cskh"].user, self.team["gv"].user
        self.lead = services.save_lead(lead=Lead(full_name="Khách ĐG", phone="0909000111", lead_source="WEBSITE"),
                                       performed_by=self.C)

    def _create(self, **extra):
        if not extra.get("audio_file") and "audio_url" not in extra:
            extra["audio_url"] = "https://example.com/assessment.mp3"
        return services.create_assessment(lead=self.lead, performed_by=self.C, assigned_teacher=self.team["gv"],
                                          request_note="Đánh giá âm cuối", **extra)

    def test_full_flow_cskh_to_teacher_and_back(self):
        audio = SimpleUploadedFile("ghi-am.mp3", b"ID3fakeaudio", content_type="audio/mpeg")
        a = self._create(audio_file=audio)
        self.lead.refresh_from_db()
        self.assertEqual((a.assessment_status, self.lead.lead_status), ("PENDING", "CONSULTING"))
        services.accept_assessment(assessment=a, performed_by=self.T)
        services.start_assessment(assessment=a, performed_by=self.T)
        with self.assertRaises(ValidationError):  # thiếu thông tin bắt buộc khi gửi
            services.save_assessment_result(assessment=a, performed_by=self.T, send=True, teacher_comment="x")
        a = services.save_assessment_result(assessment=a, performed_by=self.T, send=True,
                                            pronunciation_score=Decimal("7.5"), english_score=Decimal("6"),
                                            recommended_level="A2 – B1", teacher_comment="Đề xuất Trung cấp")
        self.assertEqual(a.assessment_status, "COMPLETED")
        self.assertIsNotNone(a.result_sent_at)
        self.assertEqual(a.evaluated_by, self.team["gv"])
        self.lead.refresh_from_db()
        self.assertIn("Phát âm 7.5/10", self.lead.initial_assessment)
        self.assertTrue(self.lead.consultation_logs.filter(interaction_type="PLACEMENT_TEST").exists())
        self.assertEqual(list(a.history.values_list("action", flat=True)),
                         ["CREATED", "ACCEPTED", "STARTED", "RESULT_SENT"])
        # Đã hoàn tất: Giáo viên không tự sửa; Quản lý mở lại có lưu kết quả cũ.
        with self.assertRaises(ValidationError):
            services.save_assessment_result(assessment=a, performed_by=self.T, teacher_comment="sửa")
        with self.assertRaises(PermissionDenied):
            services.reopen_assessment(assessment=a, performed_by=self.T, reason="x")
        services.reopen_assessment(assessment=a, performed_by=self.team["admin"].user, reason="Bổ sung nhận xét")
        h = a.history.get(action="REOPENED")
        self.assertEqual(h.snapshot["pronunciation_score"], "7.5")

    def test_only_assigned_teacher_can_process_and_view(self):
        a = self._create()
        with self.assertRaises(PermissionDenied):
            services.accept_assessment(assessment=a, performed_by=self.gv2.user)
        self.assertFalse(services.can_view_assessment(self.gv2.user, a))
        self.assertFalse(services.can_view_assessment(self.team["ta"].user, a))
        self.assertTrue(services.can_view_assessment(self.team["admin"].user, a))
        # Kiểm tra qua URL trực tiếp và POST trực tiếp
        self.client.login(username="gv2", password=PWD)
        self.assertEqual(self.client.get(f"/crm/assessments/{a.pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"/crm/assessments/{a.pk}/", {"accept": "1"}).status_code, 404)
        self.assertEqual(self.client.get(f"/crm/{self.lead.pk}/").status_code, 403)
        self.client.login(username="gv", password=PWD)
        self.assertEqual(self.client.get(f"/crm/assessments/{a.pk}/").status_code, 200)
        self.assertEqual(self.client.get(f"/crm/{self.lead.pk}/").status_code, 200)
        self.assertEqual(self.client.get("/crm/").status_code, 302)  # GV được chuyển sang danh sách yêu cầu

    def test_reassign_moves_access_and_student_has_no_access(self):
        a = self._create()
        services.reassign_assessment(assessment=a, performed_by=self.C, teacher=self.gv2)
        self.assertFalse(services.can_view_assessment(self.T, a))
        self.assertTrue(services.can_view_assessment(self.gv2.user, a))
        student = make_student("HV", "0911000999", with_user="hvx")
        self.client.login(username="hvx", password=PWD)
        self.assertEqual(self.client.get("/crm/assessments/").status_code, 403)
        self.assertEqual(student.user.username, "hvx")

    def test_upload_validation_and_protected_download(self):
        bad = SimpleUploadedFile("virus.exe", b"MZ", content_type="application/octet-stream")
        with self.assertRaises(ValidationError):
            self._create(audio_file=bad)
        a = self._create(attachment_file=SimpleUploadedFile("bai-lam.pdf", b"%PDF-1.4", content_type="application/pdf"))
        self.client.login(username="cskh", password=PWD)
        r = self.client.get(f"/crm/assessments/{a.pk}/file/attachment/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.client.login(username="gv2", password=PWD)
        self.assertEqual(self.client.get(f"/crm/assessments/{a.pk}/file/attachment/").status_code, 404)

    def test_cancel_requires_reason_and_blocks_duplicate_open_request(self):
        a = self._create()
        with self.assertRaises(ValidationError):
            self._create()
        with self.assertRaises(ValidationError):
            services.cancel_assessment(assessment=a, performed_by=self.C, reason="")
        services.cancel_assessment(assessment=a, performed_by=self.C, reason="Khách đổi ý")
        a.refresh_from_db()
        self.assertEqual(a.assessment_status, "CANCELLED")
        self._create()  # sau khi hủy có thể gửi yêu cầu mới


class ConsultationEditTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.C = self.team["cskh"].user
        self.lead = services.save_lead(lead=Lead(full_name="Khách", phone="0909111222", lead_source="PHONE"),
                                       performed_by=self.C)
        self.log = services.log_consultation(lead=self.lead, performed_by=self.C, interaction_type="CONSULTATION",
                                             channel="PHONE", content="Tư vấn lần 1", result="Hẹn gọi lại")

    def test_edit_keeps_revision_history(self):
        services.edit_consultation_log(log=self.log, performed_by=self.C, content="Tư vấn lần 1 (bổ sung)",
                                       result="Đã chốt lịch kiểm tra", edit_reason="Bổ sung kết quả")
        self.log.refresh_from_db()
        rev = ConsultationLogRevision.objects.get()
        self.assertEqual((rev.old_content, rev.new_content), ("Tư vấn lần 1", "Tư vấn lần 1 (bổ sung)"))
        self.assertEqual(self.log.updated_by, self.team["cskh"])
        self.assertIsNotNone(self.log.updated_at)

    def test_cannot_edit_payment_proof_or_by_teacher(self):
        services.confirm_registration(lead=self.lead, performed_by=self.C, payment_confirmed=True, channel="ZALO", note="CK")
        proof = ConsultationLog.objects.get(interaction_type="REGISTRATION_CONFIRMED")
        with self.assertRaises(ValidationError):
            services.edit_consultation_log(log=proof, performed_by=self.C, content="sửa")
        with self.assertRaises(PermissionDenied):
            services.edit_consultation_log(log=self.log, performed_by=self.team["gv"].user, content="sửa")
        self.client.login(username="gv", password=PWD)
        self.assertEqual(self.client.get(f"/crm/consultations/{self.log.pk}/edit/").status_code, 403)


def _signed_post(client, payload, secret="sec"):
    body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post("/crm/facebook/webhook/", body, content_type="application/json", HTTP_X_HUB_SIGNATURE_256=sig)


def _msg_event(psid, mid, text=None, ts=None, attachments=None):
    message = {"mid": mid}
    if text is not None:
        message["text"] = text
    if attachments:
        message["attachments"] = attachments
    return {"sender": {"id": psid}, "recipient": {"id": "PAGE"},
            "timestamp": ts or int(timezone.now().timestamp() * 1000), "message": message}


FB = dict(FACEBOOK_VERIFY_TOKEN="tok", FACEBOOK_APP_SECRET="sec", FACEBOOK_PAGE_ID="123",
          FACEBOOK_PAGE_ACCESS_TOKEN="EAAtoken", FACEBOOK_ALLOW_HUMAN_AGENT_TAG=False)


@override_settings(**FB)
class FacebookIntegrationTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.C = self.team["cskh"].user

    def test_resent_webhook_is_not_stored_twice(self):
        payload = {"object": "page", "entry": [{"messaging": [_msg_event("P1", "mid.1", "Học phí khóa nền tảng?")]}]}
        self.assertEqual(_signed_post(self.client, payload).status_code, 200)
        self.assertEqual(_signed_post(self.client, payload).status_code, 200)
        self.assertEqual(FacebookInboundMessage.objects.count(), 1)
        ev = FacebookWebhookEvent.objects.get()
        self.assertEqual((ev.delivery_count, ev.process_status), (2, "PROCESSED"))
        self.assertEqual(FacebookInboundMessage.objects.get().inquiry_type, "TUITION")

    def test_many_messages_and_image_attachment(self):
        events = [_msg_event("P2", f"mid.{i}", f"tin {i}") for i in range(3)]
        events.append(_msg_event("P2", "mid.img", attachments=[{"type": "image", "payload": {"url": "https://cdn.fb/x.jpg"}}]))
        services.ingest_webhook_payload({"object": "page", "entry": [{"messaging": events}]})
        self.assertEqual(FacebookInboundMessage.objects.filter(sender_id="P2").count(), 4)
        img = FacebookInboundMessage.objects.get(external_message_id="mid.img")
        self.assertEqual((img.attachment_type, img.attachment_url, img.content), ("image", "https://cdn.fb/x.jpg", None))

    def test_send_reply_success_records_message_id_and_receipts(self):
        services.ingest_webhook_payload({"object": "page", "entry": [{"messaging": [_msg_event("P3", "mid.a", "Chào")]}]})
        with mock.patch.object(facebook_api, "send_text", return_value="m_out_1") as send:
            out = services.send_facebook_reply(psid="P3", text="Chào bạn!", performed_by=self.C)
        send.assert_called_once_with("P3", "Chào bạn!", tag=None)
        self.assertEqual((out.send_status, out.external_message_id, out.messaging_type), ("SENT", "m_out_1", "RESPONSE"))
        self.assertIsNotNone(FacebookInboundMessage.objects.get(external_message_id="mid.a").acknowledged_at)
        # Echo của chính tin CRM gửi không tạo bản ghi trùng; delivery/read cập nhật trạng thái nhận.
        ts = int(timezone.now().timestamp() * 1000) + 5000
        services.ingest_webhook_payload({"object": "page", "entry": [{"messaging": [
            {"sender": {"id": "PAGE"}, "recipient": {"id": "P3"}, "timestamp": ts, "message": {"mid": "m_out_1", "text": "Chào bạn!", "is_echo": True}},
            {"sender": {"id": "P3"}, "recipient": {"id": "PAGE"}, "timestamp": ts, "delivery": {"mids": ["m_out_1"], "watermark": ts}},
            {"sender": {"id": "P3"}, "recipient": {"id": "PAGE"}, "timestamp": ts + 1, "read": {"watermark": ts + 1}},
        ]}]})
        out.refresh_from_db()
        self.assertEqual(FacebookOutboundMessage.objects.count(), 1)
        self.assertEqual(out.delivery_status, "READ")

    def test_failed_api_is_not_marked_sent(self):
        services.ingest_webhook_payload({"object": "page", "entry": [{"messaging": [_msg_event("P4", "mid.b", "Hi")]}]})
        err = facebook_api.GraphAPIError("Invalid OAuth access token.", code=190)
        with mock.patch.object(facebook_api, "send_text", side_effect=err):
            out = services.send_facebook_reply(psid="P4", text="Xin chào", performed_by=self.C)
        self.assertEqual((out.send_status, out.error_code, out.external_message_id), ("FAILED", "190", None))
        self.assertIn("Page Access Token", out.error_message)

    def test_outside_24h_window_is_blocked_without_api_call(self):
        old = int((timezone.now() - timedelta(hours=30)).timestamp() * 1000)
        services.ingest_webhook_payload({"object": "page", "entry": [{"messaging": [_msg_event("P5", "mid.c", "Hi", ts=old)]}]})
        with mock.patch.object(facebook_api, "send_text") as send:
            out = services.send_facebook_reply(psid="P5", text="Trả lời muộn", performed_by=self.C)
        send.assert_not_called()
        self.assertEqual(out.send_status, "BLOCKED")

    @override_settings(FACEBOOK_PAGE_ACCESS_TOKEN="")
    def test_missing_token_reports_not_configured(self):
        services.ingest_webhook_payload({"object": "page", "entry": [{"messaging": [_msg_event("P6", "mid.d", "Hi")]}]})
        with self.assertRaises(ValidationError):
            services.send_facebook_reply(psid="P6", text="x", performed_by=self.C)
        self.assertFalse(FacebookOutboundMessage.objects.exists())
        status = facebook_api.config_status()
        self.assertFalse(status["can_send"])
        self.assertIn("FACEBOOK_PAGE_ACCESS_TOKEN", status["missing_send"])

    def test_demo_thread_and_non_cskh_cannot_send(self):
        FacebookInboundMessage.objects.create(external_message_id="demo.x", sender_id="DEMO", content="x", is_demo=True)
        with self.assertRaises(ValidationError):
            services.send_facebook_reply(psid="DEMO", text="x", performed_by=self.C)
        services.ingest_webhook_payload({"object": "page", "entry": [{"messaging": [_msg_event("P7", "mid.e", "Hi")]}]})
        with self.assertRaises(PermissionDenied):
            services.send_facebook_reply(psid="P7", text="x", performed_by=self.team["gv"].user)

    def test_linked_lead_opens_profile_and_unlinked_is_unverified(self):
        services.ingest_webhook_payload({"object": "page", "entry": [{"messaging": [_msg_event("P8", "mid.f", "Tư vấn giúp mình")]}]})
        msg = FacebookInboundMessage.objects.get(external_message_id="mid.f")
        self.assertEqual(msg.verification_status, "UNVERIFIED")
        services.link_message_to_lead(message=msg, performed_by=self.C,
                                      new_lead_data={"full_name": "Khách FB", "phone": "0909333444", "email": None})
        msg.refresh_from_db()
        self.client.login(username="cskh", password=PWD)
        r = self.client.get(f"/crm/facebook/{msg.pk}/")
        self.assertContains(r, f"/crm/{msg.linked_lead_id}/")
        # Tin sau đó của cùng PSID tự kế thừa Lead, không tạo Lead trùng
        services.ingest_webhook_payload({"object": "page", "entry": [{"messaging": [_msg_event("P8", "mid.g", "Cho mình hỏi thêm")]}]})
        self.assertEqual(FacebookInboundMessage.objects.get(external_message_id="mid.g").linked_lead_id, msg.linked_lead_id)
        self.assertEqual(Lead.objects.filter(phone="0909333444").count(), 1)

    def test_graph_error_mapping(self):
        e = facebook_api.GraphAPIError("(#10) outside window", code=10, subcode=2018278)
        self.assertEqual(e.error_key, "2018278")
        self.assertIn("24 giờ", e.user_message)
        self.assertIn("pages_messaging", facebook_api.GraphAPIError("perm", code=200).user_message)


@override_settings(**FB)
class FacebookDiagnosticsTests(TestCase):
    """Lỗi cấu hình thực tế: App Secret lệch App, User token thay Page token, sai Page ID."""

    def test_appsecret_proof_and_missing_permission_hints(self):
        e = facebook_api.GraphAPIError("Invalid appsecret_proof provided in the API argument", code=100)
        self.assertIn("FACEBOOK_APP_SECRET không khớp", e.user_message)
        e = facebook_api.GraphAPIError("(#100) Object does not exist, cannot be loaded due to missing permission", code=100)
        self.assertIn("Page Access Token", e.user_message)

    def test_check_connection_detects_user_token_and_wrong_page_id(self):
        def user_token(method, path, **kw):
            return {"id": "999", "name": "Diễm"} if path == "me" else {"data": [{"id": "123", "name": "Phát Âm Hay"}]}
        with mock.patch.object(facebook_api, "graph_request", side_effect=user_token):
            with self.assertRaisesMessage(facebook_api.ConnectionMismatch, "User Access Token"):
                facebook_api.check_connection()

        def other_page(method, path, **kw):
            if path == "me":
                return {"id": "555", "name": "Trang khác"}
            raise facebook_api.GraphAPIError("not a user", code=100)
        with mock.patch.object(facebook_api, "graph_request", side_effect=other_page):
            with self.assertRaisesMessage(facebook_api.ConnectionMismatch, "FACEBOOK_PAGE_ID=555"):
                facebook_api.check_connection()
        with mock.patch.object(facebook_api, "graph_request", return_value={"id": "123", "name": "Phát Âm Hay"}):
            self.assertEqual(facebook_api.check_connection()["name"], "Phát Âm Hay")

    def test_send_uses_page_of_token(self):
        with mock.patch.object(facebook_api, "graph_request", return_value={"message_id": "m1"}) as g:
            self.assertEqual(facebook_api.send_text("PSID", "hi"), "m1")
        self.assertEqual(g.call_args.args[:2], ("POST", "me/messages"))

    def test_dotenv_loader_reads_quoted_values_without_overriding(self):
        import os
        import tempfile
        from pathlib import Path
        from config.settings import _load_dotenv
        with tempfile.TemporaryDirectory() as d:
            env = Path(d) / ".env"
            env.write_text('PAH_T1="abc def"\nexport PAH_T2=xyz  # ghi chú\n# PAH_T3=no\nPAH_T4=keep\n', encoding="utf-8")
            os.environ["PAH_T4"] = "from-terminal"
            _load_dotenv(env)
            self.assertEqual((os.environ["PAH_T1"], os.environ["PAH_T2"], os.environ["PAH_T4"]),
                             ("abc def", "xyz", "from-terminal"))
            self.assertNotIn("PAH_T3", os.environ)
            for k in ("PAH_T1", "PAH_T2", "PAH_T4"):
                os.environ.pop(k, None)
