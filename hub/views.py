import json
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.db.models import Count, Q
from django.http import (
    FileResponse,
    Http404,
    HttpResponse,
    JsonResponse,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import ai
from .forms import RegistrationForm, ResourceForm, StyledAuthenticationForm, TeacherProfileForm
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


def _profile_for(user):
    profile = getattr(user, "teacher_profile", None)
    if profile:
        return profile
    if not user.is_authenticated:
        return None
    profile = TeacherProfile.objects.create(
        user=user,
        full_name=user.get_full_name() or user.get_username().split("@")[0],
    )
    return profile


def _can_access(profile, resource):
    """Maktaba ni huria kwa walimu walioingia; kushare si sharti."""
    if profile is None:
        return False
    return resource.status != Resource.Status.HIDDEN or resource.teacher_id == profile.pk


def _current_years():
    span = max(1, int(getattr(settings, "CURRENT_YEARS", 2)))
    year = timezone.now().year
    return list(range(year, year - span, -1))


def _current_resources(queryset):
    """Chuja papers/notes za sasa (mwaka wa sasa na miaka iliyopita karibu)."""
    years = _current_years()
    return queryset.filter(
        Q(year__in=years) | Q(year__isnull=True, created_at__year__gte=min(years))
    )


def landing(request):
    if request.user.is_authenticated:
        return redirect("hub:dashboard")
    subjects = Subject.objects.filter(is_active=True).annotate(
        resource_count=Count("resources", filter=Q(resources__status=Resource.Status.PUBLISHED))
    )
    stats = {
        "teachers": TeacherProfile.objects.count(),
        "resources": Resource.objects.filter(status=Resource.Status.PUBLISHED).count(),
        "subjects": subjects.count(),
        "regions": Region.objects.count(),
    }
    recent = (
        Resource.objects.filter(status=Resource.Status.PUBLISHED)
        .select_related("subject", "teacher__region", "teacher__district")
        .order_by("-created_at")[:4]
    )
    return render(
        request,
        "hub/landing.html",
        {"subjects": subjects, "stats": stats, "recent": recent, "profile": None},
    )


def register(request):
    if request.user.is_authenticated:
        return redirect("hub:dashboard")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(
            request,
            "Karibu WalimuShare TZ! Maktaba yako ya masomo imefunguliwa — anza kuona notes na papers.",
        )
        return redirect("hub:dashboard")
    regions = Region.objects.all()
    return render(
        request,
        "hub/register.html",
        {"form": form, "regions": regions},
    )


def login_view(request):
    if request.user.is_authenticated:
        return redirect("hub:dashboard")
    form = StyledAuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        _profile_for(user)
        next_url = request.GET.get("next") or request.POST.get("next")
        return redirect(next_url or "hub:dashboard")
    return render(request, "hub/login.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("hub:landing")


@login_required
def dashboard(request):
    profile = _profile_for(request.user)
    my_resources = profile.resources.select_related("subject")
    my_subject_ids = list(profile.subjects_taught.values_list("pk", flat=True))

    all_subjects = Subject.objects.filter(is_active=True).annotate(
        resource_count=Count("resources", filter=Q(resources__status=Resource.Status.PUBLISHED)),
        paper_count=Count(
            "resources",
            filter=Q(
                resources__status=Resource.Status.PUBLISHED,
                resources__kind=Resource.Kind.PAPER,
            ),
        ),
        note_count=Count(
            "resources",
            filter=Q(
                resources__status=Resource.Status.PUBLISHED,
                resources__kind=Resource.Kind.NOTES,
            ),
        ),
    )
    # Mwalimu anaona masomo yake pekee; asiye na somo bado anaona yote.
    subjects = (
        all_subjects.filter(pk__in=my_subject_ids) if my_subject_ids else all_subjects
    )

    published = Resource.objects.filter(status=Resource.Status.PUBLISHED)
    if my_subject_ids:
        published = published.filter(subject_id__in=my_subject_ids)

    recent = (
        _current_resources(published)
        .select_related("subject", "teacher__region", "teacher__district", "teacher__school")
        .order_by("-year", "-created_at")[:8]
    )

    colleagues = TeacherProfile.objects.none()
    if my_subject_ids:
        colleagues = (
            TeacherProfile.objects.filter(subjects_taught__in=my_subject_ids)
            .exclude(pk=profile.pk)
            .annotate(share_count=Count("resources", filter=Q(resources__status=Resource.Status.PUBLISHED)))
            .select_related("region", "district", "school")
            .distinct()
            .order_by("-share_count", "full_name")[:6]
        )

    week_ago = timezone.now() - timedelta(days=7)
    context = {
        "profile": profile,
        "subjects": subjects,
        "my_subjects": profile.subjects_taught.all(),
        "has_subject_focus": bool(my_subject_ids),
        "colleagues": colleagues,
        "recent": recent,
        "my_share_count": profile.approved_share_count,
        "shares_needed": profile.shares_needed,
        "unlock_percent": profile.unlock_percent,
        "is_unlocked": profile.is_unlocked,
        "my_resources": my_resources[:3],
        "week_count": _current_resources(published).filter(created_at__gte=week_ago).count(),
        "teachers_count": TeacherProfile.objects.count(),
        "resources_count": published.count(),
    }
    return render(request, "hub/dashboard.html", context)


def subject_detail(request, slug):
    subject = get_object_or_404(Subject, slug=slug, is_active=True)
    profile = _profile_for(request.user) if request.user.is_authenticated else None
    base_resources = (
        Resource.objects.filter(subject=subject, status=Resource.Status.PUBLISHED)
        .select_related("teacher__region", "teacher__district", "teacher__school", "subject")
    )
    total_count = base_resources.count()
    paper_count = base_resources.filter(kind=Resource.Kind.PAPER).count()
    notes_count = base_resources.filter(kind=Resource.Kind.NOTES).count()
    current_count = _current_resources(base_resources).count()
    years = list(
        base_resources.exclude(year__isnull=True)
        .values_list("year", flat=True)
        .distinct()
        .order_by("-year")
    )

    resources = base_resources
    kind = request.GET.get("kind", "")
    form = request.GET.get("form", "")
    region = request.GET.get("region", "")
    year = request.GET.get("year", "")
    scope = request.GET.get("scope", "current")
    if kind in Resource.Kind.values:
        resources = resources.filter(kind=kind)
    if form in Resource.Form.values:
        resources = resources.filter(form=form)
    if region.isdigit():
        resources = resources.filter(teacher__region_id=region)
    if year.isdigit():
        resources = resources.filter(year=int(year))
        scope = "all"
    elif scope != "all":
        resources = _current_resources(resources)
    resources = resources.order_by("-year", "-created_at")
    paginator = Paginator(resources, 12)
    page = paginator.get_page(request.GET.get("page"))
    regions = Region.objects.filter(
        teacherprofile__resources__subject=subject,
        teacherprofile__resources__status=Resource.Status.PUBLISHED,
    ).distinct()
    context = {
        "subject": subject,
        "page_obj": page,
        "resources": page.object_list,
        "profile": profile,
        "kind": kind,
        "form_filter": form,
        "region": region,
        "year_filter": year,
        "scope": scope,
        "years": years,
        "current_years": _current_years(),
        "regions": regions,
        "total_count": total_count,
        "paper_count": paper_count,
        "notes_count": notes_count,
        "current_count": current_count,
    }
    return render(request, "hub/subject_detail.html", context)


def _related_resources(resource, limit=4):
    return (
        Resource.objects.filter(
            subject=resource.subject, status=Resource.Status.PUBLISHED
        )
        .exclude(pk=resource.pk)
        .select_related("teacher__region", "teacher__district", "subject")[:limit]
    )


def resource_detail(request, pk):
    resource = get_object_or_404(
        Resource.objects.select_related(
            "subject",
            "teacher__region",
            "teacher__district",
            "teacher__school",
            "teacher__user",
            "marking_scheme",
        ),
        pk=pk,
    )
    profile = _profile_for(request.user) if request.user.is_authenticated else None
    allowed = _can_access(profile, resource) and resource.status != Resource.Status.HIDDEN
    if allowed:
        Resource.objects.filter(pk=pk).update(view_count=resource.view_count + 1)
        resource.view_count += 1
    scheme = getattr(resource, "marking_scheme", None)
    context = {
        "resource": resource,
        "profile": profile,
        "allowed": allowed,
        "is_owner": bool(profile and resource.teacher_id == profile.pk),
        "scheme": scheme,
        "related": _related_resources(resource),
        "shares_needed": profile.shares_needed if profile else settings.REQUIRED_SHARES,
    }
    return render(request, "hub/resource_detail.html", context)


@login_required
def resource_create(request):
    profile = _profile_for(request.user)
    initial = {}
    subject_slug = request.GET.get("subject")
    if subject_slug:
        subject = Subject.objects.filter(slug=subject_slug).first()
        if subject:
            initial["subject"] = subject
    if request.GET.get("kind") in Resource.Kind.values:
        initial["kind"] = request.GET["kind"]
    form = ResourceForm(request.POST or None, request.FILES or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        resource = form.save(commit=False)
        resource.teacher = profile
        uploaded = form.cleaned_data["file"]
        resource.original_filename = uploaded.name
        resource.file_size = uploaded.size
        resource.file_ext = uploaded.name.rsplit(".", 1)[-1].lower() if "." in uploaded.name else ""
        if not resource.year:
            resource.year = timezone.now().year
        resource.save()
        if resource.kind == Resource.Kind.PAPER:
            MarkingScheme.objects.create(
                resource=resource, status=MarkingScheme.Status.PENDING
            )
            ai.start_generation(resource.pk)
            messages.success(
                request,
                "Paper imesharewa! AI inatengeneza marking scheme kwa sekunde chache.",
            )
        else:
            messages.success(request, "Notes zimesharewa kwa walimu wote. Asante!")
        if profile.shares_needed > 0:
            messages.info(
                request,
                f"Umefungua {profile.approved_share_count}/{settings.REQUIRED_SHARES} "
                "share. Endelea kushare ili kufungua maktaba yote.",
            )
        return redirect("hub:resource_detail", pk=resource.pk)
    return render(request, "hub/upload.html", {"form": form, "profile": profile})


@login_required
def resource_delete(request, pk):
    resource = get_object_or_404(Resource, pk=pk)
    profile = _profile_for(request.user)
    if resource.teacher_id != profile.pk:
        messages.error(request, "Huwezi kufuta resource ya mwalimu mwingine.")
        return redirect("hub:resource_detail", pk=pk)
    if request.method == "POST":
        resource.file.delete(save=False)
        resource.delete()
        messages.success(request, "Resource imefutwa.")
        return redirect("hub:my_resources")
    return render(request, "hub/confirm_delete.html", {"resource": resource})


def _stream_resource(request, resource, as_attachment=False):
    path = resource.file.path
    try:
        handle = open(path, "rb")
    except OSError:
        raise Http404("Faili halipo kwenye server.")
    filename = resource.original_filename or resource.file.name.rsplit("/", 1)[-1]
    response = FileResponse(handle, as_attachment=as_attachment, filename=filename)
    content_type = {
        "pdf": "application/pdf",
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "webp": "image/webp",
        "txt": "text/plain; charset=utf-8",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }.get(resource.file_extension.lower(), "application/octet-stream")
    response["Content-Type"] = content_type
    return response


def resource_file(request, pk):
    resource = get_object_or_404(Resource, pk=pk)
    profile = _profile_for(request.user) if request.user.is_authenticated else None
    if profile is None:
        return redirect(f"{reverse('hub:login')}?next={request.path}")
    if not _can_access(profile, resource):
        raise Http404("Resource haipatikani.")
    return _stream_resource(request, resource, as_attachment=False)


def resource_download(request, pk):
    resource = get_object_or_404(Resource, pk=pk)
    profile = _profile_for(request.user) if request.user.is_authenticated else None
    if profile is None:
        return redirect(f"{reverse('hub:login')}?next={request.path}")
    if not _can_access(profile, resource):
        raise Http404("Resource haipatikani.")
    Resource.objects.filter(pk=pk).update(download_count=resource.download_count + 1)
    DownloadLog.objects.create(resource=resource, profile=profile)
    return _stream_resource(request, resource, as_attachment=True)


def scheme_pdf(request, pk):
    resource = get_object_or_404(Resource.objects.select_related("subject", "teacher"), pk=pk)
    profile = _profile_for(request.user) if request.user.is_authenticated else None
    if profile is None:
        return redirect(f"{reverse('hub:login')}?next={request.path}")
    pdf = ai.render_scheme_pdf(resource)
    response = HttpResponse(pdf, content_type="application/pdf")
    safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in resource.title)[:60]
    response["Content-Disposition"] = f'attachment; filename="Marking Scheme - {safe}.pdf"'
    return response


def scheme_status(request, pk):
    resource = get_object_or_404(Resource, pk=pk)
    profile = _profile_for(request.user) if request.user.is_authenticated else None
    if profile is None:
        return JsonResponse({"error": "login_required"}, status=403)
    scheme = getattr(resource, "marking_scheme", None)
    if not scheme:
        return JsonResponse({"status": "none"})
    return JsonResponse(
        {
            "status": scheme.status,
            "status_label": scheme.get_status_display(),
            "is_ready": scheme.is_ready,
            "chars": scheme.source_chars,
            "method": scheme.method,
            "error": scheme.error,
        }
    )


@login_required
@require_POST
def regenerate_scheme(request, pk):
    resource = get_object_or_404(Resource, pk=pk)
    profile = _profile_for(request.user)
    if resource.teacher_id != profile.pk:
        return JsonResponse({"error": "not_owner"}, status=403)
    if resource.kind != Resource.Kind.PAPER:
        return JsonResponse({"error": "not_a_paper"}, status=400)
    scheme, _ = MarkingScheme.objects.get_or_create(resource=resource)
    scheme.status = MarkingScheme.Status.PENDING
    scheme.error = ""
    scheme.save(update_fields=["status", "error", "updated_at"])
    ai.start_generation(resource.pk)
    return JsonResponse({"status": "pending"})


@login_required
def unlock(request):
    profile = _profile_for(request.user)
    recent = profile.resources.select_related("subject").order_by("-created_at")[:5]
    context = {
        "profile": profile,
        "shares_needed": profile.shares_needed,
        "unlock_percent": profile.unlock_percent,
        "recent": recent,
        "next": request.GET.get("next", ""),
    }
    return render(request, "hub/unlock.html", context)


@login_required
def my_resources(request):
    profile = _profile_for(request.user)
    resources = profile.resources.select_related("subject", "marking_scheme").order_by("-created_at")
    status = request.GET.get("status")
    if status in Resource.Status.values:
        resources = resources.filter(status=status)
    paginator = Paginator(resources, 12)
    page = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "hub/my_resources.html",
        {"profile": profile, "page_obj": page, "resources": page.object_list, "status": status},
    )


@login_required
def profile_view(request):
    profile = _profile_for(request.user)
    form = TeacherProfileForm(
        request.POST or None,
        instance=profile,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Taarifa zako zimehifadhiwa.")
        return redirect("hub:profile")
    return render(request, "hub/profile.html", {"profile": profile, "form": form})


def search(request):
    query = (request.GET.get("q") or "").strip()
    profile = _profile_for(request.user) if request.user.is_authenticated else None
    resources = Resource.objects.none()
    teachers = TeacherProfile.objects.none()
    if query:
        resources = (
            Resource.objects.filter(status=Resource.Status.PUBLISHED)
            .filter(
                Q(title__icontains=query)
                | Q(description__icontains=query)
                | Q(subject__name__icontains=query)
                | Q(teacher__full_name__icontains=query)
                | Q(teacher__school_name__icontains=query)
                | Q(teacher__school__name__icontains=query)
                | Q(teacher__district__name__icontains=query)
                | Q(teacher__region__name__icontains=query)
            )
            .select_related("subject", "teacher__region", "teacher__district", "teacher__school")
            .distinct()
        )
        teachers = (
            TeacherProfile.objects.filter(
                Q(full_name__icontains=query)
                | Q(school_name__icontains=query)
                | Q(school__name__icontains=query)
                | Q(district__name__icontains=query)
                | Q(region__name__icontains=query)
            )
            .select_related("region", "district", "school")
            .distinct()[:12]
        )
    paginator = Paginator(resources, 12)
    page = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "hub/search.html",
        {
            "query": query,
            "page_obj": page,
            "resources": page.object_list,
            "teachers": teachers,
            "profile": profile,
        },
    )


@require_GET
def api_districts(request):
    region_id = request.GET.get("region")
    if not str(region_id or "").isdigit():
        return JsonResponse({"districts": []})
    districts = District.objects.filter(region_id=region_id).values("id", "name")
    return JsonResponse({"districts": list(districts)})


@require_GET
def api_schools(request):
    query = (request.GET.get("q") or "").strip()
    district_id = request.GET.get("district")
    region_id = request.GET.get("region")
    if (district_id and not str(district_id).isdigit()) or (
        region_id and not str(region_id).isdigit()
    ):
        return JsonResponse({"schools": []})
    schools = School.objects.all()
    if district_id:
        schools = schools.filter(district_id=district_id)
    elif region_id:
        schools = schools.filter(district__region_id=region_id)
    if len(query) >= 2:
        schools = schools.filter(name__icontains=query)
    elif not (district_id or region_id):
        return JsonResponse({"schools": []})
    schools = schools.select_related("district", "district__region").order_by("name")[:20]
    return JsonResponse(
        {
            "schools": [
                {
                    "id": school.pk,
                    "name": school.name,
                    "district": school.district.name,
                    "region": school.district.region.name,
                }
                for school in schools
            ]
        }
    )


@csrf_exempt
@require_POST
def bridge_teacher_sync(request):
    token = request.headers.get("X-Bridge-Token", "")
    if token != settings.BRIDGE_TOKEN:
        return JsonResponse({"error": "invalid_token"}, status=403)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "invalid_json"}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "invalid_json"}, status=400)

    email = (payload.get("email") or "").strip().lower()
    full_name = (payload.get("full_name") or "").strip()
    if not email or not full_name:
        return JsonResponse({"error": "email_and_full_name_required"}, status=400)

    region = Region.objects.filter(name__iexact=payload.get("region", "")).first()
    district = None
    if region and payload.get("district"):
        district = District.objects.filter(
            region=region, name__iexact=payload["district"]
        ).first()
    school = None
    school_id = payload.get("school_id")
    if school_id and str(school_id).isdigit():
        school = School.objects.filter(pk=school_id).first()
    if not school and district and payload.get("school"):
        school = School.objects.filter(
            district=district, name__iexact=payload["school"]
        ).first()

    with transaction.atomic():
        user, created = User.objects.get_or_create(
            username=email, defaults={"email": email}
        )
        if created:
            user.set_unusable_password()
            user.save(update_fields=["password"])
        elif user.email != email:
            user.email = email
            user.save(update_fields=["email"])
        profile, _ = TeacherProfile.objects.get_or_create(
            user=user, defaults={"full_name": full_name}
        )
        profile.full_name = full_name
        profile.phone = payload.get("phone", profile.phone)
        profile.region = region or profile.region
        profile.district = district or profile.district
        profile.school = school or profile.school
        if not profile.school and payload.get("school"):
            profile.school_name = payload["school"]
        profile.is_verified = bool(payload.get("verified", True))
        profile.save()
        subject_names = payload.get("subjects") or []
        if subject_names:
            profile.subjects_taught.set(
                Subject.objects.filter(name__in=subject_names)
            )

    return JsonResponse(
        {
            "ok": True,
            "created": created,
            "profile_url": request.build_absolute_uri(
                reverse("hub:profile")
            ),
            "teacher": {
                "name": profile.full_name,
                "school": profile.school_display,
                "district": profile.district_display,
                "region": profile.region_display,
                "shares": profile.approved_share_count,
            },
        }
    )


@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        db_ok = True
    except Exception:
        db_ok = False
    return JsonResponse(
        {
            "status": "ok" if db_ok else "degraded",
            "app": "WalimuShare TZ",
            "db": db_ok,
            "ai": {
                "enabled": settings.AI_ENABLED,
                "openrouter": bool(settings.OPENROUTER_API_KEY),
                "gemini": bool(settings.GOOGLE_API_KEY),
            },
        }
    )
