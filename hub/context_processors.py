from django.conf import settings


def site_context(request):
    profile = None
    if request.user.is_authenticated:
        profile = getattr(request.user, "teacher_profile", None)
    return {
        "site_name": "WalimuShare TZ",
        "site_tagline": "Jukwaa la walimu wa O-Level Tanzania",
        "required_shares": settings.REQUIRED_SHARES,
        "max_upload_mb": settings.MAX_UPLOAD_MB,
        "teacher_profile": profile,
        "legacy_system_name": settings.LEGACY_SYSTEM_NAME,
        "legacy_system_url": settings.LEGACY_SYSTEM_URL,
        "debug": settings.DEBUG,
    }
