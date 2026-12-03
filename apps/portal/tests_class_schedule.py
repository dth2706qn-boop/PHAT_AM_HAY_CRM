from datetime import time, timedelta

from django.test import TestCase
from django.utils import timezone

from apps.core.testing import make_team, running_class, make_student
from apps.training.models import Lesson, Session


class StudentClassScheduleTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, enrollments = running_class(self.team)
        self.enrollment = enrollments[0]
        self.client.force_login(self.enrollment.student.user)
        self.cls.schedule_days = "2,4,6"
        self.cls.class_start_time = time(19)
        self.cls.class_end_time = time(20, 30)
        self.cls.meeting_link = "https://meet.google.com/class-common"
        self.cls.save()
        self.today = timezone.localdate()
        first = self.cls.sessions.get(session_number=1)
        first.session_date = self.today - timedelta(days=1)
        first.session_status = "COMPLETED"
        first.meeting_link = "https://zoom.us/j/111111111"
        first.save()
        lesson = Lesson.objects.create(course=self.cls.course, lesson_number=2,
                                        title="Luyện âm cuối", content="Luyện phát âm phụ âm cuối.")
        self.second = self.create_session(2, 1, lesson=lesson)
        self.third = self.create_session(3, 2, meeting_link="https://zoom.us/j/333333333")
        self.cancelled = self.create_session(4, 3, session_status="CANCELLED", meeting_link="https://zoom.us/j/444444444")

    def create_session(self, number, offset, **kwargs):
        return Session.objects.create(class_obj=self.cls, session_number=number,
                                      session_date=self.today + timedelta(days=offset),
                                      start_time=time(19), end_time=time(20, 30), **kwargs)

    def test_attendance_above_schedule_and_correct_links_and_counts(self):
        response = self.client.get('/hoc-vien/lop-hoc/')
        self.assertContains(response, 'Chi tiết lớp học')
        self.assertNotContains(response, 'Mở không gian lớp học')
        self.assertNotContains(response, 'aria-label="Lịch học của lớp"')
        self.assertNotContains(response, 'Buổi đã xếp lịch')
        self.assertContains(response, 'pah-class-button room-completed')
        self.assertContains(response, 'pah-class-button room-upcoming')
        self.assertNotContains(response, 'Mở link ↗')
        self.assertNotContains(response, 'Vào lớp ↗')
        self.assertNotContains(response, 'Vào buổi tiếp theo ↗')
        self.assertContains(response, 'class="pah-class-stat-label"', count=4)
        self.assertContains(response, '<strong>19:00–20:30</strong>', html=True)
        self.assertContains(response, '<strong>Thứ 2, 4, 6</strong>', html=True)
        self.assertContains(response, f'<strong>{self.cls.course.duration} buổi</strong>', html=True)
        self.assertContains(response, f'<strong>{response.context["rows"][0]["recorded"]}/{self.cls.course.duration} buổi</strong>', html=True)
        self.assertContains(response, 'Luyện âm cuối')
        self.assertContains(response, 'Luyện phát âm phụ âm cuối.')
        self.assertContains(response, 'href="https://zoom.us/j/111111111"')
        self.assertContains(response, 'href="https://meet.google.com/class-common"')
        self.assertContains(response, 'href="https://zoom.us/j/333333333"')
        self.assertNotContains(response, 'https://zoom.us/j/444444444')
        self.assertContains(response, 'Link riêng của buổi')
        self.assertContains(response, 'Link chung của lớp')
        self.assertContains(response, 'Buổi đã hủy')
        row = response.context['rows'][0]
        self.assertEqual(row['scheduled_count'], 3)
        self.assertEqual(row['cancelled_count'], 1)
        self.assertEqual(row['next_session'], self.second)
        html = response.content.decode()
        self.assertLess(html.index('<details class="pah-class-attendance"'), html.index('id="lich-lop-'))

    def test_legacy_schedule_does_not_guess_weekdays(self):
        self.cls.schedule_days = None
        self.cls.class_start_time = self.cls.class_end_time = None
        self.cls.save()
        response = self.client.get('/hoc-vien/lop-hoc/')
        self.assertNotContains(response, 'Thứ 2, 4, 6')
        self.assertContains(response, '<strong>19:00–20:30</strong>', html=True)
        self.assertContains(response, '<strong>Chưa cố định</strong>', html=True)
        self.assertContains(response, '<small>Theo từng buổi</small>', html=True)

    def test_weekday_card_follows_configured_schedule(self):
        self.cls.schedule_days = '3,5,8'
        self.cls.save(update_fields=['schedule_days'])
        response = self.client.get('/hoc-vien/lop-hoc/')
        self.assertContains(response, '<strong>Thứ 3, 5, Chủ nhật</strong>', html=True)
        html = response.content.decode()
        self.assertLess(html.index('<strong>19:00–20:30</strong>'), html.index('<strong>Thứ 3, 5, Chủ nhật</strong>'))
        self.assertLess(html.index('<strong>Thứ 3, 5, Chủ nhật</strong>'), html.index('Điểm danh', html.index('<strong>Thứ 3, 5, Chủ nhật</strong>')))

    def test_missing_links_and_updates(self):
        self.cls.meeting_link = None
        self.cls.save(update_fields=['meeting_link'])
        response = self.client.get('/hoc-vien/lop-hoc/')
        self.assertContains(response, 'Chưa cập nhật link')
        self.assertNotContains(response, 'href="https://meet.google.com/class-common"')
        self.second.meeting_link = 'https://zoom.us/j/222222222'
        self.second.save(update_fields=['meeting_link'])
        response = self.client.get('/hoc-vien/lop-hoc/')
        self.assertContains(response, 'href="https://zoom.us/j/222222222"')
        self.assertContains(response, 'Vào lớp')

    def test_class_detail_shows_links_and_missing_state(self):
        self.cls.meeting_link = None
        self.cls.save(update_fields=['meeting_link'])
        response = self.client.get(f'/hoc-vien/lop-hoc/{self.cls.pk}/')
        self.assertContains(response, 'Lịch học cố định')
        self.assertNotContains(response, 'Vào lớp ↗')
        self.assertContains(response, 'Trung tâm chưa cập nhật link phòng học.')
        self.assertContains(response, 'href="https://zoom.us/j/111111111"')
        self.assertNotContains(response, 'https://zoom.us/j/444444444')

    def test_unenrolled_student_cannot_see_class_links(self):
        student = make_student('HV khác', '0911789123', with_user='hv_khac')
        self.client.force_login(student.user)
        response = self.client.get('/hoc-vien/lop-hoc/')
        self.assertNotContains(response, 'class-common')
        self.assertEqual(self.client.get(f'/hoc-vien/lop-hoc/{self.cls.pk}/').status_code, 404)

    def test_waitlisted_student_does_not_see_room_links(self):
        self.enrollment.enrollment_status = 'WAITLISTED'
        self.enrollment.save(update_fields=['enrollment_status'])
        response = self.client.get('/hoc-vien/lop-hoc/')
        self.assertNotContains(response, 'https://meet.google.com/class-common')
        response = self.client.get(f'/hoc-vien/lop-hoc/{self.cls.pk}/')
        self.assertContains(response, 'Link phòng học sẽ hiển thị khi bạn được xác nhận vào lớp.')
        self.assertNotContains(response, 'https://meet.google.com/class-common')
        self.assertNotContains(response, 'https://zoom.us/j/111111111')
