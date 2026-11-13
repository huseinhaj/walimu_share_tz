from django.core.management.base import BaseCommand
from django.utils.text import slugify

from hub.models import Subject

SUBJECTS = [
    # name, code, color, soft, icon, tagline
    ("Civics", "CIV", "#0284c7", "#e0f2fe", "landmark", "Uraia, haki na wajibu wa mwananchi."),
    ("History", "HIS", "#b45309", "#fef3c7", "scroll", "Safari ya Tanzania na dunia kwa nyakati."),
    ("Geography", "GEO", "#16a34a", "#dcfce7", "globe", "Ardhi, tabianchi na mahusiano ya binadamu."),
    ("Kiswahili", "KIS", "#dc2626", "#fee2e2", "language", "Lugha ya taifa, fasihi na utamaduni."),
    ("English Language", "ENG", "#7c3aed", "#ede9fe", "language", "Grammar, comprehension and composition."),
    ("Physics", "PHY", "#2563eb", "#dbeafe", "atom", "Nguvu, mwendo, umeme na mawimbi."),
    ("Chemistry", "CHE", "#059669", "#d1fae5", "flask", "Maada, miitikio na maabara."),
    ("Biology", "BIO", "#65a30d", "#ecfccb", "leaf", "Viumbe hai, mwili na mazingira."),
    ("Mathematics", "MAT", "#db2777", "#fce7f3", "calculator", "Namba, aljebra, jiometri na takwimu."),
    ("Book Keeping", "BOK", "#0d9488", "#ccfbf1", "ledger", "Daftari, hesabu na taarifa za fedha."),
    ("Commerce", "COM", "#ea580c", "#ffedd5", "store", "Biashara, masoko na uchumi."),
    ("Agriculture", "AGR", "#4d7c0f", "#f7fee7", "sprout", "Kilimo, mifugo na mazingira."),
    ("Computer Studies", "CSC", "#4f46e5", "#e0e7ff", "chip", "Kompyuta, taarifa na teknolojia."),
    ("Fine Art", "FAR", "#c026d3", "#fae8ff", "palette", "Uchoraji, ubunifu na sanaa."),
    ("Music", "MUS", "#e11d48", "#ffe4e6", "music", "Muziki, nyimbo na sanaa ya sauti."),
    ("Physical Education", "PED", "#0891b2", "#cffafe", "dumbbell", "Mazoezi, afya na michezo."),
    ("French", "FRE", "#1d4ed8", "#dbeafe", "flag", "Lugha ya Kifaransa kwa mawasiliano."),
    ("Arabic", "ARA", "#a16207", "#fef9c3", "language", "Lugha ya Kiarabu na fasihi yake."),
    ("Islamic Knowledge", "ISL", "#15803d", "#dcfce7", "mosque", "Imani, ibada na maadili ya Kiislamu."),
    ("Bible Knowledge", "BIB", "#9333ea", "#f3e8ff", "cross", "Biblia, imani na maadili ya Kikristo."),
    ("Chinese", "CHI", "#b91c1c", "#fee2e2", "language", "Lugha ya Kichina kwa mawasiliano."),
    ("Additional Mathematics", "ADM", "#be123c", "#ffe4e6", "calculator", "Hisabati ya kina kwa wanafunzi mahiri."),
    ("Information & Computer Studies", "ICS", "#0e7490", "#cffafe", "network", "Teknolojia ya habari na mawasiliano."),
]


class Command(BaseCommand):
    help = "Seed the O-Level subject catalogue used by the subject cards."

    def handle(self, *args, **options):
        for index, (name, code, color, soft, icon, tagline) in enumerate(SUBJECTS, start=1):
            Subject.objects.update_or_create(
                name=name,
                defaults={
                    "slug": slugify(name),
                    "code": code,
                    "color": color,
                    "color_soft": soft,
                    "icon": icon,
                    "tagline": tagline,
                    "description": tagline,
                    "forms": "1,2,3,4",
                    "order": index * 10,
                    "is_active": True,
                },
            )
        self.stdout.write(self.style.SUCCESS(f"Subjects ready: {Subject.objects.count()}"))
