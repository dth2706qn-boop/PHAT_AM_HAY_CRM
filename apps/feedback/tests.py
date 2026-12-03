from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.core.testing import make_team, running_class
from apps.learning import services as L
from apps.learning.models import Assignment
from apps.training.models import Lesson

from . import services as F
from .models import Feedback


class FeedbackTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.cls, self.ens = running_class(self.team, students=2)
        lesson = Lesson.objects.create(course=self.cls.course, lesson_number=1, title="Bài học 1")
        a = Assignment(class_obj=self.cls, lesson=lesson, title="Bài 1")
        L.save_assignment(assignment=a, performed_by=self.team["gv"].user)
        L.publish_assignment(assignment=a, performed_by=self.team["gv"].user)
        self.rec = a.recipients.get(enrollment=self.ens[0])
        self.sub = L.submit(recipient=self.rec, performed_by=self.ens[0].student.user, submission_content="audio")

    def test_ta_draft_review_teacher_approve(self):
        fb = F.create_feedback(enrollment=self.ens[0], submission=self.sub, content="Âm /θ/ chưa chuẩn",
                               performed_by=self.team["ta"].user, submit_for_review=True)
        self.sub.refresh_from_db()
        self.assertEqual((fb.feedback_type, fb.feedback_status, self.sub.submission_status), ("SUBMISSION", "PENDING_REVIEW", "UNDER_REVIEW"))
        with self.assertRaises(PermissionDenied):  # TA không tự duyệt
            F.approve_feedback(feedback=fb, performed_by=self.team["ta"].user)
        F.approve_feedback(feedback=fb, performed_by=self.team["gv"].user)
        fb.refresh_from_db(); self.sub.refresh_from_db()
        self.assertEqual((fb.feedback_status, fb.reviewed_by, self.sub.submission_status), ("APPROVED", self.team["gv"], "REVIEWED"))
        with self.assertRaises(ValidationError):  # đã duyệt thì không ghi đè
            F.update_feedback(feedback=fb, performed_by=self.team["ta"].user, content="sửa")

    def test_reject_then_edit(self):
        fb = F.create_feedback(enrollment=self.ens[0], content="Tiến độ", performed_by=self.team["ta"].user, submit_for_review=True)
        self.assertEqual(fb.feedback_type, "PROGRESS")
        F.reject_feedback(feedback=fb, performed_by=self.team["gv"].user)
        F.update_feedback(feedback=fb, performed_by=self.team["ta"].user, content="Tiến độ (sửa)")
        fb.refresh_from_db()
        self.assertEqual((fb.feedback_status, fb.reviewed_by), ("DRAFT", None))

    def test_submission_must_match_enrollment(self):
        with self.assertRaises(ValidationError):
            F.create_feedback(enrollment=self.ens[1], submission=self.sub, content="x", performed_by=self.team["gv"].user)

    def test_cskh_cannot_create_feedback(self):
        with self.assertRaises(PermissionDenied):
            F.create_feedback(enrollment=self.ens[0], content="x", performed_by=self.team["cskh"].user)

    def test_student_portal_shows_approved_only(self):
        F.create_feedback(enrollment=self.ens[0], content="NHAP-NOI-BO", performed_by=self.team["ta"].user)
        fb = F.create_feedback(enrollment=self.ens[0], content="DA-DUYET-OK", performed_by=self.team["gv"].user)
        F.approve_feedback(feedback=fb, performed_by=self.team["gv"].user)
        self.client.login(username=self.ens[0].student.user.username, password="Test@12345")
        html = self.client.get("/hoc-vien/feedback/").content.decode()
        self.assertIn("DA-DUYET-OK", html)
        self.assertNotIn("NHAP-NOI-BO", html)

    def test_all_submissions_prioritizes_ungraded_and_allows_filtering(self):
        from django.utils import timezone
        from datetime import timedelta
        from apps.learning.models import Submission
        pending = L.submit(recipient=self.rec.assignment.recipients.get(enrollment=self.ens[1]),
                           performed_by=self.ens[1].student.user, submission_content="audio 2")
        fb = F.create_feedback(enrollment=self.ens[0], submission=self.sub, content="Done",
                               performed_by=self.team["gv"].user)
        F.approve_feedback(feedback=fb, performed_by=self.team["gv"].user)
        Submission.objects.filter(pk=pending.pk).update(submitted_at=timezone.now()-timedelta(days=1))
        self.client.force_login(self.team["gv"].user)
        for url in ("/feedback/", "/feedback/?submission_status=", "/feedback/?sort=0&dir=asc"):
            response = self.client.get(url)
            self.assertEqual([o.pk for o in response.context['object_list']], [pending.pk, self.sub.pk])
            self.assertContains(response, "Xem kết quả")
            self.assertContains(response, "1 bài cần xử lý")
        response = self.client.get('/feedback/?submission_status=REVIEWED')
        self.assertEqual([o.pk for o in response.context['object_list']], [self.sub.pk])
        for status in ('SUBMITTED', 'PENDING'):
            response = self.client.get('/feedback/?submission_status=' + status)
            self.assertEqual([o.pk for o in response.context['object_list']], [pending.pk])

    def test_teacher_approval_queue_only_includes_sent_feedback(self):
        approved = F.create_feedback(enrollment=self.ens[0], content="Done", performed_by=self.team["gv"].user)
        F.approve_feedback(feedback=approved, performed_by=self.team["gv"].user)
        pending = F.create_feedback(enrollment=self.ens[1], content="Pending", performed_by=self.team["ta"].user,
                                    submit_for_review=True)
        draft = F.create_feedback(enrollment=self.ens[1], content="Draft", performed_by=self.team["ta"].user)
        self.client.force_login(self.team["gv"].user)
        response = self.client.get('/feedback/pending/')
        self.assertEqual([o.pk for o in response.context['object_list']], [pending.pk])
        self.assertContains(response, 'Feedback chờ duyệt')
        self.client.force_login(self.team['ta'].user)
        response = self.client.get('/feedback/pending/')
        self.assertEqual([o.pk for o in response.context['object_list']], [pending.pk, draft.pk])
        self.assertContains(response, 'Feedback của tôi')
        response = self.client.get('/feedback/pending/?feedback_status=DRAFT')
        self.assertEqual([o.pk for o in response.context['object_list']], [draft.pk])
        self.client.force_login(self.team['gv'].user)
        response = self.client.get('/feedback/pending/?q=Pending')
        self.assertEqual([o.pk for o in response.context['object_list']], [pending.pk])

    def test_submission_queue_distinguishes_draft_from_sent_for_approval(self):
        from django.urls import reverse
        fb = F.create_feedback(enrollment=self.ens[0], submission=self.sub, content="Draft",
                               performed_by=self.team["ta"].user)
        self.client.force_login(self.team["gv"].user)
        self.assertEqual(self.client.get('/feedback/').context['rows'][0]['detail_label'], "Chấm bài")
        self.assertEqual(list(self.client.get('/feedback/?submission_status=PENDING_FEEDBACK').context['object_list']), [])
        self.assertEqual([o.pk for o in self.client.get('/feedback/?submission_status=PENDING').context['object_list']], [self.sub.pk])
        F.submit_for_review(feedback=fb, performed_by=self.team["ta"].user)
        response = self.client.get('/feedback/?submission_status=PENDING_FEEDBACK')
        self.assertEqual([o.pk for o in response.context['object_list']], [self.sub.pk])
        row = response.context['rows'][0]
        self.assertEqual(row['detail_label'], "Duyệt Feedback")
        self.assertEqual(row['detail_href'], reverse('feedback:feedback_detail', args=[fb.pk]))
        self.assertContains(response, 'Chờ duyệt Feedback')
        self.assertEqual(list(self.client.get('/feedback/?submission_status=UNDER_REVIEW').context['object_list']), [])
        self.assertEqual(list(self.client.get('/feedback/?submission_status=PENDING').context['object_list']), [])
        self.client.force_login(self.team["ta"].user)
        self.assertEqual(self.client.get('/feedback/').context['rows'][0]['detail_label'], "Xem Feedback")
        self.client.force_login(self.team["gv"].user)
        self.client.post(reverse('feedback:feedback_detail', args=[fb.pk]), {'approve': ''})
        self.assertEqual(self.client.get('/feedback/').context['rows'][0]['detail_label'], "Xem kết quả")
        self.assertEqual(list(self.client.get('/feedback/pending/').context['object_list']), [])

    def test_teacher_direct_grading_does_not_enter_approval_queue(self):
        from django.urls import reverse
        self.client.force_login(self.team["gv"].user)
        response = self.client.post(reverse('feedback:submission_review', args=[self.sub.pk]), {
            'save_feedback': 'approve', 'fb-content': 'Nhận xét chính thức', 'fb-score': '8.5',
        })
        self.assertEqual(response.status_code, 302)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.submission_status, 'REVIEWED')
        self.assertEqual(self.sub.feedbacks.get().feedback_status, 'APPROVED')
        self.assertEqual(list(self.client.get('/feedback/pending/').context['object_list']), [])

    def test_rejected_feedback_returns_to_ungraded_queue(self):
        fb = F.create_feedback(enrollment=self.ens[0], submission=self.sub, content="Draft",
                               performed_by=self.team["ta"].user, submit_for_review=True)
        F.reject_feedback(feedback=fb, performed_by=self.team["gv"].user)
        self.client.force_login(self.team["gv"].user)
        self.assertEqual(list(self.client.get('/feedback/pending/').context['object_list']), [])
        self.assertEqual(self.client.get('/feedback/').context['rows'][0]['detail_label'], 'Chấm bài')
        self.client.force_login(self.team["ta"].user)
        self.assertEqual([o.pk for o in self.client.get('/feedback/pending/?feedback_status=REJECTED').context['object_list']], [fb.pk])

    def test_queue_all_does_not_expose_other_classes(self):
        from apps.core.testing import make_staff
        outsider = make_staff('gv_other', 'TEACHER', 'TEACHER')
        F.create_feedback(enrollment=self.ens[0], submission=self.sub, content="Private", performed_by=self.team['gv'].user)
        self.client.force_login(outsider.user)
        for url in ('/feedback/', '/feedback/pending/'):
            self.assertEqual(list(self.client.get(url).context['object_list']), [])

    def test_review_queue_has_only_four_filter_options(self):
        from apps.learning.models import Submission, SubmissionStatus
        self.client.force_login(self.team["gv"].user)
        response = self.client.get('/feedback/')
        controls = response.context['filter_controls']
        self.assertEqual(controls, [('submission_status', 'Trạng thái', [
            ('PENDING', 'Chưa chấm'), ('REVIEWED', 'Đã chấm'),
            ('PENDING_FEEDBACK', 'Chờ duyệt Feedback')], '')])
        self.assertContains(response, '<option value="">Trạng thái: tất cả</option>', html=True)
        Submission.objects.filter(pk=self.sub.pk).update(submission_status=SubmissionStatus.LATE)
        response = self.client.get('/feedback/?submission_status=PENDING')
        self.assertEqual([o.pk for o in response.context['object_list']], [self.sub.pk])
        self.assertEqual(list(self.client.get('/feedback/?submission_status=REVIEWED').context['object_list']), [])
        self.assertEqual(list(self.client.get('/feedback/?submission_status=PENDING_FEEDBACK').context['object_list']), [])
