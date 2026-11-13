import tempfile
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from hub import ai
from hub.ingestion import sync_sources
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
        self.physics = Subject.objects.create(
            name="Physics", slug="physics", code="PHY", icon="atom"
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
        self.profile.subjects_taught.set([self.subject])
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
        self.other_profile.subjects_taught.set([self.subject])

    def make_resource(
        self,
        teacher,
        kind=Resource.Kind.NOTES,
        name="notes.txt",
        content=b"Mada: Atoms",
        subject=None,
        year=2026,
    ):
        return Resource.objects.create(
            teacher=teacher,
            subject=subject or self.subject,
            kind=kind,
            title=f"{kind.title()} {name}",
            form=Resource.Form.FORM_4,
            year=year,
            file=SimpleUploadedFile(name, content, content_type="text/plain"),
            original_filename=name,
            file_size=len(content),
            file_ext=name.rsplit(".", 1)[-1],
        )

    def test_landing_and_subject_pages_render_for_everyone(self):
        self.make_resource(self.other_profile)
        response = self.client.get(reverse("hub:landing"))
        self.assertEqual(response.status_code, 200)

        response = self.client.get(reverse("hub:subject_detail", args=[self.subject.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Chemistry")
        self.assertNotContains(response, "Imefungwa")

    def test_library_is_open_without_sharing(self):
        self.assertTrue(self.profile.is_unlocked)
        self.assertEqual(self.profile.shares_needed, 0)

        resource = self.make_resource(self.other_profile)
        client = Client()
        client.login(username=self.user.username, password="walimu123")
        response = client.get(reverse("hub:resource_file", args=[resource.pk]))
        self.assertEqual(response.status_code, 200)
        response.close()

    def test_anonymous_download_redirects_to_login_not_unlock(self):
        resource = self.make_resource(self.other_profile)
        response = self.client.get(reverse("hub:resource_download", args=[resource.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("hub:login"), response["Location"])

    def test_registration_requires_at_least_one_subject(self):
        payload = {
            "full_name": "Mwalimu Mpya",
            "email": "mpya@example.com",
            "region": self.region.pk,
            "district": self.district.pk,
            "school_name": "Shule Mpya",
            "password1": "nywila-ndefu-1",
            "password2": "nywila-ndefu-1",
            "terms": "on",
        }
        response = self.client.post(reverse("hub:register"), payload)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email="mpya@example.com").exists())

        payload["subjects"] = [self.physics.pk]
        response = self.client.post(reverse("hub:register"), payload)
        self.assertEqual(response.status_code, 302)
        profile = TeacherProfile.objects.get(user__email="mpya@example.com")
        self.assertEqual(list(profile.subjects_taught.all()), [self.physics])

    def test_dashboard_shows_only_my_subjects_and_colleagues(self):
        chemistry_notes = self.make_resource(self.other_profile, name="chem-notes.txt")
        physics_notes = self.make_resource(
            self.other_profile, name="phy-notes.txt", subject=self.physics
        )
        client = Client()
        client.login(username=self.user.username, password="walimu123")
        response = client.get(reverse("hub:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, chemistry_notes.title)
        self.assertNotContains(response, physics_notes.title)
        self.assertContains(response, "Juma Ally")
        self.assertEqual(list(response.context["subjects"]), [self.subject])

    def test_subject_detail_hides_old_years_by_default(self):
        current = self.make_resource(
            self.other_profile, name="current.txt", year=timezone.now().year
        )
        old = self.make_resource(self.other_profile, name="old.txt", year=2001)
        response = self.client.get(reverse("hub:subject_detail", args=[self.subject.slug]))
        self.assertContains(response, current.title)
        self.assertNotContains(response, old.title)

        response = self.client.get(
            reverse("hub:subject_detail", args=[self.subject.slug]), {"scope": "all"}
        )
        self.assertContains(response, old.title)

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


class _FakeResponse:
    def __init__(self, payload=None, content=b""):
        self.payload = payload
        self.content = content

    def json(self):
        return self.payload

    def iter_content(self, chunk_size=65536):
        yield self.content

    def raise_for_status(self):
        return None


@override_settings(
    MEDIA_ROOT=TEST_MEDIA_ROOT,
    ALLOWED_UPLOAD_EXTENSIONS=[".pdf"],
    CURRENT_YEARS=2,
)
class IngestionTests(TestCase):
    def setUp(self):
        self.subject = Subject.objects.create(
            name="Chemistry", slug="chemistry", code="CHE", icon="flask"
        )

    def _feed(self, year, external_id="necta-1"):
        return {
            "resources": [
                {
                    "id": external_id,
                    "title": f"Chemistry Paper 1 — {year}",
                    "subject": "Chemistry",
                    "kind": "paper",
                    "form": "4",
                    "year": year,
                    "exam_type": "necta",
                    "url": "https://maktaba.example/chem.pdf",
                }
            ]
        }

    def test_imports_current_papers_and_dedupes(self):
        feed = self._feed(timezone.now().year)
        with patch("hub.ingestion.requests.get") as get:
            get.side_effect = [
                _FakeResponse(payload=feed),
                _FakeResponse(content=b"%PDF-1.4 test"),
            ]
            stats = sync_sources([{"name": "NECTA", "url": "https://feed.example/"}])
        self.assertEqual(stats["created"], 1)
        resource = Resource.objects.get()
        self.assertEqual(resource.source_name, "NECTA")
        self.assertEqual(resource.external_id, "necta-1")
        self.assertTrue(resource.is_current)

        with patch("hub.ingestion.requests.get") as get:
            get.return_value = _FakeResponse(payload=feed)
            stats = sync_sources([{"name": "NECTA", "url": "https://feed.example/"}])
        self.assertEqual(stats["exists"], 1)
        self.assertEqual(Resource.objects.count(), 1)

    def test_skips_older_papers_unless_all_years(self):
        feed = self._feed(2001, external_id="old-1")
        with patch("hub.ingestion.requests.get") as get:
            get.return_value = _FakeResponse(payload=feed)
            stats = sync_sources([{"name": "NECTA", "url": "https://feed.example/"}])
        self.assertEqual(stats["created"], 0)
        self.assertEqual(stats["skipped"], 1)
        self.assertFalse(Resource.objects.exists())

        with patch("hub.ingestion.requests.get") as get:
            get.side_effect = [
                _FakeResponse(payload=feed),
                _FakeResponse(content=b"%PDF-1.4 old"),
            ]
            stats = sync_sources(
                [{"name": "NECTA", "url": "https://feed.example/"}], all_years=True
            )
        self.assertEqual(stats["created"], 1)
        self.assertEqual(Resource.objects.get().year, 2001)
