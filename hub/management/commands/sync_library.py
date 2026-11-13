from django.core.management.base import BaseCommand, CommandError

from hub.ingestion import sources_from_settings, sync_sources


class Command(BaseCommand):
    help = (
        "Huvuta papers na notes mpya kutoka mifumo mingine (JSON feeds) na "
        "kuziingiza kwenye maktaba. Ni idempotent: item zilizopo hazirudiwi."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            action="append",
            default=[],
            help="URL ya JSON feed ya chanzo (unaweza kurudia mara kadhaa).",
        )
        parser.add_argument("--name", default="", help="Jina la chanzo kwa --source.")
        parser.add_argument(
            "--limit", type=int, default=None, help="Idadi ya juu ya items kwa chanzo."
        )
        parser.add_argument(
            "--all-years",
            action="store_true",
            help="Ingiza hata papers za miaka ya nyuma (default: za sasa tu).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Onyesha nini kingeingizwa bila kuandika kwenye database.",
        )

    def handle(self, *args, **options):
        sources = sources_from_settings()
        for url in options["source"]:
            sources.append({"name": options["name"] or url, "url": url})
        if not sources:
            raise CommandError(
                "Hakuna chanzo. Tumia --source <url> au weka WALIMU_INGEST_SOURCES."
            )

        stats = sync_sources(
            sources,
            limit=options["limit"],
            all_years=options["all_years"],
            dry_run=options["dry_run"],
        )
        prefix = "[dry-run] " if options["dry_run"] else ""
        for source in stats["sources"]:
            self.stdout.write(
                f"{prefix}{source['name']}: {source['status']} ({source['items']} mpya)"
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix}mpya: {stats['created']}, zilizopo: {stats['exists']}, "
                f"zilizorukwa: {stats['skipped']}, makosa: {stats['error']}"
            )
        )
