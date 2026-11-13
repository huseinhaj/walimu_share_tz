import io
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from hub.models import District, MarkingScheme, Region, Resource, Subject, TeacherProfile

DEMO_PASSWORD = "walimu123"


def make_pdf(title, subtitle, lines):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=title,
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"<b>{title}</b>", styles["Title"]),
        Paragraph(subtitle, styles["Normal"]),
        Spacer(1, 10),
    ]
    for line in lines:
        style = styles["Heading3"] if line.startswith("##") else styles["Normal"]
        text = line[2:].strip() if line.startswith("##") else line
        story.append(Paragraph(text, style))
        story.append(Spacer(1, 4))
    doc.build(story)
    return buffer.getvalue()


DEMO = [
    {
        "email": "neema@walimushare.tz",
        "name": "Neema John Mushi",
        "phone": "0712 345 678",
        "region": "Kigoma",
        "district": "Kigoma Mc",
        "school": "Kigoma Secondary School",
        "bio": "Mwalimu wa Chemistry na Biology, mzoefu wa miaka 9. Napenda kushare papers za mkoa wa Kigoma.",
        "subjects": ["Chemistry", "Biology"],
        "resources": [
            {
                "subject": "Chemistry",
                "kind": "paper",
                "title": "Chemistry Mock 2026 — Kigoma",
                "description": "Mock ya kwanza ya Form IV, Kigoma. Ina maswali ya organic, acids na mole concept.",
                "form": "4",
                "year": 2026,
                "term": "first",
                "exam_type": "mock",
                "lines": [
                    "## SECTION A (20 Marks)",
                    "1. (a) Taja aina tatu za bonding na toa mfano mmoja kwa kila aina. (6 marks)",
                    "(b) Eleza kwa nini NaCl ina kiwango cha juu cha melting point. (4 marks)",
                    "2. (a) Andika balanced equation ya reaction kati ya dilute hydrochloric acid na calcium carbonate. (4 marks)",
                    "(b) Calculate the volume of CO2 produced at s.t.p when 10 g of CaCO3 reacts completely. (6 marks)",
                    "## SECTION B (40 Marks)",
                    "3. Kwa kutumia mfano wa ethane, eleza process ya substitution reaction. (10 marks)",
                    "4. (a) Tumia mole concept kuhesabu mass ya 0.25 moles ya sodium hydroxide. (6 marks)",
                    "(b) 25 cm3 ya NaOH 0.1M ilitumiwa kutoa neutralize 20 cm3 ya HCl. Tafuta molarity ya HCl. (8 marks)",
                    "5. Eleza kwa ufupi madhara ya uchafuzi wa maji kwa mazingira na jinsi ya kuzuia. (10 marks)",
                ],
                "scheme": """# Marking Scheme — Chemistry Mock 2026 (Form IV)

**Jumla ya alama: 60**

## SECTION A

### Swali 1
**(a) Aina za bonding (6 marks)**
- Ionic bond — mfano NaCl: uhamishaji wa electrons kutoka metal hadi non-metal (2)
- Covalent bond — mfano H2O: kushirikiana electrons (2)
- Metallic bond — mfano Fe: cations kwenye sea of delocalised electrons (2)

**(b) Melting point ya NaCl (4 marks)**
NaCl ina giant ionic lattice yenye strong electrostatic forces between oppositely charged ions (2). Nguvu hizi zinahitaji nishati nyingi kuvunjika, hivyo melting point ni juu (2).

### Swali 2
**(a) Balanced equation (4 marks)**
CaCO3(s) + 2HCl(aq) → CaCl2(aq) + H2O(l) + CO2(g)
Alama: formula sahihi (2), balancing (2).

**(b) Volume ya CO2 (6 marks)**
- Molar mass CaCO3 = 100 g/mol (1)
- Moles = 10/100 = 0.1 mol (2)
- Moles CO2 = 0.1 mol (1)
- Volume = 0.1 × 22.4 = 2.24 dm3 (2)

## SECTION B

### Swali 3 — Substitution (10 marks)
- Ethane + Cl2 kwa mwanga wa UV (2)
- C2H6 + Cl2 → C2H5Cl + HCl (3)
- Radical mechanism: initiation, propagation, termination (3)
- Sabuni/klorini hubadilisha atom ya H moja kwa moja (2)

### Swali 4
**(a) Mass ya NaOH (6 marks)**
- Molar mass NaOH = 40 g/mol (2)
- Mass = 0.25 × 40 = 10 g (4)

**(b) Molarity ya HCl (8 marks)**
- Moles NaOH = 0.025 × 0.1 = 0.0025 mol (2)
- Ratio NaOH:HCl = 1:1, hivyo moles HCl = 0.0025 mol (2)
- Molarity = 0.0025 / 0.020 = 0.125 M (3)
- Unit sahihi (1)

### Swali 5 — Uchafuzi wa maji (10 marks)
- Sababu: maji taka, kemikali za kilimo, taka za viwanda (4)
- Madhara: magonjwa, vifo vya samaki, uharibifu wa ecosystem (3)
- Kuzuia: kusafisha maji, sheria, elimu ya jamii (3)

## Mwongozo kwa mwalimu
Kubali njia mbadala zilizo sahihi. Kwa hesabu, toa alama za formula, substitution na jibu la mwisho lenye unit.
""",
            },
            {
                "subject": "Biology",
                "kind": "notes",
                "title": "Biology Notes — Genetics na Heredity",
                "description": "Notes za Form IV kuhusu genetics, mitosis, meiosis na inheritance.",
                "form": "4",
                "year": 2026,
                "term": "first",
                "exam_type": "",
                "lines": [
                    "## Genetics",
                    "Genetics ni somo la urithi wa sifa kutoka kwa wazazi hadi kwa watoto.",
                    "## Mitosis",
                    "Mitosis ni mgawanyiko wa seli unaozalisha seli mbili zinazofanana na seli mama.",
                    "Hatua: prophase, metaphase, anaphase, telophase.",
                    "## Meiosis",
                    "Meiosis huzalisha gametes zenye nusu ya idadi ya chromosomes.",
                    "## Mendelian inheritance",
                    "Sheria ya kwanza: segregation of alleles. Sheria ya pili: independent assortment.",
                    "Mfano: cross ya Tt × Tt hutoa 3 tall : 1 short.",
                ],
            },
            {
                "subject": "Chemistry",
                "kind": "notes",
                "title": "Chemistry Notes — Mole Concept",
                "description": "Maelezo ya mole concept, molar mass, na mahesabu ya stoichiometry.",
                "form": "3",
                "year": 2026,
                "term": "first",
                "exam_type": "",
                "lines": [
                    "## Mole concept",
                    "Mole moja ina 6.022 × 10^23 particles (Avogadro's number).",
                    "## Molar mass",
                    "Molar mass ni mass ya mole moja ya substance kwa gramu.",
                    "Mfano: H2O = (2 × 1) + 16 = 18 g/mol.",
                    "## Moles formula",
                    "Moles = mass / molar mass.",
                    "Moles = volume / 22.4 kwa gas at s.t.p.",
                    "## Stoichiometry",
                    "Tumia balanced equation kupata ratio ya moles.",
                ],
            },
        ],
    },
    {
        "email": "juma@walimushare.tz",
        "name": "Juma Hamisi Mwakyusa",
        "phone": "0754 223 344",
        "region": "Mbeya",
        "district": "Mbeya Cc",
        "school": "Mbeya Day Secondary School",
        "bio": "Mwalimu wa Physics na Mathematics. Nahubiri kujifunza kupitia papers za walimu wenzangu.",
        "subjects": ["Physics", "Mathematics"],
        "resources": [
            {
                "subject": "Physics",
                "kind": "paper",
                "title": "Physics Midterm 2026 — Mbeya",
                "description": "Midterm ya Form III: mechanics, pressure na heat.",
                "form": "3",
                "year": 2026,
                "term": "first",
                "exam_type": "midterm",
                "lines": [
                    "## SECTION A",
                    "1. Define velocity and state its SI unit. (3 marks)",
                    "2. A car accelerates from 10 m/s to 30 m/s in 5 seconds. Calculate its acceleration. (5 marks)",
                    "3. Explain why a sharp knife cuts better than a blunt one. (4 marks)",
                    "## SECTION B",
                    "4. A block of mass 5 kg is pulled with a force of 20 N on a rough surface. If friction is 5 N, calculate the acceleration. (8 marks)",
                    "5. Describe an experiment to verify the law of conservation of energy. (10 marks)",
                ],
                "scheme": """# Marking Scheme — Physics Midterm 2026 (Form III)

**Jumla ya alama: 30**

## SECTION A

### Swali 1 (3 marks)
- Velocity ni speed katika direction maalum (2)
- SI unit: m/s (1)

### Swali 2 (5 marks)
- a = (v - u) / t (2)
- a = (30 - 10) / 5 (2)
- a = 4 m/s² (1)

### Swali 3 (4 marks)
Sharp knife ina eneo dogo la contact (2), hivyo pressure ni kubwa kwa force ile ile (P = F/A) (2).

## SECTION B

### Swali 4 (8 marks)
- Net force = 20 - 5 = 15 N (3)
- F = ma → a = F/m (2)
- a = 15/5 = 3 m/s² (3)

### Swali 5 (10 marks)
- Set up: inclined plane, trolley, metre rule, stopwatch (3)
- Measure height h na velocity v (2)
- Compute PE = mgh na KE = ½mv² (3)
- Ongeza friction losses na uonyeshe PE ≈ KE + losses (2)

## Mwongozo kwa mwalimu
Kubali majibu yenye units sahihi. Kwa hesabu, toa alama kwa formula, substitution na jibu.
""",
            },
            {
                "subject": "Mathematics",
                "kind": "notes",
                "title": "Mathematics Notes — Quadratic Equations",
                "description": "Njia za kutatua quadratic equations: factorisation, completing the square na formula.",
                "form": "3",
                "year": 2026,
                "term": "second",
                "exam_type": "",
                "lines": [
                    "## Quadratic equation",
                    "Equation ya form ax² + bx + c = 0, ambapo a ≠ 0.",
                    "## Factorisation",
                    "Tafuta factors mbili zinazozidisha kupata ac na kujumlisha kupata b.",
                    "Mfano: x² + 5x + 6 = (x + 2)(x + 3).",
                    "## Completing the square",
                    "x² + bx = (x + b/2)² - (b/2)².",
                    "## Quadratic formula",
                    "x = [-b ± √(b² - 4ac)] / 2a.",
                    "## Discriminant",
                    "b² - 4ac > 0: roots mbili; = 0: root moja; < 0: hakuna real roots.",
                ],
            },
        ],
    },
    {
        "email": "asha@walimushare.tz",
        "name": "Asha Said Mwinyi",
        "phone": "0768 112 233",
        "region": "Dodoma",
        "district": "Dodoma Cc",
        "school": "Dodoma Girls Secondary School",
        "bio": "Mwalimu wa Mathematics na Geography, Dodoma. Natoa notes za mada ngumu kwa lugha rahisi.",
        "subjects": ["Mathematics", "Geography"],
        "resources": [
            {
                "subject": "Mathematics",
                "kind": "paper",
                "title": "Mathematics Terminal 2026 — Dodoma",
                "description": "Mtihani wa muhula wa pili, Form II: algebra, geometry na statistics.",
                "form": "2",
                "year": 2026,
                "term": "second",
                "exam_type": "terminal",
                "lines": [
                    "## SECTION A",
                    "1. Simplify: 3(2x - 4) + 5x. (4 marks)",
                    "2. Solve for x: 2x + 7 = 19. (4 marks)",
                    "3. Find the area of a triangle with base 12 cm and height 8 cm. (4 marks)",
                    "## SECTION B",
                    "4. The mean of five numbers is 12. If four numbers are 8, 10, 14 and 15, find the fifth number. (8 marks)",
                    "5. A ladder 10 m long leans against a wall. If the foot is 6 m from the wall, how high does the ladder reach? (10 marks)",
                ],
                "scheme": """# Marking Scheme — Mathematics Terminal 2026 (Form II)

**Jumla ya alama: 30**

### Swali 1 (4 marks)
3(2x - 4) + 5x = 6x - 12 + 5x = 11x - 12.

### Swali 2 (4 marks)
2x = 19 - 7 = 12 → x = 6.

### Swali 3 (4 marks)
Area = ½ × base × height = ½ × 12 × 8 = 48 cm².

### Swali 4 (8 marks)
- Total = 5 × 12 = 60 (3)
- Sum ya numbers nne = 8 + 10 + 14 + 15 = 47 (3)
- Fifth number = 60 - 47 = 13 (2)

### Swali 5 (10 marks)
- Pythagoras: h² + 6² = 10² (4)
- h² = 100 - 36 = 64 (3)
- h = 8 m (3)
""",
            },
            {
                "subject": "Geography",
                "kind": "notes",
                "title": "Geography Notes — Climate of Tanzania",
                "description": "Notes za Form II kuhusu tabianchi, mvua na athari za kijiografia.",
                "form": "2",
                "year": 2026,
                "term": "second",
                "exam_type": "",
                "lines": [
                    "## Climate",
                    "Tanzania ina climate ya tropical, lakini altitude hubadilisha hali ya hewa.",
                    "## Rainfall",
                    "Mvua nyingi hupatikana kaskazini na pwani; maeneo ya kati ni makavu.",
                    "## Factors",
                    "Latitude, altitude, distance from the sea, na wind patterns.",
                    "## Seasons",
                    "Kiangazi na masika ni misimu mikuu ya mvua.",
                ],
            },
        ],
    },
    {
        "email": "baraka@walimushare.tz",
        "name": "Baraka Emmanuel Kessy",
        "phone": "0713 998 877",
        "region": "Dar Es Salaam",
        "district": "Ilala Mc",
        "school": "Ilala Secondary School",
        "bio": "Mwalimu wa English na Kiswahili, Dar es Salaam. Nita-share papers za lugha kila muhula.",
        "subjects": ["English Language", "Kiswahili"],
        "resources": [
            {
                "subject": "English Language",
                "kind": "paper",
                "title": "English Language Test 2026 — Dar es Salaam",
                "description": "Comprehension, grammar na composition kwa Form I.",
                "form": "1",
                "year": 2026,
                "term": "first",
                "exam_type": "monthly",
                "lines": [
                    "## SECTION A: COMPREHENSION",
                    "Read the passage and answer the questions that follow.",
                    "## SECTION B: GRAMMAR",
                    "1. Choose the correct word: She ___ to school every day. (go/goes)",
                    "2. Change to past tense: They write a letter.",
                    "## SECTION C: COMPOSITION",
                    "Write a composition of about 150 words about your first day at secondary school.",
                ],
                "scheme": """# Marking Scheme — English Language Test 2026 (Form I)

## SECTION A: COMPREHENSION
- Alama kwa majibu sahihi kulingana na passage (10)
- Majibu yasiyokamilika hupata nusu ya alama (5)

## SECTION B: GRAMMAR
1. goes (2)
2. They wrote a letter. (2)
3. Majibu mengine ya grammar kulingana na swali (6)

## SECTION C: COMPOSITION (20)
- Content (8)
- Language (8)
- Structure and mechanics (4)

**Jumla: 40**
""",
            },
            {
                "subject": "Kiswahili",
                "kind": "notes",
                "title": "Kiswahili Notes — Ushairi",
                "description": "Notes za Form III kuhusu ushairi, bahari na vipengele vya shairi.",
                "form": "3",
                "year": 2026,
                "term": "first",
                "exam_type": "",
                "lines": [
                    "## Ushairi",
                    "Ushairi ni sanaa ya kutumia maneno kwa mtindo wa kishairi.",
                    "## Bahari za ushairi",
                    "Bahari ni mfumo wa vina na mizani katika shairi.",
                    "Mifano: bahari ya kati, bahari ya tatu, bahari ya nne.",
                    "## Vipengele",
                    "Mizani, vina, urari, na maudhui.",
                ],
            },
        ],
    },
]


class Command(BaseCommand):
    help = "Create demo teachers and resources so the interface can be previewed."

    def handle(self, *args, **options):
        if not Region.objects.exists():
            raise CommandError("Hakuna mikoa. Kwanza endesha: python manage.py import_geo")
        if not Subject.objects.exists():
            raise CommandError("Hakuna masomo. Kwanza endesha: python manage.py seed_subjects")

        created_count = 0
        repaired_count = 0
        for index, data in enumerate(DEMO):
            region = Region.objects.filter(name=data["region"]).first()
            district = District.objects.filter(
                region=region, name=data["district"]
            ).first() if region else None
            if not region or not district:
                self.stderr.write(
                    f"Skipping {data['name']}: region/district haipo ({data['region']}/{data['district']})"
                )
                continue

            user, _ = User.objects.get_or_create(
                username=data["email"], defaults={"email": data["email"]}
            )
            user.email = data["email"]
            user.set_password(DEMO_PASSWORD)
            user.save()

            profile, _ = TeacherProfile.objects.get_or_create(
                user=user, defaults={"full_name": data["name"]}
            )
            profile.full_name = data["name"]
            profile.phone = data["phone"]
            profile.region = region
            profile.district = district
            profile.school = None
            profile.school_name = data["school"]
            profile.bio = data["bio"]
            profile.is_verified = True
            profile.save()
            profile.subjects_taught.set(Subject.objects.filter(name__in=data["subjects"]))

            for resource_index, resource_data in enumerate(data["resources"]):
                subject = Subject.objects.get(name=resource_data["subject"])
                existing = Resource.objects.filter(
                    teacher=profile, title=resource_data["title"]
                ).first()
                if existing:
                    if existing.file and existing.file.storage.exists(existing.file.name):
                        continue
                    pdf = make_pdf(
                        resource_data["title"],
                        f"{subject.name} • {resource_data['description']}",
                        resource_data["lines"],
                    )
                    existing.file.save(
                        f"{subject.slug}-{resource_index}.pdf",
                        ContentFile(pdf),
                        save=False,
                    )
                    existing.original_filename = resource_data["title"] + ".pdf"
                    existing.file_size = len(pdf)
                    existing.file_ext = "pdf"
                    existing.save(
                        update_fields=[
                            "file",
                            "original_filename",
                            "file_size",
                            "file_ext",
                        ]
                    )
                    repaired_count += 1
                    continue
                pdf = make_pdf(
                    resource_data["title"],
                    f"{subject.name} • {resource_data['description']}",
                    resource_data["lines"],
                )
                resource = Resource(
                    teacher=profile,
                    subject=subject,
                    kind=resource_data["kind"],
                    title=resource_data["title"],
                    description=resource_data["description"],
                    form=resource_data["form"],
                    year=resource_data["year"],
                    term=resource_data["term"],
                    exam_type=resource_data["exam_type"],
                    original_filename=resource_data["title"] + ".pdf",
                    file_size=len(pdf),
                    file_ext="pdf",
                )
                resource.file.save(
                    f"{subject.slug}-{resource_index}.pdf", ContentFile(pdf), save=False
                )
                resource.save()
                if resource.kind == Resource.Kind.PAPER and resource_data.get("scheme"):
                    MarkingScheme.objects.create(
                        resource=resource,
                        content=resource_data["scheme"],
                        status=MarkingScheme.Status.READY,
                        method="demo",
                        model_used="sample",
                        source_chars=len("\n".join(resource_data["lines"])),
                        generated_at=timezone.now(),
                    )
                Resource.objects.filter(pk=resource.pk).update(
                    created_at=timezone.now() - timedelta(days=index * 2 + resource_index)
                )
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo resources created: {created_count}, media repaired: {repaired_count}. "
                f"Login: neema@walimushare.tz / {DEMO_PASSWORD} (unlocked) • "
                f"juma@walimushare.tz / {DEMO_PASSWORD} (locked demo)"
            )
        )
