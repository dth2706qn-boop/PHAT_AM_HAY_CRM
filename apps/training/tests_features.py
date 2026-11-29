"""Kiểm thử bổ sung: buổi học do Giáo viên quản lý, bài tập gắn buổi học, trạng thái nộp bài, danh sách sắp xếp/phân trang."""
from datetime import time, timedelta
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.core.testing import PWD, make_staff, make_team, running_class
from apps.learning import services as learn
from apps.learning.models import Assignment, Submission
from apps.training import services as t
from apps.training.models import Session, course_image_url


class SessionAndAssignmentTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team, students=2)
        self.other, _ = running_class(self.team, students=1, name="IPA-02")
        self.gv2 = make_staff("gv2", "TEACHER", "TEACHER")

    def _session(self, n, cls=None, user=None):
        cls = cls or self.cls
        return t.save_session(session=Session(class_obj=cls, session_number=n, session_date=timezone.localdate(),
                                              start_time=time(19), end_time=time(20, 30),
                                              meeting_link=f"https://meet.google.com/x-{n}"),
                              performed_by=(user or self.team["gv"].user))

    def test_assigned_teacher_can_add_session_others_cannot(self):
        s = self._session(2)
        self.assertEqual(s.meeting_link, "https://meet.google.com/x-2")
        with self.assertRaises(PermissionDenied):
            self._session(3, user=self.gv2.user)
        with self.assertRaises(PermissionDenied):
            self._session(3, user=self.team["ta"].user)
        self.client.login(username="gv2", password=PWD)
        self.assertEqual(self.client.get(f"/training/{self.cls.pk}/sessions/new/").status_code, 403)
        self.client.login(username="gv", password=PWD)
        self.assertEqual(self.client.get(f"/training/{self.cls.pk}/sessions/new/").status_code, 200)

    def test_assignment_must_use_session_of_same_class(self):
        from apps.training.models import Lesson
        lesson = Lesson.objects.create(course=self.cls.course, lesson_number=1, title="Bài 1")
        wrong = self.other.sessions.first()
        a = Assignment(class_obj=self.cls, lesson=lesson, session=wrong, title="Sai buổi")
        with self.assertRaises(ValidationError):
            learn.save_assignment(assignment=a, performed_by=self.team["gv"].user)
        ok = learn.save_assignment(assignment=Assignment(class_obj=self.cls, lesson=lesson, session=self.cls.sessions.first(),
                                                         title="Đúng buổi"), performed_by=self.team["gv"].user)
        self.assertEqual(ok.session.class_obj_id, self.cls.pk)

    def test_submission_state_on_time_late_and_overdue(self):
        now = timezone.now()
        a = Assignment(due_at=now - timedelta(hours=1))
        self.assertEqual(learn.submission_state(a, None, now=now)["code"], "OVERDUE")
        a2 = Assignment(due_at=now + timedelta(hours=10))
        st = learn.submission_state(a2, None, now=now)
        self.assertEqual((st["code"], st["due_soon"]), ("NOT_SUBMITTED", True))
        late = Submission(submitted_at=now, submission_status="LATE")
        st = learn.submission_state(a, late, now=now)
        self.assertEqual((st["code"], st["timing"]), ("PENDING_REVIEW", "LATE"))
        reviewed = Submission(submitted_at=now - timedelta(hours=3), submission_status="REVIEWED")

        class FB:
            score, content = Decimal("9"), "Tốt"
        st = learn.submission_state(a, reviewed, FB(), now=now)
        self.assertEqual((st["code"], st["timing"], st["score"]), ("REVIEWED", "ON_TIME", Decimal("9")))

    def test_course_image_matches_by_name_not_id(self):
        self.assertIn("Phat-Am-Nen-Tang", course_image_url("Phát Âm Nền Tảng A1–A2"))
        self.assertIn("Khoa-Fluency", course_image_url("Lưu Loát Tự Nhiên B2–C1"))
        self.assertIn("Gemini", course_image_url("Luyện Cambridge và Phát Âm cho bé"))
        self.assertIsNone(course_image_url("Khóa khác"))


class ListSortingPaginationTests(TestCase):
    def setUp(self):
        from apps.crm import services as crm
        from apps.crm.models import Lead
        self.team = make_team()
        for i in range(13):
            crm.save_lead(lead=Lead(full_name=f"Lead {i:02d}", phone=f"09090000{i:02d}", lead_source="WEBSITE"),
                          performed_by=self.team["cskh"].user)
        self.client.login(username="cskh", password=PWD)

    def test_default_id_ascending_and_ten_per_page(self):
        r = self.client.get("/crm/")
        ids = [o.lead_id for o in r.context["object_list"]]
        self.assertEqual(len(ids), 10)
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(r.context["page_obj"].paginator.count, 13)

    def test_sort_desc_from_queryset_and_filters_kept_on_paging(self):
        r = self.client.get("/crm/?sort=0&dir=desc&lead_source=WEBSITE&per_page=20")
        ids = [o.lead_id for o in r.context["object_list"]]
        self.assertEqual(ids, sorted(ids, reverse=True))
        self.assertEqual(len(ids), 13)
        r = self.client.get("/crm/?sort=1&dir=asc&q=Lead&page=2")
        self.assertContains(r, "sort=1")
        self.assertContains(r, "q=Lead")
        self.assertEqual([o.full_name for o in r.context["object_list"]], ["Lead 10", "Lead 11", "Lead 12"])
