from dataclasses import dataclass
from decimal import Decimal

from fuel_planner.routing.types import Coordinates

from .constants import METERS_PER_MILE
from .vehicle import DEFAULT_VEHICLE

# Compatibility for callers that used the original constants.
MILES_PER_GALLON = DEFAULT_VEHICLE.miles_per_gallon
MAXIMUM_RANGE_MILES = DEFAULT_VEHICLE.maximum_range_miles
METERS_PER_GALLON = DEFAULT_VEHICLE.meters_per_gallon
TANK_RANGE_METERS = DEFAULT_VEHICLE.tank_range_meters


@dataclass(frozen=True)
class Station:
    id: str
    name: str
    coordinates: Coordinates
    price: Decimal


@dataclass(frozen=True)
class RouteStation:
    station: Station
    route_meter: int
    access_meters: int


@dataclass(frozen=True)
class Purchase:
    location: RouteStation
    arrival_fuel_meters: int
    fuel_bought_meters: int
    driving_meters: int


@dataclass(frozen=True)
class FuelPlan:
    purchases: tuple[Purchase, ...]
    final_leg_meters: int
    remaining_fuel_meters: int

    @property
    def access_meters(self) -> int:
        return 2 * sum(purchase.location.access_meters for purchase in self.purchases)

    @property
    def fuel_bought_meters(self) -> int:
        return sum(purchase.fuel_bought_meters for purchase in self.purchases)
