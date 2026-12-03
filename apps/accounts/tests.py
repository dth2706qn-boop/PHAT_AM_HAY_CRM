"""Kiểm thử cấu trúc database (24 bảng ERD) và tài khoản/nhân sự."""
from django.contrib.auth.models import Group, User
from django.db import IntegrityError, connection, transaction
from django.test import TestCase

from apps.core.rbac import get_role_codes
from apps.core.testing import make_staff, make_student

from .models import Staff

ERD_TABLES = {
    "lead": "lead_id", "consultation_log": "consultation_log_id", "facebook_inbound_message": "facebook_message_id",
    "student": "student_id", "course": "course_id", "class": "class_id", "enrollment": "enrollment_id",
    "class_staff": "class_staff_id", "session": "session_id", "attendance": "attendance_id",
    "assignment": "assignment_id", "assignment_recipient": "recipient_id", "submission": "submission_id",
    "feedback": "feedback_id", "pronunciation_error": "pronunciation_error_id",
    "student_pronunciation_profile": "pronunciation_profile_id",
    "student_pronunciation_error": "student_pronunciation_error_id", "pronunciation_history": "pronunciation_history_id",
    "conversation": "conversation_id", "message": "message_id", "care_ticket": "care_ticket_id",
    "ticket_history": "ticket_history_id", "care_activity": "care_activity_id", "staff": "staff_id",
    # Bổ sung theo yêu cầu nghiệp vụ (đã có trước / bổ sung 11/2026)
    "lesson": "lesson_id",
    "notification": "notification_id",  # thông báo bài nộp cho GV/TA (12/2026)
    "placement_assessment": "assessment_id", "placement_assessment_history": "history_id",
    "consultation_log_revision": "revision_id",
    "facebook_outbound_message": "outbound_id", "facebook_webhook_event": "webhook_event_id",
}


class SchemaTests(TestCase):
    def test_business_tables_match_erd_with_pk(self):
        tables = {t for t in connection.introspection.table_names()
                  if not t.startswith(("auth_", "django_"))}
        self.assertEqual(tables, set(ERD_TABLES))
        for table, pk in ERD_TABLES.items():
            with connection.cursor() as cur:
                cons = connection.introspection.get_constraints(cur, table)
            self.assertIn([pk], [c["columns"] for c in cons.values() if c["primary_key"]], table)

    def test_no_legacy_role_tables(self):
        tables = set(connection.introspection.table_names())
        for t in ("role", "user_role", "lead_interaction", "care_interaction", "error_code", "error_category"):
            self.assertNotIn(t, tables)

    def test_business_actor_fields_reference_staff(self):
        """Các trường người thực hiện/phụ trách/duyệt tham chiếu STAFF (DB-27)."""
        expect = {"lead": ["assigned_to"], "consultation_log": ["performed_by"], "enrollment": ["confirmed_by"],
                  "class_staff": ["staff_id", "assigned_by"], "attendance": ["recorded_by"], "assignment": ["created_by"],
                  "feedback": ["created_by", "reviewed_by"], "pronunciation_error": ["created_by"],
                  "student_pronunciation_profile": ["confirmed_by"], "student_pronunciation_error": ["identified_by"],
                  "pronunciation_history": ["updated_by"], "conversation": ["created_by"], "care_ticket": ["assigned_to"],
                  "ticket_history": ["changed_by", "old_assigned_to", "new_assigned_to"], "care_activity": ["performed_by"]}
        for table, cols in expect.items():
            with connection.cursor() as cur:
                fks = {c["columns"][0]: c["foreign_key"] for c in connection.introspection.get_constraints(cur, table).values() if c["foreign_key"]}
            for col in cols:
                self.assertEqual(fks[col][0], "staff", f"{table}.{col}")
        with connection.cursor() as cur:
            fks = {c["columns"][0]: c["foreign_key"] for c in connection.introspection.get_constraints(cur, "message").values() if c["foreign_key"]}
        self.assertEqual(fks["sender_id"][0], "auth_user")  # MESSAGE.sender → AUTH_USER_MODEL

    def test_groups_seeded(self):
        self.assertEqual(set(Group.objects.values_list("name", flat=True)), {"ADMIN", "CSKH", "TEACHER", "TA", "STUDENT"})


class StaffAccountTests(TestCase):
    def test_one_staff_per_account_and_unique_code(self):
        s = make_staff("a1", "CSKH", "CSKH", code="NV01")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Staff.objects.create(user=s.user, staff_code="NV02", staff_name="x", staff_type="CSKH")
        u = User.objects.create_user("a2", password="x")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Staff.objects.create(user=u, staff_code="NV01", staff_name="x", staff_type="CSKH")

    def test_one_account_per_student(self):
        s = make_student(with_user="hv1")
        s2 = make_student("B", "0911000002")
        s2.user = s.user
        with self.assertRaises(IntegrityError), transaction.atomic():
            s2.save()

    def test_roles_from_groups(self):
        s = make_staff("t1", "TEACHER", "TEACHER")
        self.assertEqual(get_role_codes(s.user), {"TEACHER"})

    def test_locked_account_vs_staff_status_independent(self):
        s = make_staff("c1", "CSKH", "CSKH")
        s.user.is_active = False
        s.user.save()
        s.refresh_from_db()
        self.assertEqual(s.staff_status, "ACTIVE")  # DB-30
        self.assertFalse(self.client.login(username="c1", password="Test@12345"))
