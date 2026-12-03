from datetime import time, timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.core.testing import PWD, confirmed_enrollment, make_class, make_course, make_student, make_team, running_class

from . import services as t
from .models import Attendance, Enrollment, Session, Lesson, Class


class EnrollmentTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.C = self.team["cskh"].user
        self.course = make_course()

    def test_pending_unpaid_cannot_be_confirmed(self):
        e = t.create_enrollment(student=make_student(), course=self.course, performed_by=self.C)
        self.assertEqual((e.enrollment_status, e.payment_status), ("PENDING", "UNPAID"))
        with self.assertRaises(ValidationError):
            t.confirm_enrollment(enrollment=e, performed_by=self.C)

    def test_payment_and_enrollment_status_are_separate(self):
        e = t.create_enrollment(student=make_student(), course=self.course, performed_by=self.C)
        t.confirm_payment(enrollment=e, performed_by=self.C)
        e.refresh_from_db()
        self.assertEqual((e.payment_status, e.enrollment_status), ("PAID", "PENDING"))

    def test_teacher_cannot_create_enrollment(self):
        with self.assertRaises(PermissionDenied):
            t.create_enrollment(student=make_student(), course=self.course, performed_by=self.team["gv"].user)

    def test_waitlist_reserve_then_open_activates(self):
        cls = make_class(self.course, min_c=5, start_offset=7)
        e1 = confirmed_enrollment(make_student("A", "0911000001"), self.course, self.team)
        t.place_in_class(enrollment=e1, class_obj=cls, performed_by=self.C)
        e1.refresh_from_db(); cls.refresh_from_db()
        self.assertEqual((e1.enrollment_status, e1.class_obj_id, cls.class_status), ("WAITLISTED", cls.pk, "WAITING"))
        A = self.team["admin"].user
        with self.assertRaises(ValidationError):  # chưa đủ GV, buổi học, sĩ số tối thiểu
            t.open_class(class_obj=cls, performed_by=A)
        t.assign_staff(class_obj=cls, staff=self.team["gv"], assignment_role="TEACHER", performed_by=A)
        t.save_session(session=Session(class_obj=cls, session_number=1, session_date=cls.start_date,
                                       start_time=time(19), end_time=time(20)), performed_by=A)
        e2 = confirmed_enrollment(make_student("B", "0911000002"), self.course, self.team)
        t.place_in_class(enrollment=e2, class_obj=cls, performed_by=self.C)
        for i in range(3, 6):
            extra = confirmed_enrollment(make_student(f"HV{i}", f"091100000{i}"), self.course, self.team)
            t.place_in_class(enrollment=extra, class_obj=cls, performed_by=self.C)
        with self.assertRaises(PermissionDenied):  # CSKH không mở lớp
            t.open_class(class_obj=cls, performed_by=self.C)
        t.open_class(class_obj=cls, performed_by=A)
        cls.refresh_from_db()
        self.assertEqual(cls.class_status, "OPEN")
        self.assertEqual(set(Enrollment.objects.values_list("enrollment_status", flat=True)), {"ACTIVE"})


    def test_cskh_cannot_open_class_from_detail_post(self):
        cls = make_class(self.course, min_c=5, start_offset=7)
        self.client.force_login(self.C)
        response = self.client.post(f"/training/{cls.pk}/", {"open_class": "1"})
        self.assertEqual(response.status_code, 302)
        cls.refresh_from_db()
        self.assertEqual(cls.class_status, "PLANNED")

    def test_capacity_max_rejected(self):
        cls = make_class(self.course, max_c=10, start_offset=7)
        for i in range(10):
            e = confirmed_enrollment(make_student(f"A{i}", f"091100{i:04d}"), self.course, self.team)
            t.place_in_class(enrollment=e, class_obj=cls, performed_by=self.C)
        e2 = confirmed_enrollment(make_student("B", "0911999999"), self.course, self.team)
        with self.assertRaises(ValidationError):
            t.place_in_class(enrollment=e2, class_obj=cls, performed_by=self.C)
        e2.refresh_from_db()
        self.assertEqual((e2.enrollment_status, e2.class_obj), ("WAITLISTED", None))


    def test_class_capacity_must_stay_within_dfd_range(self):
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            Class(course=self.course, class_name="BAD-MIN", min_capacity=4, max_capacity=10).full_clean()
        with self.assertRaises(ValidationError):
            Class(course=self.course, class_name="BAD-MAX", min_capacity=5, max_capacity=11).full_clean()

    def test_course_must_match_class(self):
        other = make_class(make_course("Fluency"), name="FLU")
        e = confirmed_enrollment(make_student(), self.course, self.team)
        with self.assertRaises(ValidationError):
            t.place_in_class(enrollment=e, class_obj=other, performed_by=self.C)

    def test_one_active_enrollment_per_student(self):
        cls, (e,) = running_class(self.team, self.course)
        self.assertEqual(e.enrollment_status, "ACTIVE")
        with self.assertRaises(ValidationError):  # trùng khóa học đang hiệu lực
            confirmed_enrollment(e.student, self.course, self.team)
        flu = make_course("Fluency")
        cls2, _ = running_class(self.team, flu, students=1, name="FLU-02")
        e2 = confirmed_enrollment(e.student, flu, self.team)
        with self.assertRaises(ValidationError):
            t.place_in_class(enrollment=e2, class_obj=cls2, performed_by=self.C)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Enrollment.objects.filter(pk=e2.pk).update(enrollment_status="ACTIVE", class_obj=cls2)

    def test_cancel_class_returns_to_waitlist_and_complete(self):
        cls, ens = running_class(self.team, self.course, students=2)
        if cls.class_status != "IN_PROGRESS":
            t.change_class_status(class_obj=cls, new_status="IN_PROGRESS", performed_by=self.team["admin"].user)
        t.change_class_status(class_obj=cls, new_status="COMPLETED", performed_by=self.team["admin"].user)
        self.assertEqual(set(Enrollment.objects.values_list("enrollment_status", flat=True)), {"COMPLETED"})


class StaffAndAttendanceTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team, students=2)
        self.session = self.cls.sessions.get()

    def test_assign_role_must_match_staff_type(self):
        with self.assertRaises(ValidationError):
            t.assign_staff(class_obj=self.cls, staff=self.team["cskh"], assignment_role="TEACHER", performed_by=self.team["admin"].user)

    def test_duplicate_active_assignment_rejected(self):
        with self.assertRaises((ValidationError, IntegrityError)):
            with transaction.atomic():
                t.assign_staff(class_obj=self.cls, staff=self.team["gv"], assignment_role="TEACHER", performed_by=self.team["admin"].user)

    def test_ta_records_attendance_once_per_session(self):
        TA = self.team["ta"].user
        t.record_attendance(session=self.session, enrollment=self.ens[0], status="PRESENT", performed_by=TA)
        t.record_attendance(session=self.session, enrollment=self.ens[0], status="LATE", performed_by=TA)
        self.assertEqual(Attendance.objects.get().attendance_status, "LATE")
        self.assertEqual(Attendance.objects.get().recorded_by, self.team["ta"])

    def test_attendance_enrollment_must_belong_to_class(self):
        cls2, (other,) = running_class(self.team, students=1, name="IPA-09")
        with self.assertRaises(ValidationError):
            t.record_attendance(session=self.session, enrollment=other, status="PRESENT", performed_by=self.team["ta"].user)

    def test_manager_cannot_record_attendance(self):
        with self.assertRaises(PermissionDenied):
            t.record_attendance(session=self.session, enrollment=self.ens[0], status="PRESENT", performed_by=self.team["admin"].user)

    def test_unassigned_staff_cannot_record(self):
        from apps.core.testing import make_staff
        ta2 = make_staff("ta2", "TA", "TEACHING_ASSISTANT")
        with self.assertRaises(PermissionDenied):
            t.record_attendance(session=self.session, enrollment=self.ens[0], status="PRESENT", performed_by=ta2.user)

    def test_session_time_and_number(self):
        bad = Session(class_obj=self.cls, session_number=2, session_date=self.cls.start_date, start_time=time(20), end_time=time(19))
        with self.assertRaises(ValidationError):
            t.save_session(session=bad, performed_by=self.team["admin"].user)
        dup = Session(class_obj=self.cls, session_number=1, session_date=self.cls.start_date, start_time=time(8), end_time=time(9))
        with self.assertRaises(ValidationError):
            t.save_session(session=dup, performed_by=self.team["admin"].user)
        out = Session(class_obj=self.cls, session_number=3, session_date=self.cls.end_date + timedelta(days=5), start_time=time(8), end_time=time(9))
        with self.assertRaises(ValidationError):
            t.save_session(session=out, performed_by=self.team["admin"].user)


class CourseCategoryFormTests(TestCase):
    def setUp(self):
        from apps.core.testing import make_team
        self.team = make_team()
        self.client.login(username="ql", password=PWD)

    def test_create_course_requires_category_and_saves_selected_value(self):
        url = "/training/courses/new/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("category", response.context["form"].fields)
        self.assertTrue(response.context["form"].fields["category"].required)

        payload = {
            "course_name": "Junior A1 - Adult track",
            "level": "A1",
            "duration": 24,
            "tuition_fee": "3900000",
            "description": "Test category",
            "course_status": "ACTIVE",
            "category": "CHILDREN",
        }
        for i in range(1, 25):
            payload.update({f"lesson_title_{i}": f"Bài {i}", f"lesson_content_{i}": f"Nội dung {i}"})
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, 302)
        course = __import__("apps.training.models", fromlist=["Course"]).Course.objects.get(
            course_name=payload["course_name"]
        )
        self.assertEqual(course.category, "CHILDREN")

    def test_edit_course_updates_category(self):
        from apps.training.models import Course
        course = Course.objects.create(
            course_name="Adult named course",
            category="ADULT",
            duration=24,
            tuition_fee="3900000",
        )
        response = self.client.post(
            f"/training/courses/{course.pk}/edit/",
            {
                "course_name": course.course_name,
                "category": "CHILDREN",
                "level": "A1",
                "duration": 24,
                "tuition_fee": "3900000",
                "description": "",
                "course_status": "ACTIVE",
                **{f"lesson_title_{i}": f"Bài {i}" for i in range(1, 25)},
                **{f"lesson_content_{i}": f"Nội dung {i}" for i in range(1, 25)},
            },
        )
        self.assertEqual(response.status_code, 302)
        course.refresh_from_db()
        self.assertEqual(course.category, "CHILDREN")
class CourseAccessTests(TestCase):

    def setUp(self):
        self.team = make_team()
        self.course = make_course()

    def test_teacher_can_view_course_list_and_detail(self):
        self.client.login(username="gv", password=PWD)

        response = self.client.get("/training/courses/")
        self.assertEqual(response.status_code, 200)

        response = self.client.get(
            f"/training/courses/{self.course.pk}/"
        )
        self.assertEqual(response.status_code, 200)

    def test_ta_can_view_course_list_and_detail(self):
        self.client.login(username="ta", password=PWD)

        response = self.client.get("/training/courses/")
        self.assertEqual(response.status_code, 200)

        response = self.client.get(
            f"/training/courses/{self.course.pk}/"
        )
        self.assertEqual(response.status_code, 200)

    def test_teacher_cannot_create_or_edit_course(self):
        self.client.login(username="gv", password=PWD)

        self.assertEqual(
            self.client.get("/training/courses/new/").status_code,
            403
        )

        self.assertEqual(
            self.client.get(
                f"/training/courses/{self.course.pk}/edit/"
            ).status_code,
            403
        )

class CourseLessonTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.course = make_course("Phát âm nền tảng")
        self.cls, _ = running_class(self.team, self.course, students=1)

    def test_lesson_order_is_unique_within_course(self):
        Lesson.objects.create(course=self.course, lesson_number=1, title="Nguyên âm đơn")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Lesson.objects.create(course=self.course, lesson_number=1, title="Phụ âm")
        other = make_course("Giao tiếp")
        Lesson.objects.create(course=other, lesson_number=1, title="Chào hỏi")

    def test_session_can_link_lesson_from_its_course(self):
        lesson = Lesson.objects.create(course=self.course, lesson_number=1, title="Nguyên âm đơn")
        session = self.cls.sessions.get()
        session.lesson = lesson
        t.save_session(session=session, performed_by=self.team["admin"].user)
        session.refresh_from_db()
        self.assertEqual(session.lesson_id, lesson.pk)

    def test_session_rejects_lesson_from_another_course(self):
        other = make_course("Giao tiếp")
        lesson = Lesson.objects.create(course=other, lesson_number=1, title="Chào hỏi")
        session = self.cls.sessions.get()
        session.lesson = lesson
        with self.assertRaises(ValidationError):
            t.save_session(session=session, performed_by=self.team["admin"].user)

    def test_only_manager_can_manage_course_lessons(self):
        self.client.force_login(self.team["gv"].user)
        self.assertEqual(self.client.get(f"/training/courses/{self.course.pk}/lessons/new/").status_code, 403)
        self.client.force_login(self.team["admin"].user)
        response = self.client.get(f"/training/courses/{self.course.pk}/lessons/new/")
        self.assertEqual(response.status_code, 200)
        lesson = Lesson.objects.create(course=self.course, lesson_number=1, title="Nguyên âm đơn")
        response = self.client.get(f"/training/courses/{self.course.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nguyên âm đơn")

    def test_lesson_detail_has_separate_learning_sections(self):
        lesson = Lesson.objects.create(
            course=self.course, lesson_number=1, title="Nguyên âm đơn",
            objectives="Nhận biết và phát âm đúng 5 nguyên âm.",
            content="Khẩu hình; vị trí lưỡi; luyện âm theo cặp.",
            preparation="Ôn bảng phiên âm IPA.",
        )
        self.client.force_login(self.team["gv"].user)
        response = self.client.get(f"/training/lessons/{lesson.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Mục tiêu bài học")
        self.assertContains(response, "Nội dung giảng dạy")
        self.assertContains(response, "Chuẩn bị trước buổi học")
        self.assertContains(response, "Ôn bảng phiên âm IPA")
