from .fuel.ledger import distance_in_miles, gallons as vehicle_gallons, money
from .fuel.vehicle import DEFAULT_VEHICLE
from .trips.presentation import map_point, plan_response

__all__ = ["distance_in_miles", "gallons", "map_point", "money", "plan_response"]


def gallons(meters: int) -> str:
    return vehicle_gallons(meters, DEFAULT_VEHICLE)
