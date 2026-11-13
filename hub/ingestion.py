"""AI/automation ingestion ya papers na notes kutoka mifumo mingine.

Kila chanzo ni JSON feed inayotolewa na mfumo mwingine (mfumo wa shule, maktaba
ya mtihani, au hifadhi ya faili). Format:

    {
      "resources": [
        {
          "id": "necta-2025-chem-1",
          "title": "Chemistry Paper 1 — 2025",
          "subject": "Chemistry",
          "kind": "paper",
          "form": "4",
          "year": 2025,
          "exam_type": "necta",
          "term": "annual",
          "description": "...",
          "url": "https://example.org/files/chem-2025.pdf"
        }
      ]
    }

Au list ya items moja kwa moja. Ingestion ni idempotent: item yenye
`source_name` + `id` ile ile haipandishwi mara ya pili.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Resource, Subject, TeacherProfile

ALLOWED_KINDS = set(Resource.Kind.values)
ALLOWED_FORMS = set(Resource.Form.values)
ALLOWED_EXAM_TYPES = set(Resource.ExamType.values)
ALLOWED_TERMS = set(Resource.Term.values)


def _system_teacher() -> TeacherProfile:
    """Mmiliki wa resource zilizoingizwa kiotomatiki (sio mwalimu halisi)."""
    User = get_user_model()
    email = getattr(settings, "INGEST_TEACHER_EMAIL", "maktaba@walimushare.tz")
    name = getattr(settings, "INGEST_TEACHER_NAME", "Maktaba ya WalimuShare")
    user, created = User.objects.get_or_create(
        username=email, defaults={"email": email, "is_active": False}
    )
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
    profile, _ = TeacherProfile.objects.get_or_create(
        user=user,
        defaults={"full_name": name, "bio": "Resource zilizokusanywa kiotomatiki."},
    )
    if profile.full_name != name:
        profile.full_name = name
        profile.save(update_fields=["full_name"])
    return profile


def _load_feed(url: str) -> list[dict]:
    response = requests.get(
        url,
        timeout=getattr(settings, "INGEST_TIMEOUT", 60),
        headers={"Accept": "application/json", "User-Agent": "WalimuShareTZ/1.0"},
    )
    response.raise_for_status()
    payload = response.json()
    items = payload.get("resources", payload) if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        raise ValueError("Feed lazima iwe list au {'resources': [...]}")
    return [item for item in items if isinstance(item, dict)]


def _download_file(url: str) -> tuple[ContentFile, str, int]:
    max_bytes = getattr(settings, "INGEST_MAX_MB", settings.MAX_UPLOAD_MB) * 1024 * 1024
    response = requests.get(
        url,
        timeout=getattr(settings, "INGEST_TIMEOUT", 60),
        stream=True,
        headers={"User-Agent": "WalimuShareTZ/1.0"},
    )
    response.raise_for_status()
    chunks: list[bytes] = []
    total = 0
    for chunk in response.iter_content(chunk_size=65536):
        if not chunk:
            continue
        total += len(chunk)
        if total > max_bytes:
            raise ValueError(f"Faili ni kubwa kuliko {max_bytes // (1024 * 1024)} MB")
        chunks.append(chunk)
    if not chunks:
        raise ValueError("Faili tupu")
    return ContentFile(b"".join(chunks)), Path(urlparse(url).path).suffix.lower(), total


def _clean_item(item: dict, source_name: str) -> dict | None:
    title = (item.get("title") or "").strip()
    subject_name = (item.get("subject") or "").strip()
    url = (item.get("url") or item.get("file_url") or "").strip()
    external_id = str(item.get("id") or item.get("external_id") or "").strip()
    if not (title and subject_name and url and external_id):
        return None
    subject = Subject.objects.filter(name__iexact=subject_name, is_active=True).first()
    if subject is None:
        return None

    kind = (item.get("kind") or Resource.Kind.PAPER).strip().lower()
    form = str(item.get("form") or Resource.Form.FORM_4).strip()
    exam_type = (item.get("exam_type") or "").strip().lower()
    term = (item.get("term") or "").strip().lower()
    year = item.get("year")

    return {
        "title": title[:200],
        "description": (item.get("description") or "").strip(),
        "subject": subject,
        "kind": kind if kind in ALLOWED_KINDS else Resource.Kind.PAPER,
        "form": form if form in ALLOWED_FORMS else Resource.Form.FORM_4,
        "year": int(year) if str(year or "").isdigit() else timezone.now().year,
        "exam_type": exam_type if exam_type in ALLOWED_EXAM_TYPES else "",
        "term": term if term in ALLOWED_TERMS else "",
        "url": url,
        "external_id": external_id[:160],
        "source_name": source_name[:80],
    }


def _is_current(year: int) -> bool:
    span = max(1, int(getattr(settings, "CURRENT_YEARS", 2)))
    return year >= timezone.now().year - (span - 1)


def import_item(
    item: dict,
    *,
    source_name: str,
    teacher: TeacherProfile,
    all_years: bool = False,
    dry_run: bool = False,
) -> str:
    """Ingiza item moja. Hurejesha: created | exists | skipped | error."""
    cleaned = _clean_item(item, source_name)
    if cleaned is None:
        return "skipped"
    if not all_years and not _is_current(cleaned["year"]):
        return "skipped"
    if Resource.objects.filter(
        source_name=cleaned["source_name"], external_id=cleaned["external_id"]
    ).exists():
        return "exists"
    if dry_run:
        return "created"

    extension = Path(urlparse(cleaned["url"]).path).suffix.lower()
    if extension not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        return "skipped"
    try:
        content, extension, size = _download_file(cleaned["url"])
        if extension and extension not in settings.ALLOWED_UPLOAD_EXTENSIONS:
            return "skipped"
        with transaction.atomic():
            resource = Resource(
                teacher=teacher,
                subject=cleaned["subject"],
                kind=cleaned["kind"],
                title=cleaned["title"],
                description=cleaned["description"],
                form=cleaned["form"],
                year=cleaned["year"],
                term=cleaned["term"],
                exam_type=cleaned["exam_type"],
                source_name=cleaned["source_name"],
                source_url=cleaned["url"][:500],
                external_id=cleaned["external_id"],
                original_filename=Path(urlparse(cleaned["url"]).path).name[:255],
                file_size=size,
                file_ext=extension.lstrip("."),
            )
            resource.file.save(
                Path(urlparse(cleaned["url"]).path).name or "resource", content, save=False
            )
            resource.save()
        return "created"
    except (requests.RequestException, ValueError, IntegrityError, OSError):
        return "error"


def sync_sources(
    sources: list[dict],
    *,
    limit: int | None = None,
    all_years: bool = False,
    dry_run: bool = False,
) -> dict:
    """Pitia vyanzo vyote na ingiza papers/notes mpya."""
    teacher = None if dry_run else _system_teacher()
    stats = {"created": 0, "exists": 0, "skipped": 0, "error": 0, "sources": []}
    for source in sources:
        name = (source.get("name") or urlparse(source.get("url", "")).netloc)[:80]
        url = source.get("url")
        if not url:
            continue
        try:
            items = _load_feed(url)
        except (requests.RequestException, ValueError):
            stats["error"] += 1
            stats["sources"].append({"name": name, "status": "error", "items": 0})
            continue
        if limit:
            items = items[:limit]
        source_created = 0
        for item in items:
            result = import_item(
                item,
                source_name=name,
                teacher=teacher,
                all_years=all_years,
                dry_run=dry_run,
            )
            stats[result] = stats.get(result, 0) + 1
            if result == "created":
                source_created += 1
        stats["sources"].append({"name": name, "status": "ok", "items": source_created})
    return stats


def sources_from_settings() -> list[dict]:
    raw = (getattr(settings, "INGEST_SOURCES", "") or "").strip()
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except ValueError:
        return []
    if isinstance(parsed, str):
        parsed = [{"url": parsed}]
    if isinstance(parsed, dict):
        parsed = [parsed]
    return [item for item in parsed if isinstance(item, dict)]
