from dataclasses import dataclass
from decimal import Decimal

from .constants import METERS_PER_MILE


@dataclass(frozen=True)
class VehicleSpecification:
    maximum_range_miles: int
    miles_per_gallon: int

    @property
    def tank_gallons(self) -> Decimal:
        return Decimal(self.maximum_range_miles) / self.miles_per_gallon

    @property
    def meters_per_gallon(self) -> Decimal:
        return self.miles_per_gallon * METERS_PER_MILE

    @property
    def tank_range_meters(self) -> int:
        return int(self.maximum_range_miles * METERS_PER_MILE)


DEFAULT_VEHICLE = VehicleSpecification(maximum_range_miles=500, miles_per_gallon=10)
