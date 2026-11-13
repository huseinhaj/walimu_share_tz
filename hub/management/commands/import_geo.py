import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from hub.models import District, Region, School


class Command(BaseCommand):
    help = "Import regions, districts and schools from the field_management fixtures."

    def add_arguments(self, parser):
        parser.add_argument("--skip-schools", action="store_true", help="Import only regions/districts")

    @transaction.atomic
    def handle(self, *args, **options):
        data_dir = Path(settings.BASE_DIR) / "data"
        regions_raw = json.loads((data_dir / "regions.json").read_text())
        districts_raw = json.loads((data_dir / "districts.json").read_text())

        region_map = {}
        for row in regions_raw:
            legacy_id = row["pk"]
            region, _ = Region.objects.update_or_create(
                legacy_id=legacy_id,
                defaults={"name": row["fields"]["name"]},
            )
            region_map[legacy_id] = region
        self.stdout.write(f"Regions: {len(region_map)}")

        district_map = {}
        for row in districts_raw:
            legacy_id = row["pk"]
            region = region_map.get(row["fields"]["region"])
            if not region:
                continue
            district, _ = District.objects.update_or_create(
                legacy_id=legacy_id,
                defaults={"name": row["fields"]["name"], "region": region},
            )
            district_map[legacy_id] = district
        self.stdout.write(f"Districts: {len(district_map)}")

        if options["skip_schools"]:
            return

        schools_raw = json.loads((data_dir / "schools.json").read_text())
        batch = []
        created = 0
        seen = set()
        for row in schools_raw:
            legacy_id = row["pk"]
            if legacy_id in seen:
                continue
            seen.add(legacy_id)
            district = district_map.get(row["fields"]["district"])
            if not district:
                continue
            batch.append(
                School(
                    legacy_id=legacy_id,
                    name=row["fields"]["name"],
                    district=district,
                    level=row["fields"].get("level", ""),
                )
            )
            if len(batch) >= 1000:
                School.objects.bulk_create(batch, ignore_conflicts=True)
                created += len(batch)
                batch = []
        if batch:
            School.objects.bulk_create(batch, ignore_conflicts=True)
            created += len(batch)
        self.stdout.write(
            self.style.SUCCESS(
                f"Schools processed: {created}. Total in DB: {School.objects.count()}"
            )
        )
