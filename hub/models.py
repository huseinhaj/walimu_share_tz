import os
import uuid
from pathlib import Path

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _


class Region(models.Model):
    name = models.CharField(max_length=100, unique=True)
    legacy_id = models.PositiveIntegerField(null=True, blank=True, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class District(models.Model):
    name = models.CharField(max_length=120)
    region = models.ForeignKey(Region, on_delete=models.CASCADE, related_name="districts")
    legacy_id = models.PositiveIntegerField(null=True, blank=True, unique=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["name", "region"], name="unique_district_per_region")
        ]

    def __str__(self):
        return f"{self.name} — {self.region.name}"


class School(models.Model):
    name = models.CharField(max_length=200)
    district = models.ForeignKey(District, on_delete=models.CASCADE, related_name="schools")
    legacy_id = models.PositiveIntegerField(null=True, blank=True, unique=True)
    level = models.CharField(max_length=30, blank=True, default="")

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["name"])]

    def __str__(self):
        return self.name


class Subject(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    code = models.CharField(max_length=10, blank=True, default="")
    color = models.CharField(max_length=9, default="#2563eb")
    color_soft = models.CharField(max_length=9, default="#dbeafe")
    icon = models.CharField(max_length=40, default="book")
    tagline = models.CharField(max_length=160, blank=True, default="")
    description = models.TextField(blank=True, default="")
    forms = models.CharField(max_length=20, default="1,2,3,4")
    order = models.PositiveIntegerField(default=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    @property
    def url(self):
        return reverse("hub:subject_detail", args=[self.slug])

    @property
    def forms_list(self):
        return [f.strip() for f in self.forms.split(",") if f.strip()]


def resource_upload_path(instance, filename):
    ext = Path(filename).suffix.lower()
    safe = slugify(Path(filename).stem)[:60] or "resource"
    return f"resources/{instance.subject.slug}/{uuid.uuid4().hex[:10]}_{safe}{ext}"


class TeacherProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="teacher_profile"
    )
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, blank=True, default="")
    region = models.ForeignKey(Region, on_delete=models.SET_NULL, null=True, blank=True)
    district = models.ForeignKey(District, on_delete=models.SET_NULL, null=True, blank=True)
    school = models.ForeignKey(School, on_delete=models.SET_NULL, null=True, blank=True)
    school_name = models.CharField(
        max_length=200,
        blank=True,
        default="",
        help_text="Tumia hii kama shule yako haipo kwenye orodha.",
    )
    subjects_taught = models.ManyToManyField(Subject, blank=True, related_name="teachers")
    bio = models.CharField(max_length=220, blank=True, default="")
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.full_name} ({self.school_display})"

    @property
    def school_display(self):
        if self.school_id:
            return self.school.name
        return self.school_name or "Shule haijatajwa"

    @property
    def district_display(self):
        return self.district.name if self.district_id else "Wilaya haijatajwa"

    @property
    def region_display(self):
        return self.region.name if self.region_id else "Mkoa haujatajwa"

    @property
    def location_display(self):
        parts = [self.district_display, self.region_display]
        return " • ".join(parts)

    @property
    def initials(self):
        bits = [b for b in self.full_name.split() if b]
        if not bits:
            return "WT"
        if len(bits) == 1:
            return bits[0][:2].upper()
        return (bits[0][0] + bits[-1][0]).upper()

    @property
    def approved_share_count(self):
        return self.resources.filter(status=Resource.Status.PUBLISHED).count()

    @property
    def shares_needed(self):
        if settings.REQUIRED_SHARES <= 0:
            return 0
        return max(0, settings.REQUIRED_SHARES - self.approved_share_count)

    @property
    def is_unlocked(self):
        # Maktaba ni huria: kushare ni hiari, si sharti la kuona papers na notes.
        if settings.REQUIRED_SHARES <= 0:
            return True
        return self.approved_share_count >= settings.REQUIRED_SHARES

    @property
    def unlock_percent(self):
        if settings.REQUIRED_SHARES <= 0:
            return 100
        return min(100, round(self.approved_share_count * 100 / settings.REQUIRED_SHARES))

    def can_view(self, resource):
        return True


class Resource(models.Model):
    class Kind(models.TextChoices):
        PAPER = "paper", _("Mtihani / Paper")
        NOTES = "notes", _("Notes")
        PRACTICAL = "practical", _("Praktikali")
        BOOK = "book", _("Kitabu / Mwongozo")
        OTHER = "other", _("Nyingine")

    class Status(models.TextChoices):
        PUBLISHED = "published", _("Imechapishwa")
        HIDDEN = "hidden", _("Imefichwa")
        FLAGGED = "flagged", _("Imeripotiwa")

    class Form(models.TextChoices):
        FORM_1 = "1", _("Form I")
        FORM_2 = "2", _("Form II")
        FORM_3 = "3", _("Form III")
        FORM_4 = "4", _("Form IV")
        ALL = "all", _("Form I – IV")

    class Term(models.TextChoices):
        FIRST = "first", _("Muhula wa Kwanza")
        SECOND = "second", _("Muhula wa Pili")
        ANNUAL = "annual", _("Mwaka mzima")

    class ExamType(models.TextChoices):
        MONTHLY = "monthly", _("Mtihani wa Mwezi")
        MIDTERM = "midterm", _("Midterm")
        TERMINAL = "terminal", _("Mtihani wa Muhula")
        ANNUAL = "annual", _("Mtihani wa Mwaka")
        MOCK = "mock", _("Mock")
        NECTA = "necta", _("NECTA / Taifa")
        OTHER = "other", _("Nyingine")

    teacher = models.ForeignKey(
        TeacherProfile, on_delete=models.CASCADE, related_name="resources"
    )
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="resources")
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.PAPER)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    form = models.CharField(max_length=5, choices=Form.choices, default=Form.FORM_4)
    year = models.PositiveIntegerField(null=True, blank=True)
    term = models.CharField(max_length=10, choices=Term.choices, blank=True, default="")
    exam_type = models.CharField(
        max_length=20, choices=ExamType.choices, blank=True, default=""
    )
    file = models.FileField(upload_to=resource_upload_path)
    original_filename = models.CharField(max_length=255, blank=True, default="")
    file_size = models.PositiveBigIntegerField(default=0)
    file_ext = models.CharField(max_length=10, blank=True, default="")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PUBLISHED)
    download_count = models.PositiveIntegerField(default=0)
    view_count = models.PositiveIntegerField(default=0)
    # Chimbuko la resource zilizoingizwa kiotomatiki kutoka mifumo mingine.
    source_name = models.CharField(max_length=80, blank=True, default="", db_index=True)
    source_url = models.URLField(max_length=500, blank=True, default="")
    external_id = models.CharField(max_length=160, blank=True, default="", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-year", "-created_at"]
        indexes = [
            models.Index(fields=["subject", "kind", "status"]),
            models.Index(fields=["created_at"]),
            models.Index(fields=["year"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["source_name", "external_id"],
                condition=~models.Q(external_id=""),
                name="unique_external_resource_per_source",
            )
        ]

    def __str__(self):
        return f"{self.title} — {self.subject.name}"

    def get_absolute_url(self):
        return reverse("hub:resource_detail", args=[self.pk])

    @property
    def teacher_name(self):
        return self.teacher.full_name

    @property
    def school_name(self):
        return self.teacher.school_display

    @property
    def district_name(self):
        return self.teacher.district_display

    @property
    def region_name(self):
        return self.teacher.region_display

    @property
    def file_extension(self):
        if self.file_ext:
            return self.file_ext.lstrip(".").upper()
        return Path(self.file.name).suffix.lstrip(".").upper()

    @property
    def is_pdf(self):
        return self.file_extension == "PDF"

    @property
    def is_image(self):
        return self.file_extension in {"PNG", "JPG", "JPEG", "WEBP"}

    @property
    def kind_label(self):
        return self.get_kind_display()

    @property
    def form_label(self):
        return self.get_form_display()

    def is_locked_for(self, profile):
        if not profile or not getattr(profile, "pk", None):
            return True
        return not profile.can_view(self)

    @property
    def effective_year(self):
        return self.year or timezone.localdate(self.created_at).year

    @property
    def is_current(self):
        """Resource ya sasa: mwaka wake uko ndani ya kipindi kilichowekwa."""
        span = max(1, int(getattr(settings, "CURRENT_YEARS", 2)))
        return self.effective_year >= timezone.now().year - (span - 1)

    def marking_scheme_status(self):
        scheme = getattr(self, "marking_scheme", None)
        return scheme.status if scheme else None


class MarkingScheme(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", _("Inasubiri")
        GENERATING = "generating", _("AI inatengeneza")
        READY = "ready", _("Tayari")
        FAILED = "failed", _("Imeshindikana")

    resource = models.OneToOneField(
        Resource, on_delete=models.CASCADE, related_name="marking_scheme"
    )
    content = models.TextField(blank=True, default="")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    method = models.CharField(max_length=40, blank=True, default="")
    model_used = models.CharField(max_length=80, blank=True, default="")
    source_chars = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True, default="")
    generated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Marking scheme — {self.resource.title}"

    @property
    def is_ready(self):
        return self.status == self.Status.READY and bool(self.content.strip())


class DownloadLog(models.Model):
    resource = models.ForeignKey(Resource, on_delete=models.CASCADE, related_name="downloads")
    profile = models.ForeignKey(
        TeacherProfile, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
