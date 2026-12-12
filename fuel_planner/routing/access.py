from fuel_planner.fuel.constants import METERS_PER_MILE

from .measurements import meters_between
from .route_index import RouteIndex
from .types import Coordinates, DrivingRoute, NoDrivingRoute

STATION_CORRIDOR_METERS = float(METERS_PER_MILE)
STATION_ACCESS_ALLOWANCE_METERS = round(METERS_PER_MILE / 4)
MAXIMUM_ENDPOINT_OFFSET_METERS = 1000


def validate_route_endpoints(route: DrivingRoute, origin: Coordinates, destination: Coordinates) -> None:
    endpoint_offsets = (
        meters_between(origin, route.points[0]),
        meters_between(destination, route.points[-1]),
    )
    if max(endpoint_offsets) > MAXIMUM_ENDPOINT_OFFSET_METERS:
        raise NoDrivingRoute("The routed endpoints are too far from the requested locations.")


def estimate_one_way_access(lateral_meters: float) -> int:
    # The corridor allowance models local access. Arbitrary roads need separate verification.
    access = round(2 * lateral_meters)
    return access + STATION_ACCESS_ALLOWANCE_METERS if access > 0 else 0


def station_visits(index: RouteIndex, coordinates: Coordinates) -> tuple[tuple[int, int], ...]:
    return tuple(
        (route_meter, estimate_one_way_access(lateral_meters))
        for lateral_meters, route_meter in index.project_visits(coordinates, STATION_CORRIDOR_METERS)
    )
