"""
AI marking-scheme engine.

Flow: extract text from the uploaded paper -> ask an LLM (OpenRouter first,
Gemini direct as fallback) for a complete Swahili marking scheme -> save it on
the MarkingScheme row. Generation runs in a background thread and the resource
page polls for the status.

A local offline scaffold is produced when no AI provider is reachable so a
teacher is never left with a blank page.
"""

import base64
import html
import io
import logging
import re
import threading
from pathlib import Path

import requests
from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from .models import MarkingScheme, Resource

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Wewe ni mwalimu mkuu na mtayarishaji wa marking schemes wa mitihani ya sekondari Tanzania (O-Level, Form I–IV), mwenye uzoefu wa NECTA.
Kazi yako ni kutengeneza MARKING SCHEME kamili na sahihi kwa mtihani uliotolewa.

Kanuni:
1. Andika kwa Kiswahili safi, lugha ya kitaaluma na rahisi kueleweka.
2. Anza na kichwa: jina la somo, form, jina la mtihani, muda na jumla ya alama.
3. Gawanya kwa SECTION A, B, C kama mtihani unavyo.
4. Kwa kila swali: namba ya swali, jibu sahihi/kamili, alama za kila hatua, na njia mbadala zinazokubalika.
5. Kwa maswali ya hesabu/fizikia/kemia: onyesha hatua za kazi (working), formula, substitution, na jibu la mwisho lenye unit.
6. Kwa maswali ya insha/majadiliano: toa vigezo vya alama (content, language, structure) na mfano wa jibu bora kwa ufupi.
7. Kwa diagram/mchoro: eleza kile kinachotakiwa kuonekana na alama zake.
8. Mwisho: toa jumla ya alama na mwongozo wa jumla kwa mwalimu anayesahihisha.
9. Tumia Markdown: vichwa kwa ##, orodha kwa -, na jedwali la alama kwa | ... |.
10. Usibuni taarifa ambazo hazipo kwenye mtihani. Kama mtihani hauna maandishi ya kutosha, sema hivyo na toa mwongozo wa jumla.

Rekebisha kwa makini: hesabu zote lazima zilingane na jumla ya alama."""


def _truncate(text, limit=None):
    limit = limit or settings.AI_MAX_INPUT_CHARS
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[:limit] + "\n\n[...maandishi yamekatwa kwa ajili ya AI...]"


def extract_text(resource):
    """Return plain text from a PDF, DOCX, TXT or image resource."""
    path = Path(resource.file.path)
    if not path.exists():
        return ""
    ext = path.suffix.lower()

    if ext == ".pdf":
        try:
            import pdfplumber

            chunks = []
            with pdfplumber.open(str(path)) as pdf:
                for page in pdf.pages:
                    chunks.append(page.extract_text() or "")
                    if sum(len(c) for c in chunks) > settings.AI_MAX_INPUT_CHARS:
                        break
            return _truncate("\n".join(chunks))
        except Exception as exc:
            logger.warning("PDF extraction failed: %s", exc)
            return ""

    if ext == ".docx":
        try:
            import docx

            document = docx.Document(str(path))
            chunks = [p.text for p in document.paragraphs if p.text.strip()]
            for table in document.tables:
                for row in table.rows:
                    chunks.append(" | ".join(cell.text.strip() for cell in row.cells))
            return _truncate("\n".join(chunks))
        except Exception as exc:
            logger.warning("DOCX extraction failed: %s", exc)
            return ""

    if ext in {".txt", ".rtf", ".odt"}:
        try:
            raw = path.read_bytes()
            return _truncate(raw.decode("utf-8", errors="ignore"))
        except Exception:
            return ""

    if ext in {".png", ".jpg", ".jpeg", ".webp"}:
        return _truncate(_gemini_image_text(path))

    return ""


def _gemini_image_text(path):
    if not settings.GOOGLE_API_KEY:
        return ""
    try:
        mime = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
        }.get(path.suffix.lower(), "image/jpeg")
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": "Andika kwa usahihi maandishi yote yaliyopo kwenye picha hii ya mtihani. Usiongeze maelezo."
                        },
                        {
                            "inline_data": {
                                "mime_type": mime,
                                "data": base64.b64encode(path.read_bytes()).decode("ascii"),
                            }
                        },
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.0, "maxOutputTokens": 4096},
        }
        response = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{getattr(settings, 'GEMINI_OCR_MODEL', 'gemini-2.0-flash')}:generateContent",
            params={"key": settings.GOOGLE_API_KEY},
            json=payload,
            timeout=settings.AI_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as exc:
        logger.warning("Gemini image OCR failed: %s", exc)
        return ""


def _call_openrouter(prompt):
    if not settings.OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY haipo")
    response = requests.post(
        settings.OPENROUTER_BASE_URL,
        headers={
            "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://walimushare.tz",
            "X-Title": "WalimuShare TZ",
        },
        json={
            "model": settings.OPENROUTER_MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 4096,
        },
        timeout=settings.AI_TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()
    content = data["choices"][0]["message"]["content"]
    if not content:
        raise RuntimeError("AI ilirudisha jibu tupu")
    return content.strip(), settings.OPENROUTER_MODEL


def _call_gemini(prompt):
    if not settings.GOOGLE_API_KEY:
        raise RuntimeError("GOOGLE_API_KEY haipo")
    model = getattr(settings, "GEMINI_TEXT_MODEL", "gemini-2.0-flash")
    response = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        params={"key": settings.GOOGLE_API_KEY},
        json={
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 4096},
        },
        timeout=settings.AI_TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()
    content = data["candidates"][0]["content"]["parts"][0]["text"]
    if not content:
        raise RuntimeError("AI ilirudisha jibu tupu")
    return content.strip(), f"google/{model}"


def generate_scheme_text(resource, paper_text):
    prompt = f"""Tengeneza marking scheme kwa mtihani huu.

Taarifa za mtihani:
- Somo: {resource.subject.name}
- Form: {resource.get_form_display()}
- Aina: {resource.get_kind_display()}
- Jina: {resource.title}
- Mwaka: {resource.year or 'haujatajwa'}
- Mkoa wa mwalimu: {resource.teacher.region_display}
- Wilaya: {resource.teacher.district_display}
- Shule: {resource.teacher.school_display}

MAANDISHI YA MTIHANI:
<<<
{paper_text}
>>>

Toa marking scheme kamili kwa Markdown. Hakikisha kila swali lina alama zake na jumla ya alama inaonekana."""
    errors = []
    if settings.OPENROUTER_API_KEY:
        try:
            return (*_call_openrouter(prompt), "openrouter")
        except Exception as exc:
            errors.append(f"OpenRouter: {exc}")
            logger.warning("OpenRouter marking scheme failed: %s", exc)
    if settings.GOOGLE_API_KEY:
        try:
            return (*_call_gemini(prompt), "gemini")
        except Exception as exc:
            errors.append(f"Gemini: {exc}")
            logger.warning("Gemini marking scheme failed: %s", exc)
    raise RuntimeError("; ".join(errors) or "Hakuna AI provider iliyowekwa")


def _offline_scheme(resource, paper_text):
    lines = [line.strip() for line in (paper_text or "").splitlines() if line.strip()]
    questions = []
    pattern = re.compile(r"^(?:Q(?:uestion)?\s*)?(\d{1,2})[\.\)\-:]\s+(.+)$", re.I)
    for line in lines:
        match = pattern.match(line)
        if match:
            number, text = match.groups()
            if int(number) <= 60:
                questions.append((number, text[:220]))
    rows = []
    for number, text in questions[:40]:
        rows.append(
            f"| {number} | {text} | Jaza alama za kila hatua | 1–4 |"
        )
    if not rows:
        rows.append(
            "| 1 | Maandishi ya mtihani hayakusomeka vizuri | Jaza alama kwa mkono | — |"
        )
    return (
        f"# Marking Scheme — {resource.subject.name} ({resource.get_form_display()})\n\n"
        f"**Mtihani:** {resource.title}\n\n"
        "> AI haikuweza kufikiwa kwa sasa. Hii ni ramani ya awali ili mwalimu "
        "aanze kusahihisha; bonyeza “Tengeneza tena” baada ya muda.\n\n"
        "## Muundo wa alama\n\n"
        "| Swali | Kidokezo cha swali | Mwongozo | Alama |\n"
        "|---|---|---|---|\n"
        + "\n".join(rows)
        + "\n\n## Jumla\n\nJumla ya alama: _jaza hapa_\n\n"
        "## Ushauri\n\n- Sahihisha kwa kufuata vigezo vya NECTA.\n"
        "- Kwa hesabu, toa alama kwa formula, substitution na jibu la mwisho.\n"
        "- Kwa insha, tumia vigezo vya content, language na structure.\n"
    )


def run_generation(resource_id):
    close_old_connections()
    try:
        resource = Resource.objects.select_related(
            "teacher__region", "teacher__district", "subject"
        ).get(pk=resource_id)
        scheme, _ = MarkingScheme.objects.get_or_create(resource=resource)
        scheme.status = MarkingScheme.Status.GENERATING
        scheme.error = ""
        scheme.save(update_fields=["status", "error", "updated_at"])

        paper_text = extract_text(resource)
        scheme.source_chars = len(paper_text)
        if not paper_text.strip():
            scheme.status = MarkingScheme.Status.FAILED
            scheme.error = (
                "Hatukuweza kusoma maandishi kwenye faili hili. Tumia PDF yenye "
                "maandishi (si scanned image) au DOCX/TXT."
            )
            scheme.save(
                update_fields=["status", "error", "source_chars", "updated_at"]
            )
            return

        try:
            content, model_used, method = generate_scheme_text(resource, paper_text)
            scheme.status = MarkingScheme.Status.READY
            scheme.method = method
        except Exception as exc:
            logger.warning("AI unavailable, using offline scaffold: %s", exc)
            content = _offline_scheme(resource, paper_text)
            scheme.status = MarkingScheme.Status.READY
            scheme.method = "offline"
            model_used = ""
            scheme.error = str(exc)[:500]

        scheme.content = content
        scheme.model_used = model_used
        scheme.generated_at = timezone.now()
        scheme.save()
    except Exception as exc:
        logger.exception("Marking scheme generation crashed")
        try:
            MarkingScheme.objects.filter(resource_id=resource_id).update(
                status=MarkingScheme.Status.FAILED,
                error=str(exc)[:500],
                updated_at=timezone.now(),
            )
        except Exception:
            pass
    finally:
        close_old_connections()


def start_generation(resource_id):
    thread = threading.Thread(
        target=run_generation, args=(resource_id,), daemon=True, name=f"scheme-{resource_id}"
    )
    thread.start()
    return thread


def render_scheme_pdf(resource):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    scheme = getattr(resource, "marking_scheme", None)
    content = scheme.content if scheme and scheme.content else "Marking scheme bado haijatengenezwa."
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Marking Scheme — {resource.title}",
        author="WalimuShare TZ",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "WSTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=21,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "WSMeta",
        parent=styles["Normal"],
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#475569"),
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "WSBody",
        parent=styles["Normal"],
        fontSize=10,
        leading=15,
        spaceAfter=5,
    )
    h1 = ParagraphStyle(
        "WSH1", parent=body_style, fontName="Helvetica-Bold", fontSize=14,
        leading=18, textColor=colors.HexColor("#0f172a"), spaceBefore=10, spaceAfter=5,
    )
    h2 = ParagraphStyle(
        "WSH2", parent=body_style, fontName="Helvetica-Bold", fontSize=11.5,
        leading=15, textColor=colors.HexColor("#0369a1"), spaceBefore=8, spaceAfter=4,
    )
    small = ParagraphStyle(
        "WSSmall", parent=body_style, fontSize=8, textColor=colors.HexColor("#64748b")
    )

    story = [
        Paragraph("WALIMUSHARE TZ — MARKING SCHEME", title_style),
        Paragraph(f"<b>{html.escape(resource.title)}</b>", h1),
        Paragraph(
            f"Somo: {html.escape(resource.subject.name)} &nbsp;|&nbsp; "
            f"{html.escape(resource.get_form_display())} &nbsp;|&nbsp; "
            f"{html.escape(resource.get_kind_display())}",
            meta_style,
        ),
        Paragraph(
            f"Mwalimu: {html.escape(resource.teacher.full_name)} &nbsp;|&nbsp; "
            f"{html.escape(resource.teacher.school_display)} &nbsp;|&nbsp; "
            f"{html.escape(resource.teacher.district_display)}, "
            f"{html.escape(resource.teacher.region_display)}",
            meta_style,
        ),
        Paragraph(
            f"Imepakuliwa kupitia WalimuShare TZ &nbsp;|&nbsp; "
            f"{timezone.localtime().strftime('%d/%m/%Y %H:%M')}",
            small,
        ),
        Spacer(1, 8),
    ]

    for raw in content.splitlines():
        line = raw.rstrip()
        if not line:
            story.append(Spacer(1, 4))
            continue
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue
            line = " &nbsp;|&nbsp; ".join(html.escape(c) for c in cells)
            story.append(Paragraph(line, small))
            continue
        escaped = html.escape(line)
        escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
        escaped = re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", escaped)
        if line.startswith("### "):
            story.append(Paragraph(escaped[4:], h2))
        elif line.startswith("## "):
            story.append(Paragraph(escaped[3:], h2))
        elif line.startswith("# "):
            story.append(Paragraph(escaped[2:], h1))
        elif line.startswith(("- ", "* ")):
            story.append(Paragraph("• " + escaped[2:], body_style))
        elif re.match(r"^\d+\.\s", line):
            story.append(Paragraph(escaped, body_style))
        else:
            story.append(Paragraph(escaped, body_style))

    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "WalimuShare TZ • Shiriki. Jifunze. Endeleza. — "
            "Marking scheme hii imetengenezwa kwa msaada wa AI; mwalimu "
            "anashauriwa kuithibiti kabla ya matumizi rasmi.",
            small,
        )
    )
    doc.build(story)
    return buffer.getvalue()
