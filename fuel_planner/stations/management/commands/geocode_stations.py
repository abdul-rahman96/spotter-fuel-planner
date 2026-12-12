import csv
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from fuel_planner.integrations.geoapify.transport import GeoapifyTransport
from fuel_planner.routing.types import ProviderUnavailable
from fuel_planner.stations.geocoding import MAXIMUM_BATCH_SIZE, station_outcomes
from fuel_planner.stations.identity import build_ambiguous_aliases
from fuel_planner.stations.importing import UNITED_STATES, read_prices


class Command(BaseCommand):
    help = "Create a verified station manifest using offline Geoapify batch calls."

    def add_arguments(self, parser):
        parser.add_argument("--prices", type=Path, required=True)
        parser.add_argument("--output", type=Path, required=True)
        parser.add_argument("--state", action="append", choices=sorted(UNITED_STATES))
        parser.add_argument("--limit", type=int, default=MAXIMUM_BATCH_SIZE)
        parser.add_argument("--offset", type=int, default=0)
        parser.add_argument("--wait-seconds", type=int, default=300)

    def handle(self, *args, **options):
        limit, offset = options["limit"], options["offset"]
        if limit < 1 or offset < 0 or options["wait_seconds"] < 5:
            raise CommandError("Limit and wait time must be positive, and offset cannot be negative.")
        if limit > MAXIMUM_BATCH_SIZE:
            raise CommandError(f"Each manifest can contain at most {MAXIMUM_BATCH_SIZE} station requests.")
        prices, output = options["prices"], options["output"]
        if prices.resolve() == output.resolve():
            raise CommandError("The price input and output manifest must use different paths.")
        if not settings.GEOAPIFY_API_KEY:
            raise CommandError("The Geoapify API key is missing.")
        temporary_path = None
        try:
            _, profiles = read_prices(prices.read_text(encoding="utf-8-sig"))
            aliases = build_ambiguous_aliases(profiles)
            eligible = sorted((key, profile) for key, profile in profiles.items()
                              if not options["state"] or profile.state in options["state"])
            selected = dict(eligible[offset:offset + limit])
            selected_count = len(selected)
            if not selected_count:
                raise ValueError("No stations match the requested slice.")
            matched_count = 0
            with NamedTemporaryFile(mode="w", newline="", encoding="utf-8", dir=output.parent, delete=False) as stream:
                temporary_path = Path(stream.name)
                writer = csv.writer(stream)
                writer.writerow(("station_id", "latitude", "longitude", "source"))
                for station_id, match, reason in station_outcomes(
                    GeoapifyTransport(settings.GEOAPIFY_API_KEY), selected, options["wait_seconds"], aliases,
                ):
                    if match is not None:
                        matched_count += 1
                        writer.writerow((station_id, match.coordinates.latitude, match.coordinates.longitude, match.source))
                    else:
                        self.stdout.write(f"Unverified station {station_id} ({reason})")
            if not matched_count:
                raise ValueError("No station results could be verified.")
            temporary_path.replace(output)
        except (KeyError, OSError, TypeError, ValueError, ProviderUnavailable) as error:
            raise CommandError(str(error)) from None
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
        self.stdout.write(f"Verified {matched_count:,} of {selected_count:,} requested stations.")
