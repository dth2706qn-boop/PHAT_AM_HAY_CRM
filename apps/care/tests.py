from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.core.testing import make_student, make_team, running_class

from . import services as S
from .models import CareTicket, Conversation, TicketHistory


class TicketTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team)
        self.student = self.ens[0].student
        self.su = self.student.user

    def test_student_cannot_create_ticket_directly(self):
        with self.assertRaises(PermissionDenied):
            S.create_ticket(student=self.student, ticket_category="TUITION", title="Học phí", description="?", performed_by=self.su)

    def test_only_cskh_creates_ticket_for_handover(self):
        with self.assertRaises(PermissionDenied):
            S.create_ticket(student=self.student, ticket_category="ASSIGNMENT_HELP", title="Bài tập",
                            description="Cần hỗ trợ", performed_by=self.team["ta"].user)

    def test_scope_routing_learning_to_ta_service_to_cskh(self):
        C = self.team["cskh"].user
        t = S.create_ticket(student=self.student, ticket_category="ASSIGNMENT_HELP", title="Bài", description="?", performed_by=self.team["cskh"].user)
        self.assertFalse(S.can_view_ticket(self.team["ta"].user, t))
        with self.assertRaises(ValidationError):
            S.assign_ticket(ticket=t, assignee=self.team["cskh"], performed_by=C)
        S.assign_ticket(ticket=t, assignee=self.team["ta"], performed_by=C)
        t.refresh_from_db()
        self.assertTrue(S.can_view_ticket(self.team["ta"].user, t))
        h = TicketHistory.objects.filter(care_ticket=t).order_by("-changed_at", "-pk").first()
        self.assertEqual((h.old_assigned_to, h.new_assigned_to, h.new_status), (None, self.team["ta"], "IN_PROGRESS"))
        t2 = S.create_ticket(student=self.student, ticket_category="SCHEDULE", title="Lịch", description="?", performed_by=self.team["cskh"].user)
        with self.assertRaises(ValidationError):
            S.assign_ticket(ticket=t2, assignee=self.team["ta"], performed_by=C)
        with self.assertRaises(PermissionDenied):  # TA không tự phân công
            S.assign_ticket(ticket=t2, assignee=self.team["cskh"], performed_by=self.team["ta"].user)


    def test_care_activity_journal_routes_are_removed(self):
        self.client.force_login(self.team["cskh"].user)
        self.assertEqual(self.client.get("/care/activities/").status_code, 404)
        self.assertEqual(self.client.get("/care/activities/new/").status_code, 404)

    def test_manager_can_update_ticket_status(self):
        manager = self.team["admin"].user
        cskh = self.team["cskh"].user
        ticket = S.create_ticket(student=self.student, ticket_category="TUITION", title="Học phí", description="Kiểm tra", performed_by=cskh)
        S.assign_ticket(ticket=ticket, assignee=self.team["cskh"], performed_by=cskh)
        updated = S.change_ticket_status(ticket=ticket, new_status="RESOLVED", performed_by=manager, note="Đã đối soát")
        self.assertEqual(updated.ticket_status, "RESOLVED")

    def test_status_transitions_and_resolve_note(self):
        C = self.team["cskh"].user
        t = S.create_ticket(student=self.student, ticket_category="TUITION", title="x", description="x", performed_by=C)
        S.assign_ticket(ticket=t, assignee=self.team["cskh"], performed_by=C)
        with self.assertRaises(ValidationError):
            S.change_ticket_status(ticket=t, new_status="RESOLVED", performed_by=C)
        t = S.change_ticket_status(ticket=t, new_status="RESOLVED", performed_by=C, note="Đã gửi biên nhận")
        self.assertIsNotNone(t.resolved_at)
        t = S.change_ticket_status(ticket=t, new_status="CLOSED", performed_by=C)
        with self.assertRaises(ValidationError):
            S.change_ticket_status(ticket=t, new_status="IN_PROGRESS", performed_by=C)
        self.assertEqual(TicketHistory.objects.filter(care_ticket=t).count(), 4)


class ConversationTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team, students=2)
        self.s0, self.s1 = self.ens[0].student, self.ens[1].student

    def test_conversation_is_persistent_without_accept_or_close(self):
        conv = S.student_open_conversation(student=self.s0, conversation_type="SERVICE_SUPPORT",
                                           subject="Trao đổi", first_message="Em cần hỏi lịch học",
                                           performed_by=self.s0.user)
        self.assertEqual(conv.conversation_status, "IN_PROGRESS")
        S.send_message(conversation=conv, performed_by=self.team["cskh"].user, content="Trung tâm phản hồi")
        S.send_message(conversation=conv, performed_by=self.s0.user, content="Em cảm ơn")
        self.assertEqual(conv.messages.count(), 3)
        # Tin nhắn tiếp theo từ học viên dùng lại cùng Conversation, không tạo bản ghi mới.
        same_conv = S.student_open_conversation(
            student=self.s0, conversation_type="SERVICE_SUPPORT",
            first_message="Em hỏi thêm về lịch học", performed_by=self.s0.user,
        )
        self.assertEqual(same_conv.pk, conv.pk)
        self.assertEqual(Conversation.objects.filter(student=self.s0, channel="CRM_CHAT").count(), 1)
        self.assertEqual(conv.messages.count(), 4)
        with self.assertRaises(ValidationError):
            S.close_conversation(conversation=conv, performed_by=self.team["cskh"].user)

    def test_ta_cannot_view_until_learning_ticket_is_assigned_then_can_chat(self):
        conv = S.student_open_conversation(student=self.s0, conversation_type="SERVICE_SUPPORT",
                                           subject="Bài tập", first_message="Em chưa hiểu bài",
                                           performed_by=self.s0.user)
        self.assertTrue(S.can_view_conversation(self.team["cskh"].user, conv))
        self.assertFalse(S.can_view_conversation(self.team["ta"].user, conv))
        ticket = S.create_ticket(student=self.s0, ticket_category="ASSIGNMENT_HELP", title="Hỗ trợ bài tập",
                                 description="CSKH chuyển Trợ giảng", performed_by=self.team["cskh"].user,
                                 conversation=conv)
        S.assign_ticket(ticket=ticket, assignee=self.team["ta"], performed_by=self.team["cskh"].user)
        self.assertTrue(S.can_view_conversation(self.team["ta"].user, conv))
        reply = S.send_message(conversation=conv, performed_by=self.team["ta"].user, content="Thầy hướng dẫn em nhé")
        self.assertEqual(reply.sender, self.team["ta"].user)
        # Hoàn tất Ticket không đóng Conversation hoặc cắt quyền đọc lịch sử.
        S.change_ticket_status(ticket=ticket, new_status="RESOLVED", performed_by=self.team["ta"].user,
                               note="Đã hướng dẫn xong")
        self.assertTrue(S.can_view_conversation(self.team["ta"].user, conv))
        S.send_message(conversation=conv, performed_by=self.s0.user, content="Em hỏi thêm một câu")

    def test_ta_cannot_open_unassigned_student_conversation(self):
        conv = S.student_open_conversation(student=self.s0, conversation_type="SERVICE_SUPPORT",
                                           subject="Hỏi", first_message="Xin chào", performed_by=self.s0.user)
        with self.assertRaises(PermissionDenied):
            S.send_message(conversation=conv, performed_by=self.team["ta"].user, content="Chào em")
        with self.assertRaises(PermissionDenied):
            S.mark_conversation_read(conversation=conv, user=self.team["ta"].user)

    def test_student_only_sees_own_conversation(self):
        conv = S.student_open_conversation(student=self.s0, conversation_type="SERVICE_SUPPORT",
                                           subject="Hỏi", first_message="Xin chào", performed_by=self.s0.user)
        self.client.force_login(self.s1.user)
        self.assertEqual(self.client.get(f"/hoc-vien/tin-nhan/{conv.pk}/").status_code, 404)

    def test_staff_conversation_detail_renders_for_cskh_and_ta_after_ticket_assignment(self):
        conv = S.student_open_conversation(student=self.s0, conversation_type="SERVICE_SUPPORT",
                                           subject="Bài học", first_message="Em cần trợ giúp",
                                           performed_by=self.s0.user)
        self.client.force_login(self.team["cskh"].user)
        response = self.client.get(f"/care/conversations/{conv.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Gửi tin nhắn")
        self.assertNotContains(response, "Tiếp nhận")
        self.assertNotContains(response, "Đóng hội thoại")
        ticket = S.create_ticket(student=self.s0, ticket_category="LESSON_QUESTION", title="Hỗ trợ bài",
                                 description="Cần trợ giảng", performed_by=self.team["cskh"].user,
                                 conversation=conv)
        S.assign_ticket(ticket=ticket, assignee=self.team["ta"], performed_by=self.team["cskh"].user)
        self.client.force_login(self.team["ta"].user)
        self.assertEqual(self.client.get(f"/care/conversations/{conv.pk}/").status_code, 200)

    def test_read_cursor_is_per_user(self):
        conv = S.student_open_conversation(student=self.s0, conversation_type="SERVICE_SUPPORT",
                                           subject="Bài", first_message="Tin đầu", performed_by=self.s0.user)
        S.send_message(conversation=conv, performed_by=self.team["cskh"].user, content="Phản hồi")
        S.mark_conversation_read(conversation=conv, user=self.team["cskh"].user)
        self.assertEqual(S.conversation_unread_count(self.team["cskh"].user, conv), 0)
        self.assertEqual(S.conversation_unread_count(self.s0.user, conv), 1)


class CrossStudentTests(TestCase):
    """DB-16, DB-17: ticket và hội thoại phải thuộc cùng học viên."""
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team, students=2)
        self.s0, self.s1 = self.ens[0].student, self.ens[1].student
        self.C = self.team["cskh"].user

    def test_ticket_conversation_same_student(self):
        conv = S.open_conversation(student=self.s1, conversation_type="SERVICE_SUPPORT", subject="x", performed_by=self.C)
        with self.assertRaises(ValidationError):
            S.create_ticket(student=self.s0, ticket_category="TUITION", title="x", description="x", performed_by=self.C, conversation=conv)



    def test_ticket_created_from_conversation_keeps_source_link(self):
        conv = S.open_conversation(student=self.s0, conversation_type="SERVICE_SUPPORT", subject="Bảo lưu",
                                  performed_by=self.C, first_message="Em muốn bảo lưu khóa học")
        ticket = S.create_ticket(student=self.s0, ticket_category="TUITION", title="Thủ tục bảo lưu",
                                 description="Cần kiểm tra hồ sơ", performed_by=self.C, conversation=conv)
        self.assertEqual(ticket.conversation_id, conv.pk)
        learning_ticket = S.create_ticket(student=self.s0, ticket_category="ASSIGNMENT_HELP", title="Cần hỗ trợ bài tập",
                                          description="CSKH bàn giao cho Trợ giảng", performed_by=self.C, conversation=conv)
        S.assign_ticket(ticket=learning_ticket, assignee=self.team["ta"], performed_by=self.C)
        self.assertEqual(learning_ticket.conversation_id, conv.pk)
        self.assertTrue(S.can_view_conversation(self.team["ta"].user, conv))
        sent = S.send_message(conversation=conv, performed_by=self.team["ta"].user, content="Trợ giảng đã tiếp nhận yêu cầu")
        self.assertEqual(sent.content, "Trợ giảng đã tiếp nhận yêu cầu")

    def test_ticket_create_view_accepts_conversation_source(self):
        conv = S.open_conversation(student=self.s0, conversation_type="SERVICE_SUPPORT", subject="Học phí",
                                  performed_by=self.C, first_message="Cần hỗ trợ")
        self.client.force_login(self.C)
        response = self.client.post("/care/tickets/new/", {
            "student": self.s0.pk, "conversation_id": conv.pk, "ticket_category": "TUITION",
            "title": "Kiểm tra học phí", "description": "Đối chiếu khoản thu", "priority": "MEDIUM",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(CareTicket.objects.get(title="Kiểm tra học phí").conversation_id, conv.pk)
