from django.contrib import admin
from django.utils.html import format_html

from . import ai
from .models import (
    District,
    DownloadLog,
    MarkingScheme,
    Region,
    Resource,
    School,
    Subject,
    TeacherProfile,
)

admin.site.site_header = "WalimuShare TZ — Usimamizi"
admin.site.site_title = "WalimuShare TZ"
admin.site.index_title = "Dashboard ya msimamizi"


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ("name", "legacy_id")
    search_fields = ("name",)


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    list_display = ("name", "region", "legacy_id")
    list_filter = ("region",)
    search_fields = ("name", "region__name")


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ("name", "district", "level", "legacy_id")
    list_filter = ("district__region", "level")
    search_fields = ("name",)
    list_select_related = ("district", "district__region")


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "color_chip", "icon", "order", "is_active")
    list_editable = ("order", "is_active")
    search_fields = ("name", "code")
    prepopulated_fields = {"slug": ("name",)}

    @admin.display(description="Rangi")
    def color_chip(self, obj):
        return format_html(
            '<span style="display:inline-block;width:22px;height:22px;border-radius:6px;'
            'background:{};border:1px solid #e2e8f0"></span>',
            obj.color,
        )


class MarkingSchemeInline(admin.StackedInline):
    model = MarkingScheme
    extra = 0
    readonly_fields = (
        "status",
        "method",
        "model_used",
        "source_chars",
        "error",
        "generated_at",
        "created_at",
        "updated_at",
    )


@admin.register(TeacherProfile)
class TeacherProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "school_display", "district", "region", "is_verified", "shares")
    list_filter = ("is_verified", "region", "district__region")
    search_fields = ("full_name", "user__email", "school_name", "school__name")
    filter_horizontal = ("subjects_taught",)
    list_select_related = ("region", "district", "school")
    actions = ["verify_teachers"]

    @admin.display(description="Shule")
    def school_display(self, obj):
        return obj.school_display

    @admin.display(description="Shares")
    def shares(self, obj):
        return obj.approved_share_count

    @admin.action(description="Thibitisha walimu waliochaguliwa")
    def verify_teachers(self, request, queryset):
        queryset.update(is_verified=True)


@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "subject",
        "kind",
        "form",
        "teacher",
        "scheme_state",
        "status",
        "created_at",
    )
    list_filter = ("subject", "kind", "form", "status", "year")
    search_fields = ("title", "description", "teacher__full_name", "original_filename")
    list_select_related = ("subject", "teacher")
    inlines = [MarkingSchemeInline]
    actions = ["regenerate_marking_schemes"]
    date_hierarchy = "created_at"

    @admin.display(description="Marking scheme")
    def scheme_state(self, obj):
        scheme = getattr(obj, "marking_scheme", None)
        if not scheme:
            return "—"
        return scheme.get_status_display()

    @admin.action(description="Tengeneza upya marking scheme kwa AI")
    def regenerate_marking_schemes(self, request, queryset):
        count = 0
        for resource in queryset.filter(kind=Resource.Kind.PAPER):
            MarkingScheme.objects.get_or_create(resource=resource)
            ai.start_generation(resource.pk)
            count += 1
        self.message_user(request, f"AI imeanza kazi kwa papers {count}.")


@admin.register(MarkingScheme)
class MarkingSchemeAdmin(admin.ModelAdmin):
    list_display = ("resource", "status", "method", "model_used", "source_chars", "generated_at")
    list_filter = ("status", "method")
    search_fields = ("resource__title", "content")
    readonly_fields = ("created_at", "updated_at", "generated_at")


@admin.register(DownloadLog)
class DownloadLogAdmin(admin.ModelAdmin):
    list_display = ("resource", "profile", "created_at")
    list_filter = ("created_at",)
    search_fields = ("resource__title", "profile__full_name")
    date_hierarchy = "created_at"
