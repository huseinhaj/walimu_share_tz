from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from .models import Application, JobPost, SchoolHead


@admin.register(SchoolHead)
class SchoolHeadAdmin(admin.ModelAdmin):
    list_display = ("name", "school_name", "level", "location", "phone", "is_active", "link")
    list_filter = ("is_active", "level", "region")
    search_fields = ("name", "school_name", "phone", "email", "region", "district")
    readonly_fields = ("token", "created_at", "link")
    fieldsets = (
        ("Taarifa za mkuu", {"fields": ("name", "title", "phone", "email")}),
        ("Shule", {"fields": ("school_name", "level", "region", "district")}),
        ("Ufikiaji", {"fields": ("token", "link", "is_active", "notes")}),
        ("Muda", {"fields": ("created_at",)}),
    )

    @admin.display(description="Eneo")
    def location(self, obj):
        return obj.location_display or "—"

    @admin.display(description="Link ya mkuu")
    def link(self, obj):
        if not obj.pk:
            return "—"
        url = reverse("ajira:head_dashboard", args=[str(obj.token)])
        return format_html('<a href="{}" target="_blank">Fungua dashibodi ↗</a>', url)


class ApplicationInline(admin.TabularInline):
    model = Application
    extra = 0
    fields = (
        "full_name",
        "phone",
        "region",
        "district",
        "subjects",
        "status",
        "created_at",
    )
    readonly_fields = ("created_at",)
    can_delete = False
    show_change_link = True


@admin.register(JobPost)
class JobPostAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "subject_name",
        "school",
        "region",
        "employment_type",
        "status",
        "applicants",
        "expires_on",
    )
    list_filter = ("status", "subject_name", "employment_type", "region")
    search_fields = ("title", "subject_name", "school_head__school_name", "region", "district")
    list_select_related = ("school_head",)
    inlines = [ApplicationInline]
    date_hierarchy = "created_at"
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="Shule")
    def school(self, obj):
        return obj.school_head.school_name

    @admin.display(description="Waombaji")
    def applicants(self, obj):
        return obj.applicant_count


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "job",
        "phone",
        "location",
        "status",
        "created_at",
    )
    list_filter = ("status", "job_post__region", "region")
    search_fields = ("full_name", "phone", "email", "subjects", "job_post__title")
    list_select_related = ("job_post", "job_post__school_head")
    date_hierarchy = "created_at"
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="Tangazo")
    def job(self, obj):
        return f"{obj.job_post.title} — {obj.job_post.school_head.school_name}"

    @admin.display(description="Eneo")
    def location(self, obj):
        return obj.location_display or "—"
