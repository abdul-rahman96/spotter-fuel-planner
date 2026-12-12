from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

from fuel_planner.fuel.optimizer import plan_fuel
from fuel_planner.fuel.vehicle import DEFAULT_VEHICLE, VehicleSpecification
from fuel_planner.routing.access import validate_route_endpoints
from fuel_planner.routing.locations import normalize_location
from fuel_planner.routing.types import DrivingRoute, Geocoder, Place, Router
from fuel_planner.stations.contracts import NoStationCatalog, StationCatalog

from .result import TripPlan
from .station_selection import find_route_stations


class TripPlanner:
    def __init__(
        self, geocoder: Geocoder, router: Router, station_catalog: StationCatalog,
        vehicle: VehicleSpecification = DEFAULT_VEHICLE,
    ):
        self.geocoder = geocoder
        self.router = router
        self.station_catalog = station_catalog
        self.vehicle = vehicle

    def resolve_endpoints(self, start: str, finish: str) -> tuple[Place, Place]:
        if normalize_location(start) == normalize_location(finish):
            place = self.geocoder.resolve(start)
            return place, place
        with ThreadPoolExecutor(max_workers=2) as pool:
            origin = pool.submit(self.geocoder.resolve, start)
            destination = pool.submit(self.geocoder.resolve, finish)
            return origin.result(), destination.result()

    def plan(self, start: str, finish: str) -> TripPlan:
        origin, destination = self.resolve_endpoints(start, finish)
        route = (
            self.router.route(origin.coordinates, destination.coordinates)
            if origin.coordinates != destination.coordinates
            else DrivingRoute((origin.coordinates, destination.coordinates), (0,), "Same location")
        )
        validate_route_endpoints(route, origin.coordinates, destination.coordinates)

        begin = perf_counter()
        catalog = self.station_catalog.select(route)
        route_meters = route.distance_meters
        capacity = self.vehicle.tank_range_meters
        needs_fuel = route_meters > capacity
        if needs_fuel and catalog.snapshot_id is None:
            raise NoStationCatalog("A station catalog is required for trips beyond the starting range.")
        nearby = find_route_stations(route, catalog) if needs_fuel else ()
        fuel = plan_fuel(route_meters, nearby, capacity)
        return TripPlan(
            origin, destination, route, fuel, catalog, len(nearby),
            (perf_counter() - begin) * 1000, self.vehicle,
        )
