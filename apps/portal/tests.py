"""Kiểm thử phân quyền giao diện: Học viên chỉ thấy cổng học viên, nhân sự thấy giao diện quản lý theo vai trò."""
from django.test import TestCase

from apps.core.testing import PWD, make_team, running_class
from apps.training import services as training_services
from apps.training.models import AttendanceStatus, SessionStatus
PORTAL = ["/hoc-vien/", "/hoc-vien/lop-hoc/", "/hoc-vien/bai-tap/", "/hoc-vien/feedback/", "/hoc-vien/phat-am/",
          "/hoc-vien/ho-tro/", "/hoc-vien/tin-nhan/", "/hoc-vien/ho-so/"]
STAFF_PAGES = ["/dashboard/", "/crm/", "/students/", "/training/", "/care/"]


class AccessTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team)
        self.su = self.ens[0].student.user

    def login(self, username):
        self.assertTrue(self.client.login(username=username, password=PWD))

    def test_student_portal_pages_render(self):
        self.login(self.su.username)
        self.assertRedirects(self.client.get("/"), "/hoc-vien/")
        for url in PORTAL:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertContains(r, "portal.css")
            self.assertNotContains(r, "css/app.css")
        # URL cũ tạo hội thoại được giữ lại để không 404, chuyển về hộp tin nhắn duy nhất.
        self.assertRedirects(self.client.get("/hoc-vien/tin-nhan/tao-moi/"), "/hoc-vien/tin-nhan/")


    def test_student_chat_has_no_new_conversation_button_or_subject(self):
        self.login(self.su.username)
        inbox = self.client.get("/hoc-vien/tin-nhan/")
        self.assertEqual(inbox.status_code, 200)
        self.assertNotContains(inbox, "Tạo hội thoại mới")
        self.assertNotContains(inbox, "Chủ đề")
        self.assertNotContains(inbox, 'pah-side-quicklinks')
        legacy = self.client.get("/hoc-vien/tin-nhan/tao-moi/")
        self.assertEqual(legacy.status_code, 302)
        self.assertEqual(legacy["Location"], "/hoc-vien/tin-nhan/")

    def test_student_starts_persistent_center_conversation_from_inbox(self):
        from apps.care.models import Conversation
        self.login(self.su.username)
        response = self.client.post("/hoc-vien/tin-nhan/", {
            "first_message": "Em chưa hiểu yêu cầu bài tập, nhờ trung tâm hỗ trợ.",
        })
        self.assertEqual(response.status_code, 302)
        conv = Conversation.objects.get(student=self.ens[0].student)
        self.assertEqual(response["Location"], "/hoc-vien/tin-nhan/")
        self.assertEqual(conv.conversation_type, "SERVICE_SUPPORT")
        self.assertEqual(conv.messages.count(), 1)
        # URL chi tiết cũ chỉ chuyển về màn hình chat duy nhất.
        legacy_detail = self.client.get(f"/hoc-vien/tin-nhan/{conv.pk}/")
        self.assertEqual(legacy_detail.status_code, 302)
        self.assertEqual(legacy_detail["Location"], "/hoc-vien/tin-nhan/")
        canonical = self.client.get("/hoc-vien/tin-nhan/")
        self.assertEqual(canonical.status_code, 200)
        self.assertContains(canonical, "Hội thoại nội bộ")
        self.assertContains(canonical, "Em chưa hiểu yêu cầu bài tập")

    def test_student_cannot_create_ticket_directly_anymore(self):
        from apps.care.models import CareTicket
        self.login(self.su.username)
        response = self.client.post("/hoc-vien/ho-tro/", {
            "ticket_category": "ASSIGNMENT_HELP", "title": "Hỗ trợ bài tập", "description": "Em cần trợ giúp"
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/hoc-vien/tin-nhan/")
        self.assertFalse(CareTicket.objects.exists())

    def test_student_blocked_from_staff_ui(self):
        self.login(self.su.username)
        for url in STAFF_PAGES + ["/staff/", "/dashboard/reports/", "/crm/facebook/"]:
            self.assertIn(self.client.get(url).status_code, (302, 403), url)

    def test_staff_cannot_use_portal(self):
        self.login("cskh")
        self.assertEqual(self.client.get("/hoc-vien/").status_code, 403)

    def test_role_based_staff_pages(self):
        expectations = {
            "ql": {
                "/staff/": 200, "/dashboard/reports/": 200, "/training/": 200,
                "/training/courses/": 200, "/pronunciation/": 200,
                "/crm/": 403, "/crm/facebook/": 403, "/students/": 200,
                "/training/enrollments/": 200, "/learning/": 200, "/feedback/": 200, "/care/": 200,
            },
            "cskh": {"/staff/": 403, "/dashboard/reports/": 403, "/crm/facebook/": 200, "/crm/": 200},
            "gv": {"/crm/facebook/": 403, "/staff/": 403, "/feedback/": 200, "/learning/": 200},
            "ta": {"/crm/": 403, "/crm/facebook/": 403, "/care/": 200, "/staff/": 403},
        }
        for user, pages in expectations.items():
            self.client.logout()
            self.login(user)
            for url, code in pages.items():
                self.assertEqual(self.client.get(url).status_code, code, f"{user} {url}")
    def test_course_progress_is_independent_from_attendance(self):
        """Có điểm danh không đồng nghĩa buổi học đã hoàn thành/tiến độ khóa học tăng."""
        from apps.training.models import Session

        session = Session.objects.get(class_obj=self.cls)
        training_services.record_attendance(
            session=session, enrollment=self.ens[0], status=AttendanceStatus.PRESENT,
            performed_by=self.team["ta"].user,
        )
        self.login(self.su.username)
        response = self.client.get("/hoc-vien/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["course_done"], 0)

        session.session_status = SessionStatus.COMPLETED
        session.save(update_fields=["session_status"])
        response = self.client.get("/hoc-vien/")
        self.assertEqual(response.context["course_done"], 1)
    def test_anonymous_redirected_to_login(self):
        r = self.client.get("/hoc-vien/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/accounts/login/", r["Location"])


class CourseCategoryV9Tests(TestCase):
    def setUp(self):
        from apps.core.testing import PWD, make_course, make_student, make_team
        self.team = make_team()
        self.student = make_student("HV danh muc", "0911999000", with_user="hv_danhmuc")
        self.client.login(username="hv_danhmuc", password=PWD)
        self.make_course = make_course

    def test_v9_filter_uses_category_not_course_name(self):
        adult_named_like_child = self.make_course("Junior Pronunciation A1")
        adult_named_like_child.category = "ADULT"
        adult_named_like_child.save(update_fields=["category"])

        child_named_like_adult = self.make_course("Adult Fluency B2")
        child_named_like_adult.category = "CHILDREN"
        child_named_like_adult.save(update_fields=["category"])

        response = self.client.get("/hoc-vien/khoa-hoc/?nhom=ADULT")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["course"].pk for row in response.context["course_rows"]], [adult_named_like_child.pk])

        response = self.client.get("/hoc-vien/khoa-hoc/?nhom=CHILDREN")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["course"].pk for row in response.context["course_rows"]], [child_named_like_adult.pk])

    def test_legacy_course_without_category_is_not_guessed(self):
        legacy = self.make_course("Phát Âm Level A1")
        response = self.client.get("/hoc-vien/khoa-hoc/?nhom=ALL")
        self.assertEqual(response.status_code, 200)
        row = next(row for row in response.context["course_rows"] if row["course"].pk == legacy.pk)
        self.assertIsNone(row["category"])
        self.assertEqual(row["category_label"], "Chưa phân loại")

        response = self.client.get("/hoc-vien/khoa-hoc/?nhom=CHILDREN")
        self.assertNotIn(legacy.pk, [row["course"].pk for row in response.context["course_rows"]])


class CourseLessonPortalTests(TestCase):
    def test_student_can_view_course_lesson_outline(self):
        from apps.core.testing import PWD, make_course, make_student
        from apps.training.models import Lesson
        student = make_student("HV xem lộ trình", "0911888777", with_user="hv_lotrinh")
        course = make_course("Phát âm nền tảng")
        Lesson.objects.create(course=course, lesson_number=1, title="Nguyên âm đơn",
                              objectives="Nhận diện và phát âm đúng 12 nguyên âm đơn.",
                              content="Phân biệt âm ngắn và âm dài.", estimated_minutes=45)
        self.client.login(username="hv_lotrinh", password=PWD)
        response = self.client.get(f"/hoc-vien/khoa-hoc/{course.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nguyên âm đơn")
        self.assertContains(response, "Nhận diện và phát âm đúng 12 nguyên âm đơn.")


class StudentLearningHierarchyTests(TestCase):
    def test_course_class_lesson_assignment_navigation_is_scoped_to_student(self):
        from apps.core.testing import PWD, make_team, running_class
        from apps.training.models import Lesson
        from apps.learning.models import Assignment
        from apps.learning import services as learning_services

        team = make_team()
        class_obj, enrollments = running_class(team, students=1)
        lesson = Lesson.objects.create(
            course=class_obj.course,
            lesson_number=1,
            title="Shadowing cơ bản",
            objectives="Luyện nghe và nhại theo mẫu.",
            content="Nghe mẫu, ghi âm và tự đối chiếu.",
        )
        assignment = Assignment(
            class_obj=class_obj, lesson=lesson, created_by=team["gv"],
            title="Video Shadowing bài 01",
            description="Quay video nói theo mẫu.",
            expected_output="01 video luyện nói.",
        )
        learning_services.save_assignment(assignment=assignment, performed_by=team["gv"].user)
        learning_services.publish_assignment(assignment=assignment, performed_by=team["gv"].user)
        recipient = assignment.recipients.get(enrollment=enrollments[0])

        self.client.login(username=enrollments[0].student.user.username, password=PWD)
        for url in (
            f"/hoc-vien/khoa-hoc/{class_obj.course_id}/",
            f"/hoc-vien/lop-hoc/{class_obj.pk}/",
            f"/hoc-vien/bai-hoc/{lesson.pk}/",
            f"/hoc-vien/bai-tap/{recipient.pk}/",
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)

        lesson_page = self.client.get(f"/hoc-vien/bai-hoc/{lesson.pk}/")
        self.assertContains(lesson_page, "Video Shadowing bài 01")


class StructuredAssignmentPortalTests(TestCase):
    def test_student_sees_expected_output_and_grading_criteria(self):
        from datetime import timedelta
        from django.utils import timezone
        from apps.core.testing import PWD, make_team, running_class
        from apps.learning.models import Assignment
        from apps.learning import services as learning_services
        team = make_team()
        class_obj, enrollments = running_class(team, students=1)
        from apps.training.models import Lesson
        lesson = Lesson.objects.create(course=class_obj.course, lesson_number=1, title="Bài học âm cuối")
        assignment = Assignment(
            class_obj=class_obj,
            lesson=lesson,
            title="Ghi âm luyện âm cuối",
            description="Ghi âm 5 câu luyện âm cuối.",
            instructions="Đọc từng câu rõ ràng, không bỏ âm cuối.",
            expected_output="01 file MP3 gồm đủ 5 câu.",
            grading_criteria="Phát âm âm cuối, độ rõ và nhịp điệu.",
            due_at=timezone.now() + timedelta(days=2),
        )
        learning_services.save_assignment(assignment=assignment, performed_by=team["gv"].user)
        learning_services.publish_assignment(assignment=assignment, performed_by=team["gv"].user)
        recipient = assignment.recipients.get(enrollment=enrollments[0])
        self.client.login(username=enrollments[0].student.user.username, password=PWD)
        response = self.client.get(f"/hoc-vien/bai-tap/{recipient.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "01 file MP3 gồm đủ 5 câu.")
        self.assertContains(response, "Phát âm âm cuối, độ rõ và nhịp điệu.")
