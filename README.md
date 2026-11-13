# WalimuShare TZ

Jukwaa huru la walimu wa O-Level Tanzania kushare notes na papers, kupata marking scheme ya AI, na kufungua maktaba ya walimu wengine.

## Features

- Kadi za masomo 23 za O-Level zenye rangi, ikoni na tagline.
- Kushare notes, papers, praktikali, vitabu na resources nyingine.
- Kila resource inaonyesha jina la mwalimu, shule, wilaya na mkoa.
- Marking scheme ya AI huanza mara moja baada ya ku-upload paper.
- OpenRouter kwanza, Gemini kama fallback, kisha offline scaffold.
- Gating: mwalimu anahitaji shares 3 zilizochapishwa kufungua maktaba yote. Owner huona resource yake kila wakati.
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
python3 manage.py runserver
```

Fungua `http://127.0.0.1:8000`.

## Demo accounts

Password zote ni `walimu123`:

- `neema@walimushare.tz` — ameshare 3, maktaba imefunguka
- `juma@walimushare.tz` — ameshare 2, maktaba imefungwa
- `asha@walimushare.tz` — ameshare 2, maktaba imefungwa
- `baraka@walimushare.tz` — ameshare 2, maktaba imefungwa

## Sharing rule

`WALIMU_REQUIRED_SHARES=3` kwa default. Resource inahesabiwa kama share ikiwa `status=published`. Mwalimu mwenye shares chini ya kiwango anaona metadata lakini hawezi kufungua faili au marking scheme ya walimu wengine. Owner huona kila kitu chake.

## AI marking scheme

Baada ya ku-upload paper:

1. `MarkingScheme` huundwa na status `pending`.
2. Background thread huchukua maandishi kutoka PDF, DOCX, TXT au picha.
3. AI hujaribu OpenRouter, kisha Gemini.
4. Kama providers hazipatikani, offline scaffold huundwa ili mwalimu asiwe hajui la kufanya.
5. UI hupoll `/resource/<pk>/scheme/status/` na ku-refresh ikikamilika.

Weka keys kwenye `.env`:

```dotenv
OPENROUTER_API_KEY=...
GOOGLE_API_KEY=...
```

PDF ya scheme inapatikana kwenye `/resource/<pk>/scheme.pdf`.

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

The legacy `.env` is read selectively for AI and bridge keys only. Its `DATABASE_URL` is deliberately not loaded, so this project does not touch the production database by accident. Set `DATABASE_URL` in this project's own `.env` or deployment environment when needed.

## Deploy kwenye Railway

`railway.toml` ipo tayari kwa Railpack: Gunicorn, pre-deploy migrations, collectstatic, na healthcheck `/health/`.

1. Add **PostgreSQL** kwenye project; Railway itaweka `DATABASE_URL`.
2. Weka env: `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY=<random>`, `ALLOWED_HOSTS=<domain>`, `CSRF_TRUSTED_ORIGINS=https://<domain>`.
3. Weka AI keys: `OPENROUTER_API_KEY`, `GOOGLE_API_KEY`.
4. Uploads zinahitaji volume: mount volume kwenye `/data`, kisha weka `WALIMU_MEDIA_ROOT=/data/media`.
5. Baada ya deploy, endesha seeds mara moja:
   `railway run python manage.py import_geo`
   `railway run python manage.py seed_subjects`
6. Usiendeshe `seed_demo` production.

## Tests

```bash
python3 manage.py check
python3 manage.py test
```

Tests cover landing/subject rendering, gating, locked downloads, notes/paper uploads, AI offline fallback, bridge sync and geo APIs.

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
hub/models.py           Region, District, School, Subject, TeacherProfile, Resource, MarkingScheme
hub/views.py            Pages, gating, uploads, APIs, bridge
hub/forms.py            Registration, profile and resource forms
hub/ai.py               Text extraction, providers, offline fallback, PDF
hub/templates/hub/      Swahili UI templates
hub/static/hub/         CSS and JavaScript
hub/management/commands import_geo, seed_subjects, seed_demo
data/                   Regions, districts and schools fixtures
```
