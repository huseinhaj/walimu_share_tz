from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Case, Count, IntegerField, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from hub.models import District, Region, Subject, TeacherProfile

from .forms import ApplicationForm, JobPostForm
from .models import Application, JobPost, SchoolHead


def _profile_for(user):
    if not user.is_authenticated:
        return None
    profile = getattr(user, "teacher_profile", None)
    if profile:
        return profile
    return TeacherProfile.objects.create(
        user=user,
        full_name=user.get_full_name() or user.get_username().split("@")[0],
    )


def _open_jobs():
    today = timezone.localdate()
    return JobPost.objects.filter(status=JobPost.Status.ACTIVE).filter(
        Q(expires_on__isnull=True) | Q(expires_on__gte=today)
    )


def _counted(jobs):
    return jobs.annotate(
        applicant_total=Count(
            "applications",
            filter=~Q(applications__status=Application.Status.WITHDRAWN),
        )
    )


def job_list(request):
    jobs = _open_jobs().select_related("school_head")
    query = (request.GET.get("q") or "").strip()
    region = (request.GET.get("region") or "").strip()
    subject = (request.GET.get("subject") or "").strip()

    if query:
        jobs = jobs.filter(
            Q(title__icontains=query)
            | Q(subject_name__icontains=query)
            | Q(school_head__school_name__icontains=query)
            | Q(district__icontains=query)
            | Q(region__icontains=query)
        )
    if region:
        jobs = jobs.filter(region=region)
    if subject:
        jobs = jobs.filter(subject_name=subject)

    jobs = _counted(jobs).order_by("expires_on", "-created_at")
    page_obj = Paginator(jobs, 12).get_page(request.GET.get("page"))
    regions = (
        JobPost.objects.filter(status=JobPost.Status.ACTIVE)
        .exclude(region="")
        .values_list("region", flat=True)
        .distinct()
        .order_by("region")
    )
    subjects = Subject.objects.filter(is_active=True).order_by("order", "name")
    return render(
        request,
        "ajira/job_list.html",
        {
            "page_obj": page_obj,
            "jobs": page_obj.object_list,
            "regions": regions,
            "subjects": subjects,
            "query": query,
            "selected_region": region,
            "selected_subject": subject,
        },
    )


def job_detail(request, pk):
    job = get_object_or_404(JobPost.objects.select_related("school_head"), pk=pk)
    profile = _profile_for(request.user)
    existing = None
    if profile:
        existing = Application.objects.filter(
            job_post=job, teacher_profile_id=profile.pk
        ).first()
    return render(
        request,
        "ajira/job_detail.html",
        {
            "job": job,
            "profile": profile,
            "existing": existing,
            "form": ApplicationForm(),
        },
    )


@login_required
@require_POST
def apply_job(request, pk):
    job = get_object_or_404(JobPost.objects.select_related("school_head"), pk=pk)
    profile = _profile_for(request.user)

    if not job.is_open:
        messages.error(request, "Tangazo hili halipokei maombi kwa sasa.")
        return redirect(job.get_absolute_url())
    if job.is_full:
        messages.error(request, "Tangazo hili limefikia kikomo cha waombaji.")
        return redirect(job.get_absolute_url())
    existing = Application.objects.filter(
        job_post=job, teacher_profile_id=profile.pk
    ).first()
    if existing and existing.status != Application.Status.WITHDRAWN:
        messages.info(request, "Tayari umewasilisha ombi kwa tangazo hili.")
        return redirect(job.get_absolute_url())

    form = ApplicationForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Tafadhali thibitisha kuwa uko tayari kufanya kazi.")
        return redirect(job.get_absolute_url())

    if existing and existing.status == Application.Status.WITHDRAWN:
        existing.status = Application.Status.NEW
        existing.message = form.cleaned_data["message"].strip()
        existing.save(update_fields=["status", "message", "updated_at"])
        messages.success(request, "Ombi lako limetumwa tena kwa mkuu wa shule.")
        return redirect(job.get_absolute_url())

    try:
        Application.objects.create(
            job_post=job,
            teacher_profile_id=profile.pk,
            user_id=request.user.pk,
            full_name=profile.full_name,
            phone=profile.phone,
            email=request.user.email,
            region=profile.region.name if profile.region_id else "",
            district=profile.district.name if profile.district_id else "",
            subjects=", ".join(profile.subjects_taught.values_list("name", flat=True)),
            qualifications=profile.bio[:255],
            message=form.cleaned_data["message"].strip(),
        )
    except IntegrityError:
        messages.info(request, "Tayari umewasilisha ombi kwa tangazo hili.")
    else:
        messages.success(
            request,
            "Ombi lako limetumwa kwa mkuu wa shule. Utapigiwa simu akikuchagua.",
        )
    return redirect(job.get_absolute_url())


@login_required
def my_applications(request):
    profile = _profile_for(request.user)
    applications = (
        Application.objects.filter(teacher_profile_id=profile.pk)
        .select_related("job_post", "job_post__school_head")
        .order_by("-created_at")
    )
    return render(
        request,
        "ajira/my_applications.html",
        {"profile": profile, "applications": applications},
    )


@login_required
@require_POST
def withdraw_application(request, pk):
    profile = _profile_for(request.user)
    application = get_object_or_404(
        Application, pk=pk, teacher_profile_id=profile.pk
    )
    if application.status in {
        Application.Status.NEW,
        Application.Status.SHORTLISTED,
    }:
        application.status = Application.Status.WITHDRAWN
        application.save(update_fields=["status", "updated_at"])
        messages.success(request, "Umeondoa ombi lako.")
    else:
        messages.error(request, "Ombi hili haliwezi kuondolewa kwa sasa.")
    return redirect("ajira:my_applications")


def _head_or_404(token):
    return get_object_or_404(SchoolHead, token=token, is_active=True)


def _geo_options():
    return {
        "regions": Region.objects.values_list("name", flat=True).order_by("name"),
        "districts": District.objects.values_list("name", flat=True)
        .distinct()
        .order_by("name"),
    }


def head_dashboard(request, token):
    head = _head_or_404(token)
    posts = _counted(head.job_posts.select_related("school_head")).order_by(
        "-created_at"
    )
    stats = {
        "posts": posts.count(),
        "open": posts.filter(status=JobPost.Status.ACTIVE).count(),
        "applicants": Application.objects.filter(
            job_post__school_head=head
        )
        .exclude(status=Application.Status.WITHDRAWN)
        .count(),
        "hired": Application.objects.filter(
            job_post__school_head=head, status=Application.Status.HIRED
        ).count(),
    }
    return render(
        request,
        "ajira/head_dashboard.html",
        {
            "head": head,
            "posts": posts,
            "stats": stats,
            "head_url": request.build_absolute_uri(head.get_absolute_url()),
        },
    )


def head_job_create(request, token):
    head = _head_or_404(token)
    form = JobPostForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        job = form.save(commit=False)
        job.school_head = head
        job.region = job.region or head.region
        job.district = job.district or head.district
        job.status = JobPost.Status.ACTIVE
        job.save()
        messages.success(request, "Tangazo limechapishwa. Walimu wanaweza kuomba.")
        return redirect("ajira:head_job_detail", token=token, pk=job.pk)
    return render(
        request,
        "ajira/head_job_form.html",
        {"head": head, "form": form, "editing": False, **_geo_options()},
    )


def head_job_edit(request, token, pk):
    head = _head_or_404(token)
    job = get_object_or_404(JobPost, pk=pk, school_head=head)
    form = JobPostForm(request.POST or None, instance=job)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Tangazo limehifadhiwa.")
        return redirect("ajira:head_job_detail", token=token, pk=job.pk)
    return render(
        request,
        "ajira/head_job_form.html",
        {"head": head, "form": form, "job": job, "editing": True, **_geo_options()},
    )


def head_job_detail(request, token, pk):
    head = _head_or_404(token)
    job = get_object_or_404(
        JobPost.objects.select_related("school_head"), pk=pk, school_head=head
    )
    status_order = Case(
        When(status=Application.Status.NEW, then=Value(0)),
        When(status=Application.Status.SHORTLISTED, then=Value(1)),
        When(status=Application.Status.HIRED, then=Value(2)),
        When(status=Application.Status.REJECTED, then=Value(3)),
        default=Value(4),
        output_field=IntegerField(),
    )
    applications = job.applications.annotate(_order=status_order).order_by(
        "_order", "-created_at"
    )
    counts = {
        "total": applications.exclude(status=Application.Status.WITHDRAWN).count(),
        "new": applications.filter(status=Application.Status.NEW).count(),
        "shortlisted": applications.filter(
            status=Application.Status.SHORTLISTED
        ).count(),
        "hired": applications.filter(status=Application.Status.HIRED).count(),
    }
    return render(
        request,
        "ajira/head_job_detail.html",
        {
            "head": head,
            "job": job,
            "applications": applications,
            "counts": counts,
        },
    )


@require_POST
def head_job_status(request, token, pk):
    head = _head_or_404(token)
    job = get_object_or_404(JobPost, pk=pk, school_head=head)
    status = request.POST.get("status")
    allowed = {
        JobPost.Status.ACTIVE,
        JobPost.Status.CLOSED,
        JobPost.Status.FILLED,
    }
    if status in allowed:
        job.status = status
        job.save(update_fields=["status", "updated_at"])
        messages.success(request, "Hali ya tangazo imebadilishwa.")
    else:
        messages.error(request, "Hali si sahihi.")
    return redirect("ajira:head_job_detail", token=token, pk=job.pk)


@require_POST
def head_application_action(request, token, pk, action):
    head = _head_or_404(token)
    application = get_object_or_404(
        Application.objects.select_related("job_post"),
        pk=pk,
        job_post__school_head=head,
    )
    mapping = {
        "shortlist": Application.Status.SHORTLISTED,
        "hire": Application.Status.HIRED,
        "reject": Application.Status.REJECTED,
        "reset": Application.Status.NEW,
    }
    new_status = mapping.get(action)
    if new_status:
        application.status = new_status
        application.save(update_fields=["status", "updated_at"])
        messages.success(request, f"Ombi la {application.full_name} limebadilishwa.")
    else:
        messages.error(request, "Kitendo hakijulikani.")
    return redirect(
        "ajira:head_job_detail", token=token, pk=application.job_post_id
    )
