import uuid
from datetime import timedelta

from django.db import models
from django.urls import NoReverseMatch, reverse
from django.utils import timezone


def default_expiry():
    return timezone.localdate() + timedelta(days=7)


class SchoolHead(models.Model):
    """Mkuu wa shule anayepokea link ya kipekee (bila kujisajili)."""

    class Level(models.TextChoices):
        PRIMARY = "primary", "Shule ya Msingi"
        SECONDARY = "secondary", "Shule ya Sekondari"
        COMBINED = "combined", "Msingi na Sekondari"
        OTHER = "other", "Nyingine"

    name = models.CharField("Jina la mkuu", max_length=150)
    title = models.CharField("Cheo", max_length=80, default="Mkuu wa Shule")
    phone = models.CharField("Namba ya simu", max_length=20)
    email = models.EmailField("Barua pepe", blank=True, default="")
    school_name = models.CharField("Jina la shule", max_length=200)
    level = models.CharField(
        "Ngazi", max_length=20, choices=Level.choices, default=Level.PRIMARY
    )
    region = models.CharField("Mkoa", max_length=100)
    district = models.CharField("Wilaya", max_length=120, blank=True, default="")
    token = models.UUIDField(
        default=uuid.uuid4, unique=True, editable=False, db_index=True
    )
    is_active = models.BooleanField("Anaweza kutumia mfumo", default=True)
    notes = models.TextField("Maelezo ya ndani", blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["school_name", "name"]
        verbose_name = "Mkuu wa shule"
        verbose_name_plural = "Wakuu wa shule"

    def __str__(self):
        return f"{self.name} — {self.school_name}"

    def get_absolute_url(self):
        return reverse("ajira:head_dashboard", args=[str(self.token)])

    @property
    def location_display(self):
        return " • ".join(part for part in [self.district, self.region] if part)

    @property
    def open_posts_count(self):
        return self.job_posts.filter(status=JobPost.Status.ACTIVE).count()


class JobPost(models.Model):
    """Tangazo la ajira la mkuu wa shule."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Rasimu"
        ACTIVE = "active", "Wazi"
        CLOSED = "closed", "Imefungwa"
        FILLED = "filled", "Imejazwa"

    class EmploymentType(models.TextChoices):
        TEMPORARY = "temporary", "Muda mfupi (Temporary)"
        FULL_TIME = "full_time", "Kudumu"
        PART_TIME = "part_time", "Muda wa kujitolea"
        VOLUNTEER = "volunteer", "Kujitolea"

    class SalaryPeriod(models.TextChoices):
        MONTH = "month", "kwa mwezi"
        WEEK = "week", "kwa wiki"
        DAY = "day", "kwa siku"
        TERM = "term", "kwa muhula"

    school_head = models.ForeignKey(
        SchoolHead, on_delete=models.CASCADE, related_name="job_posts"
    )
    title = models.CharField("Kichwa cha tangazo", max_length=200)
    subject_name = models.CharField("Somo", max_length=80)
    subject_slug = models.SlugField(max_length=90, blank=True, default="")
    level = models.CharField(
        "Ngazi", max_length=20, choices=SchoolHead.Level.choices, default=SchoolHead.Level.PRIMARY
    )
    classes = models.CharField("Madarasa", max_length=120, blank=True, default="")
    region = models.CharField("Mkoa", max_length=100)
    district = models.CharField("Wilaya", max_length=120, blank=True, default="")
    employment_type = models.CharField(
        "Aina ya ajira",
        max_length=20,
        choices=EmploymentType.choices,
        default=EmploymentType.TEMPORARY,
    )
    salary_min = models.PositiveIntegerField("Mshahara wa chini", null=True, blank=True)
    salary_max = models.PositiveIntegerField("Mshahara wa juu", null=True, blank=True)
    salary_period = models.CharField(
        "Kipindi cha mshahara",
        max_length=10,
        choices=SalaryPeriod.choices,
        default=SalaryPeriod.MONTH,
    )
    start_date = models.DateField("Tarehe ya kuanza", null=True, blank=True)
    description = models.TextField("Maelezo", blank=True, default="")
    requirements = models.TextField("Mahitaji / sifa", blank=True, default="")
    status = models.CharField(
        "Hali", max_length=12, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )
    max_applicants = models.PositiveIntegerField("Kikomo cha waombaji", default=15)
    expires_on = models.DateField("Linafungwa tarehe", default=default_expiry)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Tangazo la ajira"
        verbose_name_plural = "Matangazo ya ajira"
        indexes = [
            models.Index(fields=["status", "region"]),
            models.Index(fields=["subject_name"]),
        ]

    def __str__(self):
        return f"{self.title} — {self.school_head.school_name}"

    def get_absolute_url(self):
        return reverse("ajira:job_detail", args=[self.pk])

    @property
    def is_expired(self):
        return bool(self.expires_on and self.expires_on < timezone.localdate())

    @property
    def is_open(self):
        return self.status == self.Status.ACTIVE and not self.is_expired

    @property
    def applicant_count(self):
        return self.applications.exclude(status=Application.Status.WITHDRAWN).count()

    @property
    def is_full(self):
        return self.applicant_count >= self.max_applicants

    @property
    def can_receive_applications(self):
        return self.is_open and not self.is_full

    @property
    def salary_display(self):
        low, high = self.salary_min, self.salary_max
        if low and high:
            amount = f"{low:,} – {high:,}/="
        elif high:
            amount = f"Hadi {high:,}/="
        elif low:
            amount = f"Kuanzia {low:,}/="
        else:
            amount = "Kujadiliana"
        return f"{amount} {self.get_salary_period_display()}"

    @property
    def subject_hub_url(self):
        if not self.subject_slug:
            return ""
        try:
            return reverse("hub:subject_detail", args=[self.subject_slug])
        except NoReverseMatch:
            return ""

    @property
    def school_name(self):
        return self.school_head.school_name

    @property
    def location_display(self):
        return " • ".join(part for part in [self.district, self.region] if part)


class Application(models.Model):
    """Ombi la mwalimu kwa tangazo. Taarifa za mwalimu zimehifadhiwa kama snapshot."""

    class Status(models.TextChoices):
        NEW = "new", "Jipya"
        SHORTLISTED = "shortlisted", "Amechaguliwa kwa mahojiano"
        HIRED = "hired", "Ameajiriwa"
        REJECTED = "rejected", "Hakuchaguliwa"
        WITHDRAWN = "withdrawn", "Ameondoa ombi"

    job_post = models.ForeignKey(
        JobPost, on_delete=models.CASCADE, related_name="applications"
    )
    # teacher_profile_id ni ID ya TeacherProfile kwenye database ya WalimuShare.
    # Haina ForeignKey kwa sababu database mbili ni huru.
    teacher_profile_id = models.PositiveBigIntegerField(db_index=True)
    user_id = models.PositiveBigIntegerField(null=True, blank=True)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    region = models.CharField(max_length=100, blank=True, default="")
    district = models.CharField(max_length=120, blank=True, default="")
    subjects = models.CharField(max_length=255, blank=True, default="")
    qualifications = models.CharField(max_length=255, blank=True, default="")
    experience_years = models.PositiveSmallIntegerField(null=True, blank=True)
    message = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.NEW, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Ombi la mwalimu"
        verbose_name_plural = "Maombi ya walimu"
        constraints = [
            models.UniqueConstraint(
                fields=["job_post", "teacher_profile_id"],
                name="unique_application_per_teacher_job",
            )
        ]

    def __str__(self):
        return f"{self.full_name} → {self.job_post.title}"

    @property
    def location_display(self):
        return " • ".join(part for part in [self.district, self.region] if part)
