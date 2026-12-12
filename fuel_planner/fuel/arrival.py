from dataclasses import dataclass
from decimal import Decimal

from .types import Purchase


@dataclass(frozen=True)
class Arrival:
    fuel_meters: int
    weighted_cost: Decimal
    station_ids: tuple[str, ...]
    purchase: Purchase | None = None
    previous: "Arrival | None" = None
    leg_meters: int = 0

    @property
    def order(self) -> tuple[Decimal, int, tuple[str, ...]]:
        return (self.weighted_cost, len(self.station_ids), self.station_ids)
