from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from apps.core.testing import PWD, make_team, make_course, running_class
from apps.crm import services as crm
from apps.crm.models import Lead
from apps.feedback import services as feedback
from apps.learning import services as learning
from apps.learning.models import Assignment, AssignmentType
from apps.students.assessment_results import pronunciation_comparisons
from apps.training.models import Lesson


@override_settings(SUBMISSION_ALLOWED_URL_HOSTS=['drive.google.com'])
class PronunciationTestFlowTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.teacher = self.team['gv'].user
        self.ta = self.team['ta'].user
        self.cls, self.enrollments = running_class(self.team, students=2)
        self.enrollment = self.enrollments[0]
        self.student = self.enrollment.student

    def make_test(self, kind=AssignmentType.PRACTICE, title='Bài luyện tập'):
        lesson = None
        if kind == AssignmentType.PRACTICE:
            lesson, _ = Lesson.objects.get_or_create(course=self.cls.course, lesson_number=1, defaults={'title': 'Bài 1'})
        a = Assignment(class_obj=self.cls, title=title, assignment_type=kind, lesson=lesson)
        learning.save_assignment(assignment=a, performed_by=self.teacher)
        learning.publish_assignment(assignment=a, performed_by=self.teacher)
        return a

    def submit(self, a):
        r = a.recipients.get(enrollment=self.enrollment)
        return learning.submit(recipient=r, performed_by=self.student.user, file_url='https://drive.google.com/file/d/test')

    def grade(self, sub, score):
        fb = feedback.create_feedback(enrollment=self.enrollment, submission=sub, performed_by=self.teacher, content='Nhận xét', score=Decimal(score))
        feedback.approve_feedback(feedback=fb, performed_by=self.teacher)
        return fb

    def finish_sessions(self):
        self.cls.course.duration = 1
        self.cls.course.save(update_fields=['duration'])
        self.cls.sessions.update(session_status='COMPLETED')

    def test_final_exam_form_and_completion_gate(self):
        self.client.force_login(self.teacher)
        url = reverse('learning:assignment_create') + f'?class={self.cls.pk}&final=1'
        payload = {'class_obj': self.cls.pk, 'assignment_type': 'FINAL', 'title': 'Bài cuối khóa'}
        self.assertEqual(self.client.post(url, payload).status_code, 200)
        self.assertFalse(Assignment.objects.filter(assignment_type='FINAL').exists())
        self.finish_sessions()
        self.assertContains(self.client.get(reverse('training:class_detail', args=[self.cls.pk])), 'Giao bài kiểm tra cuối khóa')
        self.assertContains(self.client.get(url), 'Thiết lập bài kiểm tra cuối khóa')
        res = self.client.post(url, payload)
        self.assertEqual(res.status_code, 302, res.context and res.context.get('form').errors)
        self.assertEqual(Assignment.objects.get(title='Bài cuối khóa').assignment_type, 'FINAL')
        self.assertEqual(self.client.post(url, payload).status_code, 200)

    def test_average_then_final_grade(self):
        a = self.make_test(title='Bài luyện 1')
        b = self.make_test(title='Bài luyện 2')
        self.grade(self.submit(a), '6')
        self.grade(self.submit(b), '8')
        self.assertEqual(pronunciation_comparisons(self.student)[0]['after_score'], Decimal('7.0'))
        sub = self.submit(a)
        self.assertEqual(pronunciation_comparisons(self.student)[0]['after_score'], Decimal('7.0'))
        self.grade(sub, '9')
        self.assertEqual(pronunciation_comparisons(self.student)[0]['after_score'], Decimal('8.5'))
        self.finish_sessions()
        final = self.make_test(AssignmentType.FINAL, title='Cuối khóa')
        sub = self.submit(final)
        self.assertEqual(pronunciation_comparisons(self.student)[0]['after_score'], Decimal('8.5'))
        self.client.force_login(self.student.user)
        self.assertContains(self.client.get(reverse('portal:assignments')), 'Kiểm tra cuối khóa')
        self.assertContains(self.client.get(reverse('portal:profile')), 'Điểm các bài luyện tập đã công bố')
        self.grade(sub, '9.5')
        row = pronunciation_comparisons(self.student)[0]
        self.assertEqual(row['after_score'], Decimal('9.5'))
        self.assertEqual(row['after'].submission_id, sub.pk)
        self.assertContains(self.client.get(reverse('portal:profile')), 'Điểm cuối khóa')

    def test_duplicate_grade_notification_updates(self):
        from apps.learning.notifications import notify_student_graded
        from apps.learning.models import Notification, NotificationType
        sub = self.submit(self.make_test())
        fb = feedback.create_feedback(enrollment=self.enrollment, submission=sub, performed_by=self.teacher, content='Nhận xét', score=Decimal('7'))
        feedback.approve_feedback(feedback=fb, performed_by=self.teacher)
        qs = Notification.objects.filter(recipient=self.student.user, submission=sub, notification_type=NotificationType.SUBMISSION_GRADED)
        self.assertEqual(qs.count(), 1)
        notify_student_graded(fb)
        self.assertEqual(qs.count(), 1)

    def test_entry_dialog_shows_teacher_comment_and_escapes_html(self):
        lead = crm.save_lead(lead=Lead(full_name='Khách popup', phone='0931234321', lead_source='PHONE'), performed_by=self.team['cskh'].user)
        a = crm.create_assessment(lead=lead, performed_by=self.team['cskh'].user, assigned_teacher=self.team['gv'], request_note='Phát âm', audio_url='https://drive.google.com/file/d/test')
        a = crm.save_assessment_result(assessment=a, performed_by=self.teacher, send=True,
                pronunciation_score=Decimal('5'), english_score=Decimal('6'), recommended_level='A1',
                pronunciation_result='Cần luyện âm cuối', teacher_comment='Nhận xét đầu vào <script>alert(1)</script>')
        self.enrollment.entry_assessment = a
        self.enrollment.save(update_fields=['entry_assessment'])
        self.client.force_login(self.student.user)
        response = self.client.get(reverse('portal:profile'))
        self.assertContains(response, f'id="pah-entry-{self.enrollment.pk}"')
        self.assertContains(response, 'Cần luyện âm cuối')
        self.assertContains(response, 'Nhận xét đầu vào &lt;script&gt;alert(1)&lt;/script&gt;')
        self.assertNotContains(response, '<script>alert(1)</script>')
