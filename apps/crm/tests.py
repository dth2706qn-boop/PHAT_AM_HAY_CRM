import hashlib
import hmac
import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from apps.core.testing import make_course, make_student, make_team
from apps.training.models import Enrollment

from . import services
from .models import FacebookInboundMessage, Lead, normalize_phone


class LeadFlowTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.C = self.team["cskh"].user
        self.course = make_course()
        self.lead = services.save_lead(lead=Lead(full_name="Khách A", phone="0901 234 567", lead_source="FACEBOOK"), performed_by=self.C)

    def test_phone_normalized_duplicate_warning(self):
        self.assertEqual(normalize_phone("+84 901-234-567"), "0901234567")
        leads, _ = services.find_duplicates("+84901234567")
        self.assertEqual(leads, [self.lead])

    def test_log_moves_new_to_consulting(self):
        services.log_consultation(lead=self.lead, performed_by=self.C, interaction_type="CONSULTATION", channel="PHONE", content="Tư vấn")
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.lead_status, "CONSULTING")

    def test_cannot_set_registered_by_hand(self):
        self.lead.lead_status = "REGISTERED"
        with self.assertRaises(ValidationError):
            services.save_lead(lead=self.lead, performed_by=self.C)

    def test_registered_requires_payment_confirmation(self):
        with self.assertRaises(ValidationError):
            services.confirm_registration(lead=self.lead, performed_by=self.C, payment_confirmed=False, channel="PHONE", note="x")

    def test_convert_requires_registered(self):
        with self.assertRaises(ValidationError):
            services.convert_lead(lead=self.lead, course=self.course, performed_by=self.C)

    def test_full_conversion_creates_student_and_waitlisted_paid_enrollment(self):
        services.confirm_registration(lead=self.lead, performed_by=self.C, payment_confirmed=True, channel="ZALO", note="CK 3.9tr")
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.lead_status, "REGISTERED")
        student, e = services.convert_lead(lead=self.lead, course=self.course, performed_by=self.C)
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.lead_status, "CONVERTED")
        self.assertEqual(student.converted_from_lead, self.lead)
        self.assertEqual((e.enrollment_status, e.payment_status, e.class_obj), ("WAITLISTED", "PAID", None))
        self.assertEqual(e.confirmed_by, self.team["cskh"])
        self.assertEqual(e.tuition_fee, self.course.tuition_fee)
        with self.assertRaises(ValidationError):
            services.convert_lead(lead=self.lead, course=self.course, performed_by=self.C)

    def test_conversion_rolls_back_on_error(self):
        services.confirm_registration(lead=self.lead, performed_by=self.C, payment_confirmed=True, channel="ZALO", note="x")
        self.course.course_status = "INACTIVE"
        self.course.save()
        with self.assertRaises(ValidationError):
            services.convert_lead(lead=self.lead, course=self.course, performed_by=self.C)
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.lead_status, "REGISTERED")
        self.assertFalse(Enrollment.objects.exists())

    def test_link_existing_student_does_not_set_converted_from(self):
        existing = make_student(phone="0901234567")
        services.confirm_registration(lead=self.lead, performed_by=self.C, payment_confirmed=True, channel="ZALO", note="x")
        s, _ = services.convert_lead(lead=self.lead, course=self.course, performed_by=self.C, existing_student=existing)
        self.assertEqual(s.pk, existing.pk)
        self.assertIsNone(s.converted_from_lead)

    def test_teacher_records_assessment_but_cannot_convert(self):
        T = self.team["gv"].user
        services.record_initial_assessment(lead=self.lead, assessment="Âm cuối yếu", performed_by=T)
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.initial_assessment, "Âm cuối yếu")
        with self.assertRaises(PermissionDenied):
            services.confirm_registration(lead=self.lead, performed_by=T, payment_confirmed=True, channel="PHONE", note="x")

    def test_one_lead_max_one_student(self):
        from apps.students.models import Student
        Student.objects.create(full_name="x", phone="1", converted_from_lead=self.lead)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Student.objects.create(full_name="y", phone="2", converted_from_lead=self.lead)


PAYLOAD = {"object": "page", "entry": [{"messaging": [
    {"sender": {"id": "PSID1"}, "timestamp": 1760000000000, "message": {"mid": "m1", "text": "Học phí bao nhiêu?"}},
    {"sender": {"id": "PAGE"}, "timestamp": 1760000000000, "message": {"mid": "m2", "text": "echo", "is_echo": True}},
]}]}


@override_settings(FACEBOOK_VERIFY_TOKEN="tok", FACEBOOK_APP_SECRET="sec")
class FacebookTests(TestCase):
    def setUp(self):
        self.team = make_team()

    def _post(self, payload, secret="sec"):
        body = json.dumps(payload).encode()
        sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        return self.client.post("/crm/facebook/webhook/", body, content_type="application/json", HTTP_X_HUB_SIGNATURE_256=sig)

    def test_verify_handshake(self):
        r = self.client.get("/crm/facebook/webhook/", {"hub.mode": "subscribe", "hub.verify_token": "tok", "hub.challenge": "123"})
        self.assertEqual(r.content, b"123")
        self.assertEqual(self.client.get("/crm/facebook/webhook/", {"hub.mode": "subscribe", "hub.verify_token": "x"}).status_code, 403)

    def test_inbound_stored_once_echo_ignored_bad_signature_rejected(self):
        self.assertEqual(self._post(PAYLOAD).status_code, 200)
        self._post(PAYLOAD)  # gửi lại – không trùng (DB-15)
        self.assertEqual(FacebookInboundMessage.objects.count(), 1)
        m = FacebookInboundMessage.objects.get()
        self.assertEqual(m.verification_status, "UNVERIFIED")
        self.assertEqual(self._post(PAYLOAD, secret="wrong").status_code, 403)

    def test_cannot_link_both_lead_and_student(self):
        services.ingest_webhook_payload(PAYLOAD)
        m = FacebookInboundMessage.objects.get()
        m.linked_lead = Lead.objects.create(full_name="a", phone="1", lead_source="FACEBOOK")
        m.linked_student = make_student()
        with self.assertRaises(IntegrityError), transaction.atomic():
            FacebookInboundMessage.objects.filter(pk=m.pk).update(linked_lead=m.linked_lead, linked_student=m.linked_student, verification_status="LEAD")

    def test_new_lead_needs_phone_not_just_facebook_name(self):
        services.ingest_webhook_payload(PAYLOAD)
        m = FacebookInboundMessage.objects.get()
        with self.assertRaises(ValidationError):
            services.link_message_to_lead(message=m, performed_by=self.team["cskh"].user, new_lead_data={"full_name": "FB name"})
        services.link_message_to_lead(message=m, performed_by=self.team["cskh"].user, new_lead_data={"full_name": "Chị B", "phone": "0909"})
        m.refresh_from_db()
        self.assertEqual((m.verification_status, m.linked_lead.lead_source), ("LEAD", "FACEBOOK"))

    def test_student_link_conversation_must_match(self):
        from apps.care.services import open_conversation
        services.ingest_webhook_payload(PAYLOAD)
        m = FacebookInboundMessage.objects.get()
        s1, s2 = make_student(), make_student("B", "0911000002")
        conv = open_conversation(student=s2, conversation_type="SERVICE_SUPPORT", subject="x", performed_by=self.team["cskh"].user)
        with self.assertRaises(ValidationError):
            services.link_message_to_student(message=m, student=s1, conversation=conv, performed_by=self.team["cskh"].user)

    def test_messages_from_same_psid_are_one_inbox_thread_and_share_identity(self):
        payload = {
            "object": "page",
            "entry": [{"messaging": [
                {"sender": {"id": "PSID-ONE"}, "timestamp": 1730000000000,
                 "message": {"mid": "mid-one", "text": "Tin nhắn đầu"}},
                {"sender": {"id": "PSID-ONE"}, "timestamp": 1730000001000,
                 "message": {"mid": "mid-two", "text": "Tin nhắn tiếp theo"}},
            ]}],
        }
        self.assertEqual(services.ingest_webhook_payload(payload), 2)
        self.client.force_login(self.team["cskh"].user)
        response = self.client.get("/crm/facebook/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["object_list"].count(), 1)
        older = FacebookInboundMessage.objects.get(external_message_id="mid-one")
        lead = Lead.objects.create(full_name="Khách Facebook", phone="0909000001", lead_source="FACEBOOK")
        services.link_message_to_lead(message=older, performed_by=self.team["cskh"].user, lead=lead)
        self.assertEqual(FacebookInboundMessage.objects.filter(sender_id="PSID-ONE", linked_lead=lead).count(), 2)
        self.assertFalse(FacebookInboundMessage.objects.filter(sender_id="PSID-ONE", verification_status="UNVERIFIED").exists())

    def test_student_verification_is_propagated_to_all_messages_from_psid(self):
        payload = {
            "object": "page",
            "entry": [{"messaging": [
                {"sender": {"id": "PSID-STUDENT"}, "timestamp": 1730000000000,
                 "message": {"mid": "student-mid-one", "text": "Xin chào"}},
                {"sender": {"id": "PSID-STUDENT"}, "timestamp": 1730000001000,
                 "message": {"mid": "student-mid-two", "text": "Em hỏi lịch học"}},
            ]}],
        }
        services.ingest_webhook_payload(payload)
        student = make_student("Học viên Facebook", "0911222333")
        latest = FacebookInboundMessage.objects.get(external_message_id="student-mid-two")
        services.link_message_to_student(message=latest, student=student, performed_by=self.team["cskh"].user)
        self.assertEqual(FacebookInboundMessage.objects.filter(sender_id="PSID-STUDENT", linked_student=student).count(), 2)
        self.assertFalse(FacebookInboundMessage.objects.filter(sender_id="PSID-STUDENT", verification_status="UNVERIFIED").exists())
        later_payload = {
            "object": "page",
            "entry": [{"messaging": [{"sender": {"id": "PSID-STUDENT"},
                "timestamp": 1730000002000, "message": {"mid": "student-mid-three", "text": "Tin nhắn sau xác minh"}}]}],
        }
        services.ingest_webhook_payload(later_payload)
        later = FacebookInboundMessage.objects.get(external_message_id="student-mid-three")
        self.assertEqual((later.verification_status, later.linked_student_id), ("STUDENT", student.pk))
