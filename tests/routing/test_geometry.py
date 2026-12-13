from decimal import Decimal
from unittest import TestCase

from fuel_planner.fuel.optimizer import plan_fuel
from fuel_planner.fuel.types import METERS_PER_MILE, Station
from fuel_planner.routing.geoapify import extract_driving_route
from fuel_planner.routing.geometry import RouteIndex
from fuel_planner.routing.types import Coordinates, DrivingRoute
from fuel_planner.service import find_route_stations
from fuel_planner.stations.catalog import CatalogSelection


class GeometryTests(TestCase):
    def test_route_revisiting_one_station_preserves_its_feasible_later_pass(self):
        location = Coordinates(35, -104)
        route = DrivingRoute(
            (Coordinates(35, -105), location, Coordinates(35, -101), location, Coordinates(35, -106)),
            tuple(round(length * METERS_PER_MILE) for length in (50, 220, 220, 80)),
            "test fixture",
        )
        catalog = CatalogSelection("test", 1, 1, (Station("stop", "Fuel", location, Decimal("3")),))
        stations = find_route_stations(route, catalog)
        self.assertEqual([round(stop.route_meter / METERS_PER_MILE) for stop in stations], [50, 490])
        plan = plan_fuel(route.distance_meters, stations)
        self.assertEqual(
            [round(plan.purchases[0].driving_meters / METERS_PER_MILE),
             round(plan.final_leg_meters / METERS_PER_MILE)],
            [490, 80],
        )

    def test_segment_measures_prefer_provider_step_distances(self):
        route = extract_driving_route({
            "features": [{
                "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 0], [2, 0]]},
                "properties": {
                    "distance": 1200,
                    "legs": [{"steps": [
                        {"distance": 100, "from_index": 0, "to_index": 1},
                        {"distance": 1100, "from_index": 1, "to_index": 2},
                    ]}],
                },
            }],
        })
        self.assertEqual(route.segment_meters, (100, 1100))
        self.assertEqual(RouteIndex(route.points, route.segment_meters).project(Coordinates(0, 1), 10), (0, 100))

    def test_antimeridian_projection(self):
        index = RouteIndex((Coordinates(51, 179.9), Coordinates(51, -179.9)), (14_000,))
        lateral, progress = index.project(Coordinates(51, -180), 1609)
        self.assertAlmostEqual(lateral, 0)
        self.assertEqual(progress, 7_000)
        self.assertIsNone(index.project(Coordinates(51.5, -180), 1609))
