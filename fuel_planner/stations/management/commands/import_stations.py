from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from fuel_planner.stations.importing import activate_snapshot


class Command(BaseCommand):
    help = "Activate a station snapshot from Spotter prices and verified station coordinates."

    def add_arguments(self, parser):
        parser.add_argument("--prices", type=Path, required=True)
        parser.add_argument("--matches", type=Path, required=True)

    def handle(self, *args, **options):
        try:
            snapshot = activate_snapshot(
                options["prices"].read_text(encoding="utf-8-sig"),
                options["matches"].read_text(encoding="utf-8-sig"),
            )
        except (OSError, ValueError) as error:
            raise CommandError(str(error)) from None
        self.stdout.write(
            f"Activated {snapshot.pk[:12]} with {snapshot.confirmed_station_count:,} verified stations "
            f"out of {snapshot.domestic_station_count:,} U.S. IDs across {snapshot.source_rows:,} CSV rows."
        )
