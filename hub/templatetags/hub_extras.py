import html
import re

from django import template
from django.utils.safestring import mark_safe

register = template.Library()

ICONS = {
    "book": '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
    "landmark": '<path d="M3 22h18"/><path d="M6 18v-7M10 18v-7M14 18v-7M18 18v-7"/><path d="m12 2 8 5H4l8-5z"/>',
    "scroll": '<path d="M8 3h11a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H8"/><path d="M8 3a2 2 0 0 0-2 2v14a3 3 0 0 1-3 3h11"/><path d="M10 8h7M10 12h7"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a15 15 0 0 1 0 18 15 15 0 0 1 0-18z"/>',
    "language": '<path d="m5 8 6 6"/><path d="m4 14 6-6 2-3"/><path d="M2 5h12M7 2h1"/><path d="m22 22-5-10-5 10"/><path d="M14 18h6"/>',
    "atom": '<circle cx="12" cy="12" r="1.6"/><ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(45 12 12)"/><ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(-45 12 12)"/>',
    "flask": '<path d="M9 3h6"/><path d="M10 3v6L4.5 19a2 2 0 0 0 1.8 3h11.4a2 2 0 0 0 1.8-3L14 9V3"/><path d="M7.5 15h9"/>',
    "leaf": '<path d="M11 20A7 7 0 0 1 4 13c0-5 4-9 9-9 4 0 7 2 7 2s-1 12-9 14z"/><path d="M4 21c2-5 6-9 12-11"/>',
    "calculator": '<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M8 6h8"/><path d="M8 11h.01M12 11h.01M16 11h.01M8 15h.01M12 15h.01M16 15h.01M8 19h.01M12 19h.01M16 19h.01"/>',
    "ledger": '<path d="M4 4a2 2 0 0 1 2-2h13v20H6a2 2 0 0 1-2-2V4z"/><path d="M8 6h7M8 10h7M8 14h4"/>',
    "store": '<path d="M3 9l1-5h16l1 5"/><path d="M4 9v11h16V9"/><path d="M3 9a3 3 0 0 0 6 0 3 3 0 0 0 6 0 3 3 0 0 0 6 0"/><path d="M9 20v-6h6v6"/>',
    "sprout": '<path d="M12 22V12"/><path d="M12 12C9 12 5 10 5 6c4 0 7 2 7 6z"/><path d="M12 14c3 0 7-2 7-6-4 0-7 2-7 6z"/>',
    "chip": '<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/><rect x="10" y="10" width="4" height="4" rx="1"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18h1.5a2 2 0 0 0 1.6-3.2 2 2 0 0 1 1.6-3.2H19a3 3 0 0 0 3-3A9.3 9.3 0 0 0 12 3z"/><circle cx="7.5" cy="10.5" r=".8"/><circle cx="10.5" cy="7" r=".8"/><circle cx="14.5" cy="7.5" r=".8"/><circle cx="17" cy="11" r=".8"/>',
    "music": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    "dumbbell": '<path d="M6 5v14M18 5v14M3 8v8M21 8v8M6 12h12"/>',
    "flag": '<path d="M4 22V3"/><path d="M4 4c5-3 11 3 16 0v9c-5 3-11-3-16 0z"/>',
    "mosque": '<path d="M4 21v-7a4 4 0 0 1 4-4h8a4 4 0 0 1 4 4v7"/><path d="M12 3c1.5 1.5 3 2.5 3 4H9c0-1.5 1.5-2.5 3-4z"/><path d="M8 21v-4a4 4 0 0 1 8 0v4"/><path d="M3 21h18"/>',
    "cross": '<path d="M10 3h4v6h6v4h-6v8h-4v-8H4V9h6V3z"/>',
    "network": '<rect x="3" y="3" width="6" height="6" rx="1"/><rect x="15" y="3" width="6" height="6" rx="1"/><rect x="9" y="15" width="6" height="6" rx="1"/><path d="M6 9v3h12V9M12 12v3"/>',
}


@register.simple_tag
def subject_icon(name):
    inner = ICONS.get(name or "book", ICONS["book"])
    return mark_safe(
        '<svg class="subject-svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{inner}</svg>'
    )


def _inline(text):
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"__(.+?)__", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    return text


@register.filter
def markdownish(value):
    if not value:
        return ""
    lines = value.replace("\r\n", "\n").split("\n")
    out = []
    in_ul = False
    in_ol = False
    table_rows = []

    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def flush_table():
        nonlocal table_rows
        if not table_rows:
            return
        rows = table_rows
        table_rows = []
        body = rows
        header = ""
        if len(rows) >= 2 and all(set(c.strip()) <= set("-: ") for c in rows[1]):
            header = rows[0]
            body = rows[2:]
        out.append('<div class="md-table-wrap"><table class="md-table">')
        if header:
            out.append("<thead><tr>")
            for cell in header:
                out.append(f"<th>{_inline(cell.strip())}</th>")
            out.append("</tr></thead>")
        out.append("<tbody>")
        for row in body:
            out.append("<tr>")
            for cell in row:
                out.append(f"<td>{_inline(cell.strip())}</td>")
            out.append("</tr>")
        out.append("</tbody></table></div>")

    for raw in lines:
        line = raw.rstrip()
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            close_lists()
            cells = [c for c in stripped.strip("|").split("|")]
            table_rows.append(cells)
            continue
        flush_table()
        if not stripped:
            close_lists()
            continue
        if stripped.startswith(">"):
            close_lists()
            out.append(f'<blockquote>{_inline(stripped.lstrip("> ").strip())}</blockquote>')
            continue
        heading = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if heading:
            close_lists()
            level = min(4, len(heading.group(1)) + 1)
            out.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
            continue
        bullet = re.match(r"^[-*•]\s+(.*)$", stripped)
        if bullet:
            if not in_ul:
                close_lists()
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline(bullet.group(1))}</li>")
            continue
        numbered = re.match(r"^(\d{1,2})[.)]\s+(.*)$", stripped)
        if numbered:
            if not in_ol:
                close_lists()
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_inline(numbered.group(2))}</li>")
            continue
        close_lists()
        out.append(f"<p>{_inline(stripped)}</p>")
    flush_table()
    close_lists()
    return mark_safe("\n".join(out))


@register.simple_tag(takes_context=True)
def url_replace(context, **kwargs):
    query = context["request"].GET.copy()
    for key, value in kwargs.items():
        query[key] = value
    return query.urlencode()


@register.filter
def split_csv(value):
    if not value:
        return []
    return [part.strip() for part in str(value).split(",") if part.strip()]


@register.filter
def share_progress(profile):
    return getattr(profile, "unlock_percent", 0)


@register.filter
def is_locked(resource, profile):
    return resource.is_locked_for(profile)
