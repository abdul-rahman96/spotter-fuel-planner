from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Coordinates:
    latitude: float
    longitude: float

    def geojson(self) -> list[float]:
        return [self.longitude, self.latitude]


@dataclass(frozen=True)
class Place:
    name: str
    coordinates: Coordinates


@dataclass(frozen=True)
class DrivingRoute:
    points: tuple[Coordinates, ...]
    segment_meters: tuple[int, ...]
    source: str

    @property
    def distance_meters(self) -> int:
        return sum(self.segment_meters)


class Geocoder(Protocol):
    def resolve(self, text: str) -> Place: ...


class Router(Protocol):
    def route(self, start: Coordinates, finish: Coordinates) -> DrivingRoute: ...


class LocationNotFound(Exception):
    pass


class AmbiguousLocation(Exception):
    pass


class NoDrivingRoute(Exception):
    pass


class ProviderUnavailable(Exception):
    pass
