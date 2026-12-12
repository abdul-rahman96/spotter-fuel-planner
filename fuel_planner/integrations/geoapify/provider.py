from fuel_planner.routing.types import Coordinates, DrivingRoute, Place, ProviderUnavailable

from .directions import extract_driving_route
from .geocoding import select_place
from .transport import GeoapifyTransport


class Geoapify:
    def __init__(self, transport: GeoapifyTransport):
        self.transport = transport

    def resolve(self, text: str) -> Place:
        result = self.transport.request(
            "geocode/search",
            {"text": text, "filter": "countrycode:us", "format": "json", "limit": 5},
        )
        return select_place(result)

    def route(self, start: Coordinates, finish: Coordinates) -> DrivingRoute:
        waypoints = f"{start.latitude},{start.longitude}|{finish.latitude},{finish.longitude}"
        result = self.transport.request(
            "routing",
            {"waypoints": waypoints, "mode": "drive", "format": "geojson", "units": "metric"},
        )
        try:
            return extract_driving_route(result)
        except (AttributeError, IndexError, KeyError, OverflowError, TypeError, ValueError):
            raise ProviderUnavailable("The router returned invalid data.") from None
