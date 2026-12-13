import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from unittest import TestCase

from fuel_planner.fuel.vehicle import VehicleSpecification
from fuel_planner.trips.fixture_provider import FixtureProvider
from fuel_planner.trips.planner import TripPlanner
from fuel_planner.trips.presentation import plan_response


class IndependentPlannerTests(TestCase):
    def test_planner_import_and_execution_without_django(self):
        environment = {key: value for key, value in os.environ.items() if key != "DJANGO_SETTINGS_MODULE"}
        result = subprocess.run(
            [
                sys.executable, "-S", "-c",
                "from fuel_planner.trips.fixture_provider import FixtureProvider; "
                "from fuel_planner.trips.planner import TripPlanner; "
                "fixture = FixtureProvider(); "
                "assert len(TripPlanner(fixture, fixture, fixture).plan('Demo Origin', 'Demo Finish').fuel.purchases) == 2",
            ],
            cwd=Path(__file__).resolve().parents[2],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_non_integral_tank_capacity_reaches_presentation(self):
        vehicle = VehicleSpecification(maximum_range_miles=500, miles_per_gallon=8)
        self.assertEqual(vehicle.tank_gallons, Decimal("62.5"))
        fixture = FixtureProvider()
        result = TripPlanner(fixture, fixture, fixture, vehicle).plan("Demo Origin", "Demo Short Trip")
        payload = plan_response(result, 0)
        self.assertEqual(payload["assumptions"]["starting_gallons"], 62.5)
        self.assertEqual(payload["gallons_consumed"], "16.250022")
