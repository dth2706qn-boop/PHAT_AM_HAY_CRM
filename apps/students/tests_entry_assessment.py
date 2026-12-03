from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from apps.core.testing import PWD, make_team, make_course, running_class, make_student
from apps.crm import services as crm
from apps.crm.models import Lead
from apps.feedback import services as feedback
from apps.students.assessment_results import pronunciation_comparisons


class EntryAssessmentIntegrationTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cskh = self.team['cskh'].user
        self.teacher = self.team['gv'].user
        self.lead = crm.save_lead(lead=Lead(full_name='Khách kiểm tra', phone='0931123456', lead_source='PHONE'), performed_by=self.cskh)
        self.course = make_course()

    def request_assessment(self, **kwargs):
        data = dict(lead=self.lead, performed_by=self.cskh, assigned_teacher=self.team['gv'], request_note='Đánh giá âm cuối')
        data.update(kwargs)
        return crm.create_assessment(**data)

    def complete(self, a):
        return crm.save_assessment_result(assessment=a, performed_by=self.teacher, send=True,
            pronunciation_score=Decimal('5.0'), english_score=Decimal('6.0'), recommended_level='A1', teacher_comment='Cần luyện âm cuối')

    def test_waiting_flow(self):
        with self.assertRaises(ValidationError):
            self.request_assessment()
        a = self.request_assessment(wait_for_work=True, assigned_teacher=None)
        self.assertEqual(a.assessment_status, 'WAITING_WORK')
        self.assertFalse(crm.can_view_assessment(self.teacher, a))
        with self.assertRaises(ValidationError):
            crm.send_waiting_assessment(assessment=a, performed_by=self.cskh, teacher=self.team['gv'])
        with self.assertRaises(PermissionDenied):
            crm.update_assessment_audio(assessment=a, performed_by=self.teacher, audio_url='https://example.com/test.mp3')
        crm.update_assessment_audio(assessment=a, performed_by=self.cskh, audio_url='https://example.com/test.mp3')
        a = crm.send_waiting_assessment(assessment=a, performed_by=self.cskh, teacher=self.team['gv'])
        self.assertEqual(a.assessment_status, 'PENDING')
        self.assertTrue(crm.can_view_assessment(self.teacher, a))
        self.assertEqual(list(a.history.values_list('action', flat=True)), ['CREATED', 'WORK_UPDATED', 'WORK_SENT'])
        self.complete(a)

    def test_waiting_form_and_send(self):
        self.client.login(username='cskh', password=PWD)
        r = self.client.post(reverse('crm:assessment_create', args=[self.lead.pk]), {'request_note': 'Ghi âm', 'action': 'wait'})
        a = self.lead.placement_assessments.get()
        self.assertRedirects(r, reverse('crm:assessment_detail', args=[a.pk]))
        self.assertContains(self.client.get(reverse('crm:assessment_detail', args=[a.pk])), 'Chờ bài test')
        self.client.post(reverse('crm:assessment_detail', args=[a.pk]), {'update_audio': '', 'audio_url': 'https://example.com/audio.mp3'})
        self.client.post(reverse('crm:assessment_detail', args=[a.pk]), {'send_waiting': '', 'teacher_id': self.team['gv'].pk})
        a.refresh_from_db()
        self.assertEqual(a.assessment_status, 'PENDING')

    def test_legacy_missing_audio(self):
        a = self.request_assessment(audio_url='https://example.com/audio.mp3')
        self.lead.placement_assessments.filter(pk=a.pk).update(audio_url=None, audio_file='')
        for action in (crm.accept_assessment, crm.start_assessment):
            with self.assertRaises(ValidationError):
                action(assessment=a, performed_by=self.teacher)
        with self.assertRaises(ValidationError):
            self.complete(a)
        crm.update_assessment_audio(assessment=a, performed_by=self.cskh, audio_url='https://example.com/audio.mp3')
        self.complete(a)

    def convert(self, existing=None):
        a = self.complete(self.request_assessment(audio_url='https://example.com/audio.mp3'))
        crm.confirm_registration(lead=self.lead, performed_by=self.cskh, payment_confirmed=True, channel='PHONE', note='Đã đối chiếu')
        student, enrollment = crm.convert_lead(lead=self.lead, course=self.course, performed_by=self.cskh, existing_student=existing)
        self.assertEqual(enrollment.entry_assessment_id, a.pk)
        return student, enrollment, a

    def test_approved_score_only_and_portal(self):
        student, enrollment, a = self.convert()
        self.assertEqual(pronunciation_comparisons(student)[0]['entry'].pronunciation_score, Decimal('5.0'))
        self.assertIsNone(pronunciation_comparisons(student)[0]['after'])
        cls, _ = running_class(self.team, course=self.course, students=0)
        enrollment.class_obj = cls
        enrollment.enrollment_status = 'ACTIVE'
        enrollment.save(update_fields=['class_obj', 'enrollment_status'])
        general = feedback.create_feedback(enrollment=enrollment, performed_by=self.teacher, content='Điểm bài học', score=Decimal('9.0'))
        feedback.approve_feedback(feedback=general, performed_by=self.teacher)
        self.assertIsNone(pronunciation_comparisons(student)[0]['after'])
        draft = feedback.create_feedback(enrollment=enrollment, performed_by=self.team['ta'].user, content='Đánh giá cùng tiêu chí', pronunciation_score=Decimal('8.0'), submit_for_review=True)
        self.assertIsNone(pronunciation_comparisons(student)[0]['after'])
        feedback.approve_feedback(feedback=draft, performed_by=self.teacher)
        self.assertIsNone(pronunciation_comparisons(student)[0]['delta'])
        self.client.login(username='gv', password=PWD)
        r = self.client.get(reverse('students:student_360', args=[student.pk]))
        self.assertContains(r, 'Điểm đầu vào')
        self.assertNotContains(r, 'Đánh giá sau học')
        from apps.accounts.services import provision_student_account
        provision_student_account(student=student, performed_by=self.cskh, username='hv_entry', password=PWD)
        self.client.login(username='hv_entry', password=PWD)
        for url in (reverse('portal:pronunciation'), reverse('portal:profile')):
            r = self.client.get(url)
            self.assertContains(r, 'Điểm đầu vào')
            self.assertIsNone(r.context['pronunciation_comparisons'][0]['delta'])
        self.assertEqual(self.client.get(reverse('crm:assessment_detail', args=[a.pk])).status_code, 403)

    def test_conversion_to_existing_student(self):
        s = make_student(phone=self.lead.phone)
        student, enrollment, a = self.convert(s)
        self.assertEqual(student.pk, s.pk)
        self.assertEqual(pronunciation_comparisons(s)[0]['entry'].pk, a.pk)

    def test_teacher_can_enter_and_publish_post_learning_score(self):
        student, enrollment, _ = self.convert()
        cls, _ = running_class(self.team, course=self.course, students=0)
        enrollment.class_obj = cls
        enrollment.enrollment_status = 'ACTIVE'
        enrollment.save(update_fields=['class_obj', 'enrollment_status'])
        self.client.login(username='gv', password=PWD)
        url = reverse('feedback:progress_create', args=[enrollment.pk])
        self.assertContains(self.client.get(url), 'Điểm phát âm sau học')
        self.client.post(url, {'content': 'Kết quả bài đánh giá cùng tiêu chí', 'pronunciation_score': '7.5'})
        result = enrollment.feedbacks.get()
        self.assertEqual(result.pronunciation_score, Decimal('7.5'))
        self.assertIsNone(pronunciation_comparisons(student)[0]['after'])
        self.client.post(reverse('feedback:feedback_detail', args=[result.pk]), {'approve': ''})
        self.assertIsNone(pronunciation_comparisons(student)[0]['delta'])
