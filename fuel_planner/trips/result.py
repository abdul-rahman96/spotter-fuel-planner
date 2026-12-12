from dataclasses import dataclass

from fuel_planner.fuel.types import FuelPlan
from fuel_planner.fuel.vehicle import DEFAULT_VEHICLE, VehicleSpecification
from fuel_planner.routing.types import DrivingRoute, Place
from fuel_planner.stations.contracts import CatalogSelection


@dataclass(frozen=True)
class TripPlan:
    start: Place
    finish: Place
    route: DrivingRoute
    fuel: FuelPlan
    catalog: CatalogSelection
    candidate_count: int
    local_planning_ms: float
    vehicle: VehicleSpecification = DEFAULT_VEHICLE
