"""Kiểm thử thiết lập chương trình trong form khóa và sinh lộ trình lớp."""
from datetime import date
from django.test import TestCase
from apps.core.testing import make_team, PWD
from .models import Course, Class, Lesson

class CourseProgramFormTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.client.login(username="ql", password=PWD)
        self.payload = dict(course_name="Khóa thử chương trình", category="ADULT", duration=3,
                            tuition_fee="3900000", course_status="ACTIVE",
                            lesson_title_1="Nguyên âm", lesson_content_1="Luyện nguyên âm đơn",
                            lesson_title_2="Âm cuối", lesson_content_2="Luyện âm cuối /t/",
                            lesson_title_3="Nối âm", lesson_content_3="Luyện nối âm trong câu")

    def create_course(self):
        response = self.client.post('/training/courses/new/', self.payload)
        course = Course.objects.get(course_name=self.payload['course_name'])
        self.assertRedirects(response, f'/training/courses/{course.pk}/', fetch_redirect_response=False)
        return course

    def class_payload(self, course):
        return dict(course=course.pk, class_name="Lộ trình 246", start_date="2026-12-01",
                    schedule_days=["2", "4", "6"], class_start_time="19:00", class_end_time="21:00",
                    min_capacity=5, max_capacity=10, teacher=self.team['gv'].pk, assistant=self.team['ta'].pk)

    def test_create_course_and_class_with_program_and_staff(self):
        course = self.create_course()
        self.assertEqual(list(course.lessons.values_list('title','content')),
                         [('Nguyên âm','Luyện nguyên âm đơn'),('Âm cuối','Luyện âm cuối /t/'),('Nối âm','Luyện nối âm trong câu')])
        self.assertContains(self.client.get('/training/new/'), 'class-program-data')
        response = self.client.post('/training/new/', self.class_payload(course))
        cls = Class.objects.get(course=course)
        self.assertRedirects(response, f'/training/{cls.pk}/', fetch_redirect_response=False)
        self.assertEqual(list(cls.sessions.order_by('session_number').values_list('session_date','lesson__title','lesson__content')),
                         [(date(2026,12,2),'Nguyên âm','Luyện nguyên âm đơn'),(date(2026,12,4),'Âm cuối','Luyện âm cuối /t/'),(date(2026,12,7),'Nối âm','Luyện nối âm trong câu')])
        self.assertEqual(cls.end_date, date(2026,12,7))
        self.assertEqual(set(cls.staff_assignments.values_list('staff_id','assignment_role')),
                         {(self.team['gv'].pk,'TEACHER'),(self.team['ta'].pk,'TEACHING_ASSISTANT')})
        self.assertContains(self.client.get(f'/training/{cls.pk}/'), 'Luyện nối âm trong câu')

    def test_partial_program_creates_class_and_fills_existing_sessions_later(self):
        self.payload.update(lesson_content_2=' ', lesson_title_3='', lesson_content_3='')
        course = self.create_course()
        self.assertEqual(course.lessons.count(), 2)
        self.assertFalse(course.lessons.get(lesson_number=2).content)
        response = self.client.post('/training/new/', self.class_payload(course))
        cls = Class.objects.get(course=course)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(cls.sessions.count(), 3)
        self.assertIsNone(cls.sessions.get(session_number=3).lesson_id)
        original = list(cls.sessions.values_list('pk', 'session_date', 'start_time', 'end_time'))
        self.payload.update(lesson_content_2='Luyện âm cuối', lesson_title_3='Nối âm', lesson_content_3='Luyện nối âm')
        response = self.client.post(f'/training/courses/{course.pk}/edit/', self.payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(list(cls.sessions.values_list('pk', 'session_date', 'start_time', 'end_time')), original)
        self.assertEqual(cls.sessions.get(session_number=2).lesson.content, 'Luyện âm cuối')
        self.assertEqual(cls.sessions.get(session_number=3).lesson.title, 'Nối âm')

    def test_empty_program_and_content_only_are_allowed(self):
        self.payload = {key: value for key, value in self.payload.items() if not key.startswith('lesson_')}
        course = self.create_course()
        self.assertEqual(course.lessons.count(), 0)
        r = self.client.post('/training/new/', self.class_payload(course))
        self.assertEqual(r.status_code, 302)
        cls = Class.objects.get(course=course)
        self.assertEqual(cls.sessions.filter(lesson__isnull=True).count(), 3)
        self.payload['lesson_content_2'] = 'Luyện âm cuối'
        r = self.client.post(f'/training/courses/{course.pk}/edit/', self.payload)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(course.lessons.count(), 1)
        self.assertEqual(cls.sessions.get(session_number=2).lesson.title, 'Buổi 2')
        self.assertEqual(cls.sessions.get(session_number=2).lesson.content, 'Luyện âm cuối')

    def test_edit_preserves_lesson_identity_and_metadata(self):
        course = self.create_course()
        lesson = course.lessons.get(lesson_number=1)
        lesson.objectives = 'Mục tiêu cũ'; lesson.save()
        self.client.post('/training/new/', self.class_payload(course))
        cls = Class.objects.get(course=course)
        ids = list(cls.sessions.values_list('pk',flat=True))
        self.payload['lesson_title_1'] = 'Nguyên âm nâng cao'
        r = self.client.post(f'/training/courses/{course.pk}/edit/', self.payload)
        self.assertEqual(r.status_code,302)
        lesson.refresh_from_db()
        self.assertEqual((lesson.title,lesson.objectives),('Nguyên âm nâng cao','Mục tiêu cũ'))
        self.assertEqual(list(cls.sessions.values_list('pk',flat=True)),ids)
        self.assertEqual(cls.sessions.get(session_number=1).lesson_id,lesson.pk)

    def test_inactive_lesson_does_not_block_new_class(self):
        course = self.create_course()
        course.lessons.filter(lesson_number=2).update(lesson_status='INACTIVE')
        r = self.client.post('/training/new/', self.class_payload(course))
        self.assertEqual(r.status_code, 302)
        cls = Class.objects.get(course=course)
        self.assertEqual(cls.sessions.count(), 3)
        self.assertIsNone(cls.sessions.get(session_number=2).lesson_id)

    def test_reject_wrong_staff_role_and_unauthorized_user(self):
        course = self.create_course()
        payload = self.class_payload(course); payload['teacher'] = self.team['cskh'].pk
        self.assertEqual(self.client.post('/training/new/',payload).status_code,200)
        self.assertFalse(Class.objects.exists())
        self.client.login(username='cskh',password=PWD)
        self.assertEqual(self.client.post('/training/courses/new/',self.payload).status_code,403)
