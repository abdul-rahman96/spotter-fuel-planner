from fuel_planner.fuel.types import RouteStation
from fuel_planner.routing.access import station_visits
from fuel_planner.routing.route_index import RouteIndex
from fuel_planner.routing.types import DrivingRoute
from fuel_planner.stations.contracts import CatalogSelection


def find_route_stations(route: DrivingRoute, catalog: CatalogSelection) -> tuple[RouteStation, ...]:
    index = RouteIndex(route.points, route.segment_meters)
    return tuple(
        RouteStation(station, route_meter, access_meters)
        for station in catalog.stations
        for route_meter, access_meters in station_visits(index, station.coordinates)
    )
