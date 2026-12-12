from pathlib import Path

from .locations import normalize_location
from .recorded_route import load_recorded_route
from .types import Coordinates, DrivingRoute, LocationNotFound, NoDrivingRoute, Place

LOS_ANGELES = Place("Los Angeles, CA", Coordinates(34.0522, -118.2437))
DALLAS = Place("Dallas, TX", Coordinates(32.7767, -96.7970))


class RecordedCorridor:
    call_count = 0

    def __init__(self, path: Path):
        self.path = path

    def resolve(self, text: str) -> Place:
        for place in (LOS_ANGELES, DALLAS):
            if normalize_location(text) == normalize_location(place.name):
                return place
        raise LocationNotFound("The recorded corridor accepts Los Angeles, CA and Dallas, TX.")

    def route(self, start: Coordinates, finish: Coordinates) -> DrivingRoute:
        if (start, finish) != (LOS_ANGELES.coordinates, DALLAS.coordinates):
            raise NoDrivingRoute("The recorded corridor runs from Los Angeles to Dallas.")
        return load_recorded_route(self.path)
