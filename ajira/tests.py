from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from hub.models import District, Region, Subject, TeacherProfile

from .models import Application, JobPost, SchoolHead


class AjiraBaseTestCase(TestCase):
    databases = {"default", "ajira"}

    def setUp(self):
        self.region = Region.objects.create(name="Dodoma")
        self.district = District.objects.create(name="Mpwapwa", region=self.region)
        self.subject = Subject.objects.create(name="Hesabu")

        self.user = User.objects.create_user(
            username="mwalimu@example.com",
            email="mwalimu@example.com",
            password="walimu12345",
        )
        self.profile = TeacherProfile.objects.create(
            user=self.user,
            full_name="Juma Mwalimu",
            phone="0712345678",
            region=self.region,
            district=self.district,
            bio="Diploma ya Ualimu",
        )
        self.profile.subjects_taught.add(self.subject)

        self.head = SchoolHead.objects.create(
            name="Neema Mkuu",
            school_name="Shule ya Msingi Mwangaza",
            region="Dodoma",
            district="Mpwapwa",
            phone="0755555555",
        )
        self.job = JobPost.objects.create(
            school_head=self.head,
            title="Mwalimu wa Hesabu",
            subject_name="Hesabu",
            subject_slug="hesabu",
            classes="Darasa la 5 - 7",
            region="Dodoma",
            district="Mpwapwa",
            description="Mwalimu mwenye uzoefu wa CBT.",
            status=JobPost.Status.ACTIVE,
            expires_on=timezone.localdate() + timedelta(days=5),
            max_applicants=3,
        )


class PublicJobTests(AjiraBaseTestCase):
    def test_job_list_shows_active_post(self):
        response = self.client.get(reverse("ajira:job_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Mwalimu wa Hesabu")
        self.assertContains(response, "Shule ya Msingi Mwangaza")

    def test_expired_job_is_hidden_from_list(self):
        self.job.expires_on = timezone.localdate() - timedelta(days=1)
        self.job.save(update_fields=["expires_on"])
        response = self.client.get(reverse("ajira:job_list"))
        self.assertNotContains(response, "Mwalimu wa Hesabu")

    def test_job_detail_is_public(self):
        response = self.client.get(self.job.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Shule ya Msingi Mwangaza")


class ApplyTests(AjiraBaseTestCase):
    def test_apply_requires_login(self):
        response = self.client.post(
            reverse("ajira:apply_job", args=[self.job.pk]), {"confirm": "on"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("hub:login"), response["Location"])
        self.assertEqual(Application.objects.count(), 0)

    def test_logged_in_teacher_can_apply(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("ajira:apply_job", args=[self.job.pk]),
            {"confirm": "on", "message": "Niko tayari kuanza kesho."},
        )
        self.assertEqual(response.status_code, 302)
        application = Application.objects.get()
        self.assertEqual(application.teacher_profile_id, self.profile.pk)
        self.assertEqual(application.full_name, "Juma Mwalimu")
        self.assertEqual(application.phone, "0712345678")
        self.assertEqual(application.region, "Dodoma")
        self.assertIn("Hesabu", application.subjects)
        self.assertEqual(application.status, Application.Status.NEW)

    def test_duplicate_application_is_prevented(self):
        self.client.force_login(self.user)
        url = reverse("ajira:apply_job", args=[self.job.pk])
        self.client.post(url, {"confirm": "on"})
        self.client.post(url, {"confirm": "on"})
        self.assertEqual(Application.objects.count(), 1)

    def test_closed_job_rejects_application(self):
        self.job.status = JobPost.Status.CLOSED
        self.job.save(update_fields=["status"])
        self.client.force_login(self.user)
        self.client.post(
            reverse("ajira:apply_job", args=[self.job.pk]), {"confirm": "on"}
        )
        self.assertEqual(Application.objects.count(), 0)

    def test_full_job_rejects_application(self):
        self.job.max_applicants = 1
        self.job.save(update_fields=["max_applicants"])
        Application.objects.create(
            job_post=self.job,
            teacher_profile_id=999,
            full_name="Mwalimu Mwingine",
        )
        self.client.force_login(self.user)
        self.client.post(
            reverse("ajira:apply_job", args=[self.job.pk]), {"confirm": "on"}
        )
        self.assertEqual(Application.objects.count(), 1)

    def test_teacher_can_reapply_after_withdrawing(self):
        self.client.force_login(self.user)
        url = reverse("ajira:apply_job", args=[self.job.pk])
        self.client.post(url, {"confirm": "on"})
        application = Application.objects.get()
        application.status = Application.Status.WITHDRAWN
        application.save(update_fields=["status"])
        self.client.post(url, {"confirm": "on", "message": "Nimerudi tena."})
        self.assertEqual(Application.objects.count(), 1)
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.NEW)
        self.assertEqual(application.message, "Nimerudi tena.")

    def test_teacher_can_withdraw_application(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse("ajira:apply_job", args=[self.job.pk]), {"confirm": "on"}
        )
        application = Application.objects.get()
        response = self.client.post(
            reverse("ajira:withdraw_application", args=[application.pk])
        )
        self.assertEqual(response.status_code, 302)
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.WITHDRAWN)


class HeadDashboardTests(AjiraBaseTestCase):
    def test_head_dashboard_uses_token(self):
        response = self.client.get(
            reverse("ajira:head_dashboard", args=[str(self.head.token)])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Shule ya Msingi Mwangaza")

    def test_wrong_token_is_not_found(self):
        response = self.client.get(
            reverse("ajira:head_dashboard", args=["00000000-0000-0000-0000-000000000000"])
        )
        self.assertEqual(response.status_code, 404)

    def test_head_sees_applicant_contact_and_can_hire(self):
        Application.objects.create(
            job_post=self.job,
            teacher_profile_id=self.profile.pk,
            full_name="Juma Mwalimu",
            phone="0712345678",
            email="mwalimu@example.com",
            region="Dodoma",
            district="Mpwapwa",
            subjects="Hesabu",
        )
        application = Application.objects.get()
        detail_url = reverse(
            "ajira:head_job_detail", args=[str(self.head.token), self.job.pk]
        )
        response = self.client.get(detail_url)
        self.assertContains(response, "0712345678")

        response = self.client.post(
            reverse(
                "ajira:head_application_action",
                args=[str(self.head.token), application.pk, "hire"],
            )
        )
        self.assertEqual(response.status_code, 302)
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.HIRED)

    def test_head_cannot_act_on_another_heads_application(self):
        other_head = SchoolHead.objects.create(
            name="Mkuu Mwingine",
            school_name="Shule Nyingine",
            region="Dodoma",
            phone="0700000000",
        )
        application = Application.objects.create(
            job_post=self.job,
            teacher_profile_id=self.profile.pk,
            full_name="Juma Mwalimu",
        )
        response = self.client.post(
            reverse(
                "ajira:head_application_action",
                args=[str(other_head.token), application.pk, "hire"],
            )
        )
        self.assertEqual(response.status_code, 404)
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.NEW)

    def test_head_can_create_job_post(self):
        response = self.client.post(
            reverse("ajira:head_job_create", args=[str(self.head.token)]),
            {
                "subject": self.subject.slug,
                "title": "Mwalimu wa Hesabu wa Form I",
                "level": "secondary",
                "classes": "Form I - IV",
                "region": "Dodoma",
                "district": "Mpwapwa",
                "employment_type": "temporary",
                "salary_period": "month",
                "salary_min": "250000",
                "salary_max": "350000",
                "max_applicants": "10",
                "expires_on": (timezone.localdate() + timedelta(days=7)).isoformat(),
                "description": "Nafasi ya muda.",
            },
        )
        self.assertEqual(response.status_code, 302)
        job = JobPost.objects.get(title="Mwalimu wa Hesabu wa Form I")
        self.assertEqual(job.school_head, self.head)
        self.assertEqual(job.subject_name, "Hesabu")
        self.assertEqual(job.status, JobPost.Status.ACTIVE)
