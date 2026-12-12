from dataclasses import dataclass
from typing import Protocol

from fuel_planner.fuel.types import Station
from fuel_planner.routing.types import DrivingRoute


@dataclass(frozen=True)
class CatalogSelection:
    snapshot_id: str | None
    confirmed_station_count: int
    domestic_station_count: int
    stations: tuple[Station, ...]


class StationCatalog(Protocol):
    def select(self, route: DrivingRoute) -> CatalogSelection: ...


class NoStationCatalog(Exception):
    pass
