from dataclasses import dataclass
from decimal import Decimal

from fuel_planner.routing.types import Coordinates


@dataclass(frozen=True)
class PriceProfile:
    name: str
    names: tuple[str, ...]
    address: str
    city: str
    state: str
    price: Decimal


@dataclass(frozen=True)
class StationMatch:
    coordinates: Coordinates
    source: str
