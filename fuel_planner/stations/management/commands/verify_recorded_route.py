import json
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from fuel_planner.fuel.exceptions import NoFeasibleFuelPlan
from fuel_planner.routing.recorded import DALLAS, LOS_ANGELES, RecordedCorridor
from fuel_planner.routing.types import NoDrivingRoute
from fuel_planner.stations.catalog import DatabaseStationCatalog
from fuel_planner.stations.contracts import NoStationCatalog
from fuel_planner.trips.planner import TripPlanner


class Command(BaseCommand):
    help = "Replay the recorded Los Angeles–Dallas fuel purchases against the measured road legs."

    def add_arguments(self, parser):
        parser.add_argument(
            "--waypoints", type=Path, default=settings.BASE_DIRECTORY / "data" / "los-angeles-dallas-waypoints.json",
            help="A local JSON replay with station_ids and measured leg_meters.",
        )

    def handle(self, *args, **options):
        fixture = settings.PUBLIC_ROUTE_FIXTURE
        provider = RecordedCorridor(fixture)
        planner = TripPlanner(provider, provider, DatabaseStationCatalog())
        try:
            plan = planner.plan(LOS_ANGELES.name, DALLAS.name).fuel
        except (NoDrivingRoute, NoFeasibleFuelPlan, NoStationCatalog) as error:
            raise CommandError(str(error)) from None

        try:
            replay = json.loads(options["waypoints"].read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise CommandError("The waypoint replay file could not be read.") from error
        station_ids = [purchase.location.station.id for purchase in plan.purchases]
        if station_ids != replay["station_ids"]:
            raise CommandError("The selected stations differ from the recorded road replay.")

        capacity = planner.vehicle.tank_range_meters
        remaining = Decimal(capacity)
        fuel_purchases = [purchase.fuel_bought_meters for purchase in plan.purchases] + [0]
        for number, (distance, purchase) in enumerate(zip(replay["leg_meters"], fuel_purchases, strict=True), 1):
            remaining -= Decimal(distance)
            if remaining < 0:
                raise CommandError(f"The planned purchases cannot cover measured road leg {number}.")
            remaining = min(remaining + purchase, capacity)
        self.stdout.write(f"Verified {len(fuel_purchases)} road legs. Arrival fuel: {remaining / planner.vehicle.meters_per_gallon:.3f} gallons.")
