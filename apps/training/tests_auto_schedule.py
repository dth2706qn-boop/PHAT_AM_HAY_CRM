"""Tạo lớp tự sinh lịch buổi học theo chương trình khóa học và quản lý link học trực tuyến."""
from datetime import date, time

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.core.testing import PWD, make_course, make_team

from . import services as t
from .models import Class, Lesson, Session


def program(course, n):
    course.duration = n
    course.save()
    for i in range(1, n + 1):
        Lesson.objects.create(course=course, lesson_number=i, title=f"Bài {i}", content=f"Nội dung {i}",
                              material_url=f"https://drive.google.com/file/d/tai-lieu-{i}")


class AutoScheduleTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.course = make_course()
        self.A = self.team["admin"].user

    def new_class(self, **kw):
        data = dict(course=self.course, class_name="NT-246", start_date=date(2026, 12, 1),  # Thứ 3
                    schedule_days="2,4,6", class_start_time=time(19), class_end_time=time(21))
        data.update(kw)
        return Class(**data)

    def test_schedule_dates_start_from_next_matching_weekday(self):
        days = t.schedule_dates(date(2026, 12, 1), ["2", "4", "6"], 4)  # 01/12/2026 là Thứ 3
        self.assertEqual(days, [date(2026, 12, 2), date(2026, 12, 4), date(2026, 12, 7), date(2026, 12, 9)])
        self.assertEqual(t.schedule_dates(date(2026, 12, 5), ["7", "8"], 3),  # Thứ 7, Chủ nhật
                         [date(2026, 12, 5), date(2026, 12, 6), date(2026, 12, 12)])

    def test_create_class_generates_all_sessions_in_program_order(self):
        program(self.course, 40)
        cls = self.new_class()
        created = t.save_class(class_obj=cls, performed_by=self.A)
        self.assertEqual(created, 40)
        sessions = list(cls.sessions.order_by("session_date"))
        self.assertEqual([s.session_number for s in sessions], list(range(1, 41)))
        self.assertEqual([s.lesson.lesson_number for s in sessions], list(range(1, 41)))
        self.assertEqual(len({s.session_date for s in sessions}), 40)  # không trùng ngày/buổi
        self.assertTrue(all(s.session_date.weekday() in (0, 2, 4) for s in sessions))
        self.assertEqual(sessions[0].session_date, date(2026, 12, 2))
        self.assertTrue(all((s.start_time, s.end_time) == (time(19), time(21)) for s in sessions))
        self.assertEqual(sessions[9].lesson.title, "Bài 10")
        self.assertEqual(sessions[9].lesson.material_url, "https://drive.google.com/file/d/tai-lieu-10")
        cls.refresh_from_db()
        self.assertEqual(cls.end_date, sessions[-1].session_date)
        self.assertEqual(cls.schedule_label, "Thứ 2, 4, 6 · 19:00–21:00")

    def test_incomplete_program_still_creates_all_sessions(self):
        program(self.course, 3)
        self.course.duration = 5
        self.course.save()
        cls = self.new_class()
        self.assertEqual(t.save_class(class_obj=cls, performed_by=self.A), 5)
        rows = list(cls.sessions.order_by("session_number"))
        self.assertEqual([s.session_number for s in rows], [1, 2, 3, 4, 5])
        self.assertEqual([s.lesson.lesson_number if s.lesson else None for s in rows], [1, 2, 3, None, None])
        self.assertIn("3/5", t.program_notice(self.course))

    def test_inactive_lesson_leaves_session_without_lesson(self):
        program(self.course, 3)
        Lesson.objects.filter(course=self.course, lesson_number=2).update(lesson_status="INACTIVE")
        cls = self.new_class()
        t.save_class(class_obj=cls, performed_by=self.A)
        self.assertEqual(cls.sessions.count(), 3)
        self.assertIsNone(cls.sessions.get(session_number=2).lesson)
        self.assertEqual(t.program_gaps(self.course), [2])

    def test_new_lesson_links_to_upcoming_sessions(self):
        program(self.course, 2)
        self.course.duration = 4
        self.course.save()
        cls = self.new_class()
        t.save_class(class_obj=cls, performed_by=self.A)
        lesson = Lesson.objects.create(course=self.course, lesson_number=3, title="Bài 3")
        self.assertEqual(t.link_lesson_to_sessions(lesson), 1)
        self.assertEqual(cls.sessions.get(session_number=3).lesson, lesson)
        self.assertIsNone(cls.sessions.get(session_number=4).lesson)

    def test_requires_weekdays_and_valid_times(self):
        program(self.course, 2)
        with self.assertRaises(ValidationError):
            t.save_class(class_obj=self.new_class(schedule_days=""), performed_by=self.A)
        with self.assertRaises(ValidationError):
            t.save_class(class_obj=self.new_class(class_end_time=time(18)), performed_by=self.A)

    def test_only_admin_creates_class(self):
        program(self.course, 2)
        with self.assertRaises(PermissionDenied):
            t.save_class(class_obj=self.new_class(), performed_by=self.team["cskh"].user)

    def test_edit_keeps_schedule_once_sessions_exist(self):
        program(self.course, 3)
        cls = self.new_class()
        t.save_class(class_obj=cls, performed_by=self.A)
        cls.class_name = "NT-246 (đổi tên)"
        self.assertEqual(t.save_class(class_obj=cls, performed_by=self.A), 0)
        self.assertEqual(cls.sessions.count(), 3)
        cls.schedule_days = "3,5,7"
        with self.assertRaises(ValidationError):
            t.save_class(class_obj=cls, performed_by=self.A)

    def test_create_via_form(self):
        program(self.course, 6)
        self.client.login(username="ql", password=PWD)
        r = self.client.post("/training/new/", {"course": self.course.pk, "class_name": "NT-357", "start_date": "2026-12-01",
                                                "schedule_days": ["3", "5", "7"], "class_start_time": "19:00",
                                                "class_end_time": "21:00", "min_capacity": 5, "max_capacity": 10})
        cls = Class.objects.get(class_name="NT-357")
        self.assertRedirects(r, f"/training/{cls.pk}/", fetch_redirect_response=False)
        self.assertEqual(cls.schedule_days, "3,5,7")
        self.assertEqual([s.session_date.weekday() for s in cls.sessions.order_by("session_number")], [1, 3, 5, 1, 3, 5])
        self.assertContains(self.client.get(f"/training/{cls.pk}/"), "Thứ 3, 5, 7 · 19:00–21:00")


class MeetingLinkTests(TestCase):
    def setUp(self):
        self.team = make_team()
        course = make_course()
        program(course, 3)
        self.cls = Class(course=course, class_name="LINK-01", start_date=date(2026, 12, 7), schedule_days="2,4,6",
                         class_start_time=time(19), class_end_time=time(21))
        t.save_class(class_obj=self.cls, performed_by=self.team["admin"].user)
        self.s1, self.s2, self.s3 = self.cls.sessions.order_by("session_number")

    def test_common_link_applies_and_session_link_wins(self):
        t.set_class_meeting_link(class_obj=self.cls, url="https://meet.google.com/chung", performed_by=self.team["cskh"].user)
        t.set_session_meeting_link(session=self.s2, url="https://zoom.us/j/rieng", performed_by=self.team["admin"].user)
        for s in (self.s1, self.s2, self.s3):
            s.refresh_from_db()
        self.assertEqual(self.s1.join_link, "https://meet.google.com/chung")
        self.assertEqual((self.s2.join_link, self.s2.join_link_source), ("https://zoom.us/j/rieng", "riêng"))
        # đổi link chung sau khi tạo lớp: buổi không có link riêng nhận link mới, buổi có link riêng giữ nguyên
        t.set_class_meeting_link(class_obj=self.cls, url="https://meet.google.com/chung-moi", performed_by=self.team["admin"].user)
        self.s3.refresh_from_db(); self.s2.refresh_from_db()
        self.assertEqual(self.s3.join_link, "https://meet.google.com/chung-moi")
        self.assertEqual(self.s2.join_link, "https://zoom.us/j/rieng")
        # xóa link riêng → quay về link chung
        t.set_session_meeting_link(session=self.s2, url="", performed_by=self.team["cskh"].user)
        self.s2.refresh_from_db()
        self.assertEqual(self.s2.join_link, "https://meet.google.com/chung-moi")

    def test_only_admin_or_cskh_edit_links_and_url_validated(self):
        for who in ("gv", "ta"):
            with self.assertRaises(PermissionDenied):
                t.set_class_meeting_link(class_obj=self.cls, url="https://meet.google.com/x", performed_by=self.team[who].user)
        with self.assertRaises(ValidationError):
            t.set_session_meeting_link(session=self.s1, url="khong-phai-link", performed_by=self.team["cskh"].user)

    def test_assigned_teacher_and_ta_can_edit_only_links(self):
        for who, role in (("gv", "TEACHER"), ("ta", "TEACHING_ASSISTANT")):
            user = self.team[who].user
            t.assign_staff(class_obj=self.cls, staff=self.team[who], assignment_role=role,
                           performed_by=self.team["admin"].user)
            self.client.force_login(user)
            self.assertContains(self.client.get(f"/training/{self.cls.pk}/"), "Lưu link chung")
            common = f"https://meet.google.com/{who}-common"
            specific = f"https://meet.google.com/{who}-session"
            self.client.post(f"/training/{self.cls.pk}/", {"set_default_link": "1", "meeting_link": common})
            self.client.post(f"/training/{self.cls.pk}/", {"set_session_link": "1", "session_id": self.s1.pk, "meeting_link": specific})
            self.cls.refresh_from_db(); self.s1.refresh_from_db()
            self.assertEqual((self.cls.meeting_link, self.s1.meeting_link), (common, specific))
            self.assertEqual(self.client.get(f"/training/{self.cls.pk}/edit/").status_code, 403)
            assignment = self.cls.staff_assignments.get(staff=self.team[who])
            t.end_staff_assignment(class_staff=assignment, performed_by=self.team["admin"].user)
            with self.assertRaises(PermissionDenied):
                t.set_session_meeting_link(session=self.s1, url=specific, performed_by=user)
            self.assertEqual(self.client.post(f"/training/{self.cls.pk}/", {"set_default_link": "1", "meeting_link": common}).status_code, 403)

    def test_cskh_sets_links_from_class_page(self):
        self.client.login(username="cskh", password=PWD)
        self.client.post(f"/training/{self.cls.pk}/", {"set_default_link": "1", "meeting_link": "https://meet.google.com/abc"})
        self.client.post(f"/training/{self.cls.pk}/", {"set_session_link": "1", "session_id": self.s1.pk,
                                                       "meeting_link": "https://zoom.us/j/1"})
        self.cls.refresh_from_db(); self.s1.refresh_from_db()
        self.assertEqual((self.cls.meeting_link, self.s1.meeting_link), ("https://meet.google.com/abc", "https://zoom.us/j/1"))


class FillMissingSessionsTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.course = make_course()
        program(self.course, 6)
        self.A = self.team["admin"].user
        # lớp cũ: chỉ có 2 buổi được tạo tay, chưa lưu thứ học/giờ học
        self.cls = Class.objects.create(course=self.course, class_name="CU-01", start_date=date(2026, 12, 1))
        for n, d in ((1, date(2026, 12, 1)), (2, date(2026, 12, 3))):  # Thứ 3, Thứ 5
            Session.objects.create(class_obj=self.cls, session_number=n, session_date=d,
                                   start_time=time(18), end_time=time(20))

    def test_fill_creates_remaining_sessions_after_last_one(self):
        self.assertEqual(t.missing_session_count(self.cls), 4)
        self.assertEqual(t.fill_missing_sessions(class_obj=self.cls, performed_by=self.A), 4)
        rows = list(self.cls.sessions.order_by("session_number"))
        self.assertEqual([s.session_number for s in rows], [1, 2, 3, 4, 5, 6])
        self.assertEqual([s.session_date for s in rows[2:]],
                         [date(2026, 12, 8), date(2026, 12, 10), date(2026, 12, 15), date(2026, 12, 17)])
        self.assertTrue(all((s.start_time, s.end_time) == (time(18), time(20)) for s in rows))
        self.assertEqual([s.lesson.lesson_number for s in rows[2:]], [3, 4, 5, 6])
        self.cls.refresh_from_db()
        self.assertEqual(self.cls.end_date, date(2026, 12, 17))
        self.assertEqual(t.fill_missing_sessions(class_obj=self.cls, performed_by=self.A), 0)

    def test_cancelled_session_is_replaced(self):
        t.fill_missing_sessions(class_obj=self.cls, performed_by=self.A)
        s2 = self.cls.sessions.get(session_number=2)
        Session.objects.filter(pk=s2.pk).update(session_status="CANCELLED")
        self.assertEqual(t.missing_session_count(self.cls), 1)
        self.assertEqual(t.fill_missing_sessions(class_obj=self.cls, performed_by=self.A), 1)
        self.assertEqual(self.cls.sessions.exclude(session_status="CANCELLED").count(), 6)

    def test_only_admin_and_not_finished_class(self):
        with self.assertRaises(PermissionDenied):
            t.fill_missing_sessions(class_obj=self.cls, performed_by=self.team["cskh"].user)
        Class.objects.filter(pk=self.cls.pk).update(class_status="COMPLETED")
        with self.assertRaises(ValidationError):
            t.fill_missing_sessions(class_obj=self.cls, performed_by=self.A)

    def test_button_on_class_page(self):
        self.client.login(username="ql", password=PWD)
        r = self.client.get(f"/training/{self.cls.pk}/")
        self.assertContains(r, "Bổ sung 4 buổi còn thiếu")
        self.client.post(f"/training/{self.cls.pk}/", {"fill_sessions": "1"})
        self.assertEqual(self.cls.sessions.count(), 6)
        self.assertNotContains(self.client.get(f"/training/{self.cls.pk}/"), "buổi còn thiếu")

    def test_management_command_dry_run_then_apply(self):
        from io import StringIO
        from django.core.management import call_command
        out = StringIO()
        call_command("fill_class_sessions", stdout=out)
        self.assertIn("thiếu 4 buổi", out.getvalue())
        self.assertEqual(self.cls.sessions.count(), 2)
        call_command("fill_class_sessions", "--apply", stdout=StringIO())
        self.assertEqual(self.cls.sessions.count(), 6)

    def test_legacy_class_schedule_can_be_added_via_edit_form(self):
        self.client.force_login(self.A)
        url = f"/training/{self.cls.pk}/edit/"
        response = self.client.get(url)
        self.assertFalse(response.context['form'].fields['schedule_days'].disabled)
        existing = list(self.cls.sessions.values_list('pk', 'session_date', 'start_time', 'end_time'))
        response = self.client.post(url, {"class_name": self.cls.class_name,
                                          "schedule_days": ["3", "5"], "class_start_time": "19:00",
                                          "class_end_time": "21:00", "min_capacity": 5, "max_capacity": 10})
        self.assertRedirects(response, f"/training/{self.cls.pk}/", fetch_redirect_response=False)
        self.cls.refresh_from_db()
        self.assertEqual(self.cls.schedule_label, "Thứ 3, 5 · 19:00–21:00")
        self.assertEqual(list(self.cls.sessions.values_list('pk', 'session_date', 'start_time', 'end_time')), existing)

    def test_legacy_class_can_add_schedule_then_fill(self):
        self.cls.schedule_days = "3,5"  # Thứ 3, Thứ 5
        self.cls.class_start_time, self.cls.class_end_time = time(19), time(21)
        self.assertEqual(t.save_class(class_obj=self.cls, performed_by=self.A), 0)  # bổ sung thứ/giờ cho lớp cũ
        t.fill_missing_sessions(class_obj=self.cls, performed_by=self.A)
        new = list(self.cls.sessions.filter(session_number__gte=3).order_by("session_number"))
        self.assertEqual(new[0].start_time, time(19))
        self.assertTrue(all(s.session_date.weekday() in (1, 3) for s in new))
        self.cls.schedule_days = "2,4"
        with self.assertRaises(ValidationError):  # đã có thứ học thì không được đổi
            t.save_class(class_obj=self.cls, performed_by=self.A)
