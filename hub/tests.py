import tempfile
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from hub import ai
from hub.models import (
    District,
    MarkingScheme,
    Region,
    Resource,
    Subject,
    TeacherProfile,
)


TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="walimu-share-tests-")


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class WalimuShareTests(TestCase):
    def setUp(self):
        self.region = Region.objects.create(name="Dar es Salaam", legacy_id=1)
        self.district = District.objects.create(
            name="Kinondoni", region=self.region, legacy_id=1
        )
        self.subject = Subject.objects.create(
            name="Chemistry",
            slug="chemistry",
            code="CHE",
            color="#059669",
            color_soft="#d1fae5",
            icon="flask",
        )

        self.user = User.objects.create_user(
            username="neema@example.com", email="neema@example.com", password="walimu123"
        )
        self.profile = TeacherProfile.objects.create(
            user=self.user,
            full_name="Neema Mwakyusa",
            region=self.region,
            district=self.district,
            school_name="Kilimanjaro Secondary",
        )
        self.other_user = User.objects.create_user(
            username="juma@example.com", email="juma@example.com", password="walimu123"
        )
        self.other_profile = TeacherProfile.objects.create(
            user=self.other_user,
            full_name="Juma Ally",
            region=self.region,
            district=self.district,
            school_name="Mtoni Secondary",
        )

    def make_resource(self, teacher, kind=Resource.Kind.NOTES, name="notes.txt", content=b"Mada: Atoms"):
        return Resource.objects.create(
            teacher=teacher,
            subject=self.subject,
            kind=kind,
            title=f"{kind.title()} test",
            form=Resource.Form.FORM_4,
            year=2026,
            file=SimpleUploadedFile(name, content, content_type="text/plain"),
            original_filename=name,
            file_size=len(content),
            file_ext=name.rsplit(".", 1)[-1],
        )

    def unlock(self, teacher):
        for index in range(3):
            self.make_resource(teacher, name=f"unlock-{index}.txt")

    def test_landing_and_subject_pages_render_with_locked_resource(self):
        self.make_resource(self.other_profile)
        response = self.client.get(reverse("hub:landing"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Imefungwa")

        response = self.client.get(reverse("hub:subject_detail", args=[self.subject.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Chemistry")

    def test_gating_blocks_until_three_published_shares(self):
        self.assertFalse(self.profile.is_unlocked)
        self.assertEqual(self.profile.shares_needed, 3)

        self.unlock(self.profile)
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.is_unlocked)
        self.assertEqual(self.profile.shares_needed, 0)

    def test_owner_can_download_but_locked_teacher_is_redirected(self):
        resource = self.make_resource(self.other_profile)

        owner_client = Client()
        owner_client.login(username=self.other_user.username, password="walimu123")
        response = owner_client.get(reverse("hub:resource_file", args=[resource.pk]))
        self.assertEqual(response.status_code, 200)
        response.close()

        locked_client = Client()
        locked_client.login(username=self.user.username, password="walimu123")
        response = locked_client.get(reverse("hub:resource_file", args=[resource.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("hub:unlock"), response["Location"])

    def test_upload_notes_publishes_without_starting_ai(self):
        self.client.login(username=self.user.username, password="walimu123")
        with patch("hub.views.ai.start_generation") as start_generation:
            response = self.client.post(
                reverse("hub:resource_create"),
                {
                    "kind": Resource.Kind.NOTES,
                    "title": "Atoms notes",
                    "subject": self.subject.pk,
                    "form": Resource.Form.FORM_4,
                    "year": 2026,
                    "file": SimpleUploadedFile("atoms.txt", b"Atom ni...", content_type="text/plain"),
                },
            )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(start_generation.called)
        self.assertEqual(self.profile.resources.count(), 1)
        self.assertFalse(MarkingScheme.objects.exists())

    def test_paper_upload_creates_pending_scheme(self):
        self.client.login(username=self.user.username, password="walimu123")
        with patch("hub.views.ai.start_generation") as start_generation:
            response = self.client.post(
                reverse("hub:resource_create"),
                {
                    "kind": Resource.Kind.PAPER,
                    "title": "Chemistry mock",
                    "subject": self.subject.pk,
                    "form": Resource.Form.FORM_4,
                    "year": 2026,
                    "file": SimpleUploadedFile("mock.txt", b"1. State Ohm's law.", content_type="text/plain"),
                },
            )
        self.assertEqual(response.status_code, 302)
        resource = self.profile.resources.get()
        self.assertEqual(resource.marking_scheme.status, MarkingScheme.Status.PENDING)
        start_generation.assert_called_once_with(resource.pk)

    @override_settings(AI_ENABLED=True, OPENROUTER_API_KEY="", GOOGLE_API_KEY="")
    def test_ai_generation_falls_back_to_offline_scheme(self):
        resource = self.make_resource(
            self.profile,
            kind=Resource.Kind.PAPER,
            name="paper.txt",
            content=b"1. Define valency. (2 marks)\n2. Balance the equation. (3 marks)",
        )
        MarkingScheme.objects.create(resource=resource, status=MarkingScheme.Status.PENDING)

        ai.run_generation(resource.pk)
        resource.refresh_from_db()
        scheme = resource.marking_scheme
        self.assertEqual(scheme.status, MarkingScheme.Status.READY)
        self.assertTrue(scheme.content)
        self.assertIn("Marking Scheme", scheme.content)

    def test_bridge_sync_creates_teacher_profile(self):
        response = self.client.post(
            reverse("hub:bridge_teacher_sync"),
            data={
                "email": "bridge@example.com",
                "full_name": "Bridge Teacher",
                "region": self.region.name,
                "district": self.district.name,
                "school": "Kilimanjaro Secondary",
            },
            content_type="application/json",
            HTTP_X_BRIDGE_TOKEN="dev-bridge-token-change-me",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(TeacherProfile.objects.filter(full_name="Bridge Teacher").exists())

    def test_health_and_geo_apis(self):
        self.assertEqual(self.client.get(reverse("hub:health")).status_code, 200)
        districts = self.client.get(reverse("hub:api_districts"), {"region": self.region.pk})
        self.assertEqual(districts.json()["districts"][0]["name"], "Kinondoni")
        schools = self.client.get(reverse("hub:api_schools"), {"district": self.district.pk})
        self.assertEqual(schools.status_code, 200)
        self.assertIsInstance(schools.json()["schools"], list)
