from django.core.management.base import BaseCommand

from ajira.models import SchoolHead


class Command(BaseCommand):
    help = "Ongeza mkuu wa shule na upate link yake ya kipekee."

    def add_arguments(self, parser):
        parser.add_argument("name", help="Jina la mkuu wa shule")
        parser.add_argument("school_name", help="Jina la shule")
        parser.add_argument("region", help="Mkoa")
        parser.add_argument("phone", help="Namba ya simu ya mkuu")
        parser.add_argument("--district", default="", help="Wilaya")
        parser.add_argument("--email", default="", help="Barua pepe")
        parser.add_argument(
            "--level",
            default=SchoolHead.Level.PRIMARY,
            choices=[choice for choice, _ in SchoolHead.Level.choices],
            help="Ngazi ya shule",
        )
        parser.add_argument(
            "--base-url",
            default="",
            help="Mf. https://walimu.example.tz — kuonyesha link kamili",
        )

    def handle(self, *args, **options):
        head = SchoolHead.objects.create(
            name=options["name"],
            school_name=options["school_name"],
            region=options["region"],
            district=options["district"],
            phone=options["phone"],
            email=options["email"],
            level=options["level"],
        )
        link = head.get_absolute_url()
        if options["base_url"]:
            link = options["base_url"].rstrip("/") + link
        self.stdout.write(self.style.SUCCESS(f"Mkuu ameongezwa: {head}"))
        self.stdout.write(f"Link ya mkuu: {link}")
