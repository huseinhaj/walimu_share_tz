# WalimuShare TZ

Jukwaa huru la walimu wa O-Level Tanzania kushare notes na papers, kupata marking scheme ya AI, na kufungua maktaba ya walimu wengine.

## Features

- Maktaba huria: mwalimu anayejiunga huona na kupakua papers/notes zote za masomo yake — kushare ni hiari, si sharti.
- Kila mwalimu huchagua masomo yake wakati wa kujisajili; dashibodi na maktaba hujipanga kulingana na masomo hayo.
- Walimu wanaoshare masomo hayo wanaonekana kwenye dashibodi ili kuwezesha ushirikiano.
- Mpangilio wa notes/papers kwa somo, form, mwaka, aina na mkoa; za mwaka wa sasa na miaka ya karibu huonekana kwanza.
- Kila resource inaonyesha jina la mwalimu, shule, wilaya na mkoa.
- Marking scheme hutayarishwa kiotomatiki baada ya ku-upload paper.
- AI automation: `sync_library` huvuta papers/notes mpya kutoka mifumo mingine (JSON feeds) na kuziingiza kwenye maktaba.
- Tafuta kwa jina, somo, mwalimu, shule, wilaya au mkoa.
- Bridge ya `POST /api/bridge/teacher/` kwa mfumo uliopo wa `field_management`.
- Regions 31, districts 199 na schools 21,465 zimehifadhiwa kupitia fixtures.

## Stack

- Django 5.2.8
- SQLite kwa local; `DATABASE_URL` kwa deployment
- `pdfplumber`, `python-docx`, `reportlab`, `Pillow`
- OpenRouter na Google Gemini APIs

## Quick start

```bash
cd /home/haji/Downloads/walimu_share_tz
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
python3 manage.py migrate
python3 manage.py import_geo
python3 manage.py seed_subjects
python3 manage.py seed_demo
python3 manage.py migrate --database=ajira
python3 manage.py sync_library --source https://example.org/feed.json --dry-run
python3 manage.py runserver
```

Fungua `http://127.0.0.1:8000`.

## Demo accounts

Password zote ni `walimu123`:

- `neema@walimushare.tz` — ameshare 3, maktaba imefunguka
- `juma@walimushare.tz` — ameshare 2, maktaba imefungwa
- `asha@walimushare.tz` — ameshare 2, maktaba imefungwa
- `baraka@walimushare.tz` — ameshare 2, maktaba imefungwa

## Ufikiaji na mpangilio

`WALIMU_REQUIRED_SHARES=0` kwa default: maktaba ni huria kwa kila mwalimu aliyeingia. Weka namba zaidi ya 0 tu kama unataka kurejesha sharti la kushare (haipendekezi).

- Mwalimu huchagua masomo yake wakati wa kujisajili (angalau somo moja).
- Dashibodi huonyesha masomo hayo, papers/notes zake, na walimu wanaoshare masomo hayo.
- `WALIMU_CURRENT_YEARS=2`: resources za mwaka wa sasa na mwaka mmoja uliopita ndizo huonekana kwa default; kichujio cha mwaka au `scope=all` hufungua miaka yote.
- Resources hupangwa kwa mwaka kisha tarehe ya kuwekwa.

## Marking scheme

Baada ya ku-upload paper:

1. `MarkingScheme` huundwa na status `pending`.
2. Background thread huchukua maandishi kutoka PDF, DOCX, TXT au picha.
3. Hujaribu OpenRouter, kisha Gemini.
4. Kama providers hazipatikani, scheme ya awali huundwa ili mwalimu asiwe hajui la kufanya.
5. UI hupoll `/resource/<pk>/scheme/status/` na ku-refresh ikikamilika.

UI inaonyesha lugha rahisi kwa mwalimu, sio majina ya modeli au provider.

## AI automation: kuvuta papers/notes kutoka mifumo mingine

`sync_library` husoma JSON feed za vyanzo vilivyowekwa na kuingiza resources mpya kwenye maktaba. Ni idempotent — item yenye `source_name` + `id` ile ile hairudiwi.

Feed format:

```json
{
  "resources": [
    {
      "id": "necta-2026-chem-1",
      "title": "Chemistry Paper 1 — 2026",
      "subject": "Chemistry",
      "kind": "paper",
      "form": "4",
      "year": 2026,
      "exam_type": "necta",
      "url": "https://example.org/files/chem-2026.pdf"
    }
  ]
}
```

Endesha:

```bash
python3 manage.py sync_library --source https://example.org/feed.json --name NECTA --dry-run
python3 manage.py sync_library            # inatumia WALIMU_INGEST_SOURCES
python3 manage.py sync_library --all-years  # pamoja na papers za zamani
```

Kwenye Railway, endesha kama cron job au kwa mkono:
`railway run python manage.py sync_library`. Weka vyanzo kwenye env `WALIMU_INGEST_SOURCES` (JSON list).

Weka keys kwenye `.env`:

```dotenv
OPENROUTER_API_KEY=...
GOOGLE_API_KEY=...
```

PDF ya scheme inapatikana kwenye `/resource/<pk>/scheme.pdf`.

## MwalimuConnect — ajira za walimu (database huru)

Sehemu ya **Ajira** ni mfumo wa matangazo ya kazi: mkuu wa shule aandika tangazo,
walimu waliothibitishwa wanaona na kuomba, mkuu anapata waombaji na kuchagua.
Imeunganishwa kwenye WalimuShare TZ lakini **ina database yake mwenyewe**.

- App: `ajira/`
- Database alias: `ajira` (`ajira.sqlite3` kwa local)
- Production: weka `AJIRA_DATABASE_URL` yake mwenyewe (PostgreSQL inashauriwa).
  Usiitumie `DATABASE_URL` ya WalimuShare kwa app hii.
- Router: `config/routers.py` inaelekeza models za `ajira` kwenye database ya `ajira`
  pekee; models nyingine zinabaki kwenye `default`.

### Hatua za kuandaa database

```bash
python3 manage.py migrate --database=ajira
```

Kwenye development, ukibadilisha models za `ajira`:

```bash
python3 manage.py makemigrations ajira
python3 manage.py migrate --database=ajira
```

### Kuongeza mkuu wa shule

Mkuu hajisajili. Msimamizi anamwongeza kwenye admin (`/admin/` → Wakuu wa shule)
au kwa command, kisha anampatia link ya kipekee:

```bash
python3 manage.py create_school_head "Neema John" "Shule ya Msingi Mwangaza" "Dodoma" "0755555555" \
  --district "Mpwapwa" --level primary --base-url https://walimu.example.tz
```

Link ya mkuu ni `/ajira/shule/<token>/`. Mkuu anaandika matangazo, kuona waombaji
(wakiwemo simu na barua pepe), na kuweka alama ya mahojiano / kuajiri / kukataa.
Usimpe link mtu asiyekutuma — mwenye link anaweza kuandika kwa niaba ya shule.

### Upande wa mwalimu

- `/ajira/` — matangazo yaliyo wazi (yanafungwa kwa tarehe na kikomo cha waombaji)
- `/ajira/<pk>/` — maelezo ya tangazo + fomu ya kuomba (inahitaji kuingia)
- `/ajira/zangu/` — maombi yake na hali yake

Mwalimu anapoomba, taarifa za `TeacherProfile` (jina, simu, mkoa, masomo, bio)
huhifadhiwa kama snapshot kwenye database ya `ajira`. Hakuna ForeignKey kati ya
database mbili.

## Integration with the existing system

WalimuShare TZ ni project huru. Inaweza kupokea taarifa za mwalimu kutoka mfumo mkuu:

```bash
curl -X POST http://127.0.0.1:8000/api/bridge/teacher/ \
  -H "Content-Type: application/json" \
  -H "X-Bridge-Token: dev-bridge-token-change-me" \
  -d '{
    "email": "mwalimu@example.com",
    "full_name": "Mwalimu Mfano",
    "region": "Dar es Salaam",
    "district": "Kinondoni",
    "school": "Jina la Shule",
    "phone": "0712345678",
    "subjects": ["Chemistry", "Physics"]
  }'
```

Endpoints:

- `POST /api/bridge/teacher/` — create/update teacher profile
- `GET /health/` — database and AI provider status
- `GET /api/districts/?region=<id>`
- `GET /api/schools/?q=<name>&district=<id>`

Ajira (MwalimuConnect) iko chini ya `/ajira/` na inatumia database yake
(`ajira`) — angalia sehemu ya "MwalimuConnect" hapo juu.

The legacy `.env` is read selectively for AI and bridge keys only. Its `DATABASE_URL` is deliberately not loaded, so this project does not touch the production database by accident. Set `DATABASE_URL` in this project's own `.env` or deployment environment when needed.

## Deploy kwenye Railway

`railway.toml` ipo tayari kwa Railpack: Gunicorn, pre-deploy migrations, collectstatic, na healthcheck `/health/`.

1. Add **PostgreSQL** kwenye project; Railway itaweka `DATABASE_URL`.
2. Ongeza **PostgreSQL ya pili** kwa ajira, kisha weka `AJIRA_DATABASE_URL` yake.
   Database hii ni huru kabisa na database ya WalimuShare.
3. Weka env: `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY=<random>`, `ALLOWED_HOSTS=<domain>`, `CSRF_TRUSTED_ORIGINS=https://<domain>`.
4. Weka AI keys: `OPENROUTER_API_KEY`, `GOOGLE_API_KEY`.
5. Uploads zinahitaji volume: mount volume kwenye `/data`, kisha weka `WALIMU_MEDIA_ROOT=/data/media`.
6. Baada ya deploy, endesha seeds mara moja:
   `railway run python manage.py import_geo`
   `railway run python manage.py seed_subjects`
7. Pre-deploy inaendesha migrations za database zote mbili. Kwa mkono:
   `railway run python manage.py migrate`
   `railway run python manage.py migrate --database=ajira`
8. Usiendeshe `seed_demo` production.

## Tests

```bash
python3 manage.py check
python3 manage.py test
```

Tests cover open library access, subject-focused dashboard, current-year filtering, registration subject rules, notes/paper uploads, offline marking scheme fallback, automation ingestion (import + dedupe + year filter), bridge sync and geo APIs.

## Useful commands

```bash
python3 manage.py import_geo
python3 manage.py seed_subjects
python3 manage.py seed_demo
python3 manage.py collectstatic --noinput
```

## Project layout

```text
config/                 Django settings and root URLs
config/routers.py       Router: app ya ajira -> database yake mwenyewe
ajira/                  MwalimuConnect: matangazo ya ajira, waombaji, dashibodi ya mkuu
hub/models.py           Region, District, School, Subject, TeacherProfile, Resource, MarkingScheme
hub/views.py            Pages, gating, uploads, APIs, bridge
hub/forms.py            Registration, profile and resource forms
hub/ai.py               Text extraction, providers, offline fallback, PDF
hub/ingestion.py        AI automation: kuvuta papers/notes kutoka feeds
hub/templates/hub/      Swahili UI templates
hub/static/hub/         CSS and JavaScript
hub/management/commands import_geo, seed_subjects, seed_demo, sync_library
data/                   Regions, districts and schools fixtures
```
