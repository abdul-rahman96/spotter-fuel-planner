from decimal import Decimal

from fuel_planner.fuel.types import Station
from fuel_planner.routing.locations import normalize_location
from fuel_planner.routing.types import Coordinates, Place


def demo_coordinates(mile: int) -> Coordinates:
    return Coordinates(35, -118 + 21 * mile / 1150)


DEMO_ORIGIN = Place("Demo Origin", demo_coordinates(0))
DEMO_FINISH = Place("Demo Finish", demo_coordinates(1150))
DEMO_SHORT = Place("Demo Short Trip", demo_coordinates(130))
DEMO_GAP = Place("Demo Gap", demo_coordinates(1300))
DEMO_LOCATIONS = {normalize_location(place.name): place for place in (DEMO_ORIGIN, DEMO_FINISH, DEMO_SHORT, DEMO_GAP)}
DEMO_STATIONS = (
    Station("demo-300", "West Fuel", demo_coordinates(300), Decimal("3.00")),
    Station("demo-480", "Highway Travel Center", demo_coordinates(480), Decimal("4.20")),
    Station("demo-760", "East Fuel", demo_coordinates(760), Decimal("3.80")),
)
