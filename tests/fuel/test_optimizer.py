from decimal import Decimal
from heapq import heappop, heappush
from random import Random
from unittest import TestCase

from fuel_planner.fuel.optimizer import NoFeasibleFuelPlan, plan_fuel
from fuel_planner.fuel.types import TANK_RANGE_METERS, RouteStation, Station
from fuel_planner.routing.types import Coordinates


def station(position: int, price: int | str, access: int = 0, identifier: str | None = None) -> RouteStation:
    return RouteStation(
        Station(identifier or str(position), str(position), Coordinates(0, 0), Decimal(price)),
        position, access,
    )


def exhaustively_price(route_length: int, stations: tuple[RouteStation, ...], capacity: int) -> Decimal:
    positions = (0, *(item.route_meter for item in stations), route_length)
    access = (0, *(item.access_meters for item in stations), 0)
    prices = (0, *(item.station.price for item in stations), 0)

    infinity = Decimal("Infinity")
    best = {(0, capacity): Decimal(0)}
    pending = [(Decimal(0), 0, capacity)]
    while pending:
        price, origin, fuel = heappop(pending)
        if origin == len(positions) - 1:
            return price
        if price != best.get((origin, fuel)):
            continue
        # This reference buys one unit at a time, so it explores every possible
        # purchase quantity without the production solver's departure rule.
        moves = []
        if origin and fuel < capacity:
            moves.append((price + prices[origin], origin, fuel + 1))
        for target, position in enumerate(positions[1:], 1):
            if target == origin or position < positions[origin]:
                continue
            distance = position - positions[origin] + access[origin] + access[target]
            if distance <= fuel:
                moves.append((price, target, fuel - distance))
        for cost, target, remaining in moves:
            if cost < best.get((target, remaining), infinity):
                best[target, remaining] = cost
                heappush(pending, (cost, target, remaining))
    return infinity


class OptimizerTests(TestCase):
    def test_capacity_boundary(self):
        for trip in (0, TANK_RANGE_METERS - 1, TANK_RANGE_METERS):
            with self.subTest(trip=trip):
                self.assertEqual(plan_fuel(trip, ()).purchases, ())
        with self.assertRaises(NoFeasibleFuelPlan):
            plan_fuel(TANK_RANGE_METERS + 1, ())

    def test_hand_checked_partial_purchase(self):
        result = plan_fuel(115, (station(30, 3), station(48, "4.2"), station(76, "3.8")), 50)
        self.assertEqual([purchase.driving_meters for purchase in result.purchases], [30, 46])
        self.assertEqual([purchase.fuel_bought_meters for purchase in result.purchases], [30, 35])
        self.assertEqual(result.final_leg_meters, 39)
        self.assertEqual(result.remaining_fuel_meters, 0)
        self.assertEqual(sum(stop.fuel_bought_meters * stop.location.station.price for stop in result.purchases), 223)

    def test_access_can_make_station_unreachable(self):
        with self.assertRaises(NoFeasibleFuelPlan):
            plan_fuel(93, (station(49, 1, 2),), 50)
        result = plan_fuel(93, (station(49, 1, 1),), 50)
        self.assertEqual(result.access_meters, 2)
        self.assertEqual(result.purchases[0].driving_meters, 50)

    def test_equal_prices_prefer_fewer_purchases(self):
        result = plan_fuel(20, (station(5, 3), station(9, 3), station(10, 3), station(15, 3)), 10)
        self.assertEqual([stop.location.route_meter for stop in result.purchases], [10])

    def test_same_position_price_does_not_depend_on_station_ids(self):
        for cheap_id, expensive_id in (("1", "2"), ("2", "1")):
            with self.subTest(cheap_id=cheap_id):
                plan = plan_fuel(
                    1800, (station(998, 3, 4, cheap_id), station(998, 5, 1, expensive_id)), 1000,
                )
                self.assertEqual([stop.location.station.id for stop in plan.purchases], [expensive_id, cheap_id])
                total = sum(stop.fuel_bought_meters * stop.location.station.price for stop in plan.purchases)
                self.assertEqual(total / 20, Decimal("121.90"))

    def test_solver_agrees_with_independent_oracle(self):
        generator = Random(20261214)
        for _ in range(400):
            route_length = generator.randint(12, 40)
            stations = tuple(
                station(mile, generator.randint(1, 9), generator.randint(0, 2), str(number))
                for number, mile in enumerate(sorted(generator.choices(
                    range(1, route_length), k=generator.randint(2, 7),
                )))
            )
            expected = exhaustively_price(route_length, stations, 10)
            if expected.is_infinite():
                with self.assertRaises(NoFeasibleFuelPlan):
                    plan_fuel(route_length, stations, 10)
            else:
                plan = plan_fuel(route_length, stations, 10)
                self.assertEqual(
                    sum(stop.fuel_bought_meters * stop.location.station.price for stop in plan.purchases),
                    expected,
                )
