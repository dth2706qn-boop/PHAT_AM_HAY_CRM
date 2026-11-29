"""Số buổi học: buổi đã hủy không được tính, buổi kế tiếp nhận số của buổi bị hủy."""
from datetime import time, timedelta

from django.test import TestCase
from django.utils import timezone

from apps.core.testing import PWD, make_team, running_class
from apps.training import services as t
from apps.training.models import Session


class SessionNumberingTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, _ = running_class(self.team, students=1)
        self.gv = self.team["gv"].user
        base = timezone.localdate()
        # running_class đã tạo buổi 1 hôm nay; thêm buổi 2..9 cách nhau 1 ngày.
        for n in range(2, 10):
            t.save_session(session=Session(class_obj=self.cls, session_date=base + timedelta(days=n - 1),
                                           start_time=time(19), end_time=time(20, 30)), performed_by=self.gv)

    def numbers(self):
        return [(s.session_date, s.session_number, s.session_status)
                for s in self.cls.sessions.order_by("session_date")]

    def test_new_sessions_numbered_by_date(self):
        self.assertEqual([n for _, n, _ in self.numbers()], list(range(1, 10)))

    def test_cancelled_session_not_counted_next_takes_its_number(self):
        s7 = self.cls.sessions.get(session_number=7)
        s8_date = self.cls.sessions.get(session_number=8).session_date
        s7.session_status = "CANCELLED"
        t.save_session(session=s7, performed_by=self.gv)
        self.assertEqual(self.cls.sessions.get(session_date=s8_date).session_number, 7)
        active = [n for _, n, st in self.numbers() if st != "CANCELLED"]
        self.assertEqual(active, list(range(1, 9)))
        s7.refresh_from_db()
        self.assertEqual(s7.session_number, 9)  # buổi hủy xếp sau cùng, không chiếm số

    def test_uncancel_restores_order(self):
        s7 = self.cls.sessions.get(session_number=7)
        s7.session_status = "CANCELLED"
        t.save_session(session=s7, performed_by=self.gv)
        s7.refresh_from_db()
        s7.session_status = "SCHEDULED"
        t.save_session(session=s7, performed_by=self.gv)
        s7.refresh_from_db()
        self.assertEqual(s7.session_number, 7)

    def test_makeup_session_inserted_by_date(self):
        s3 = self.cls.sessions.get(session_number=3)
        mk = t.save_session(session=Session(class_obj=self.cls, session_date=s3.session_date, start_time=time(21),
                                            end_time=time(22)), performed_by=self.gv)
        self.assertEqual(mk.session_number, 4)
        self.assertEqual([n for _, n, _ in self.numbers()], list(range(1, 11)))

    def test_cancelled_row_shows_huy_in_class_detail(self):
        s7 = self.cls.sessions.get(session_number=7)
        s7.session_status = "CANCELLED"
        t.save_session(session=s7, performed_by=self.gv)
        self.client.login(username="gv", password=PWD)
        html = self.client.get(f"/training/{self.cls.pk}/").content.decode()
        self.assertIn("Buổi hủy không được tính số buổi", html)
