from fuel_planner.fuel.constants import METERS_PER_MILE
from fuel_planner.routing.locations import normalize_location
from fuel_planner.routing.types import Coordinates, DrivingRoute, LocationNotFound, Place
from fuel_planner.stations.contracts import CatalogSelection

from .fixture_data import DEMO_LOCATIONS, DEMO_STATIONS


class FixtureProvider:
    call_count = 0

    def resolve(self, text: str) -> Place:
        try:
            return DEMO_LOCATIONS[normalize_location(text)]
        except KeyError:
            raise LocationNotFound("The offline fixture could not match the demo location.") from None

    def route(self, start: Coordinates, finish: Coordinates) -> DrivingRoute:
        stations = [station.coordinates for station in DEMO_STATIONS
                    if min(start.longitude, finish.longitude) < station.coordinates.longitude
                    < max(start.longitude, finish.longitude)]
        if start.longitude > finish.longitude:
            stations.reverse()
        points = (start, *stations, finish)
        positions = [round(1150 * abs(point.longitude - start.longitude) / 21 * float(METERS_PER_MILE))
                     for point in points]
        distances = tuple(second - first for first, second in zip(positions, positions[1:]))
        return DrivingRoute(points, distances, "Synthetic fixture")

    def select(self, route: DrivingRoute) -> CatalogSelection:
        return CatalogSelection("synthetic", len(DEMO_STATIONS), len(DEMO_STATIONS), DEMO_STATIONS)
