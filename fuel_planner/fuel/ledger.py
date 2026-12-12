from decimal import ROUND_HALF_UP, Decimal

from .constants import METERS_PER_MILE
from .types import Purchase
from .vehicle import VehicleSpecification


def distance_in_miles(meters: int) -> float:
    return round(float(meters / METERS_PER_MILE), 3)


def gallons(meters: int, vehicle: VehicleSpecification) -> str:
    return str((meters / vehicle.meters_per_gallon).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP))


def money(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def purchase_cost(purchase: Purchase, vehicle: VehicleSpecification) -> Decimal:
    return money(purchase.location.station.price * purchase.fuel_bought_meters / vehicle.meters_per_gallon)
