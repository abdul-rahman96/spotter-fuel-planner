from collections.abc import Iterator
from decimal import Decimal
from heapq import heapify, heappop, heappush
from itertools import count, groupby

from .arrival import Arrival
from .exceptions import NoFeasibleFuelPlan
from .types import TANK_RANGE_METERS, FuelPlan, Purchase, RouteStation


def collect_purchases(final: Arrival) -> tuple[Purchase, ...]:
    purchases = []
    step = final
    while step.previous is not None:
        if step.purchase is not None:
            purchases.append(step.purchase)
        step = step.previous
    return tuple(reversed(purchases))


def next_arrivals(
    arrival: Arrival, stop: RouteStation | None, leg_meters: int, capacity: int,
) -> Iterator[Arrival]:
    if stop is None:
        yield Arrival(capacity - leg_meters, arrival.weighted_cost, (), previous=arrival, leg_meters=leg_meters)
        return

    # Shifting fuel between consecutive purchase stops favors arriving empty or leaving full.
    for departure_fuel in {leg_meters, capacity}:
        bought_meters = departure_fuel - arrival.fuel_meters
        if bought_meters <= 0:
            continue
        yield Arrival(
            departure_fuel - leg_meters,
            arrival.weighted_cost + bought_meters * stop.station.price,
            (*arrival.station_ids, stop.station.id),
            Purchase(stop, arrival.fuel_meters, bought_meters, arrival.leg_meters),
            arrival,
            leg_meters,
        )


def keep_better_arrival(labels: dict[int, Arrival], candidate: Arrival) -> bool:
    previous_best = labels.get(candidate.fuel_meters)
    if previous_best is not None and previous_best.order <= candidate.order:
        return False
    labels[candidate.fuel_meters] = candidate
    return True


def link_stations_at_same_position(
    indices: tuple[int, ...],
    stations: list[RouteStation | None],
    accesses: list[int],
    arrivals: list[dict[int, Arrival]],
    capacity: int,
) -> None:
    # Stations sharing an exit can be visited in either order. Settle this group
    # before sending its best arrival states to the later, forward-only groups.
    sequence = count()
    pending = [
        (arrival.order, next(sequence), index, arrival)
        for index in indices for arrival in arrivals[index].values()
    ]
    heapify(pending)
    while pending:
        _, _, origin, arrival = heappop(pending)
        if arrivals[origin][arrival.fuel_meters] is not arrival:
            continue
        for target in indices:
            leg_meters = accesses[origin] + accesses[target]
            if target == origin or leg_meters > capacity:
                continue
            for candidate in next_arrivals(arrival, stations[origin], leg_meters, capacity):
                if keep_better_arrival(arrivals[target], candidate):
                    heappush(pending, (candidate.order, next(sequence), target, candidate))


def plan_fuel(
    route_meters: int,
    stations: tuple[RouteStation, ...],
    capacity: int = TANK_RANGE_METERS,
) -> FuelPlan:
    if route_meters <= capacity:
        return FuelPlan((), route_meters, capacity - route_meters)

    ordered = sorted(stations, key=lambda item: (item.route_meter, item.station.id))
    route_positions = [0, *(item.route_meter for item in ordered), route_meters]
    access_meters = [0, *(item.access_meters for item in ordered), 0]
    stops = [None, *ordered, None]
    arrivals: list[dict[int, Arrival]] = [{} for _ in route_positions]
    arrivals[0][capacity] = Arrival(capacity, Decimal(0), ())
    farthest_stop = 0

    station_groups = groupby(range(1, len(stops) - 1), key=route_positions.__getitem__)
    groups = [(0,), *(tuple(indices) for _, indices in station_groups)]
    for group in groups:
        if len(group) > 1:
            link_stations_at_same_position(group, stops, access_meters, arrivals, capacity)
        for origin in group:
            labels = arrivals[origin]
            if not labels:
                continue
            farthest_stop = route_positions[origin]
            for target in range(group[-1] + 1, len(stops)):
                departure_meters = route_positions[target] - route_positions[origin] + access_meters[origin]
                if departure_meters > capacity:
                    break
                leg_meters = departure_meters + access_meters[target]
                if leg_meters > capacity:
                    continue
                for arrival in labels.values():
                    for candidate in next_arrivals(arrival, stops[origin], leg_meters, capacity):
                        keep_better_arrival(arrivals[target], candidate)

    if not arrivals[-1]:
        raise NoFeasibleFuelPlan(farthest_stop)

    best = min(arrivals[-1].values(), key=lambda arrival: arrival.order)
    plan = FuelPlan(collect_purchases(best), best.leg_meters, best.fuel_meters)
    verify_fuel_plan(plan, route_meters, capacity)
    return plan


def verify_fuel_plan(plan: FuelPlan, route_meters: int, capacity: int) -> None:
    fuel = capacity
    driven = plan.final_leg_meters
    for purchase in plan.purchases:
        driven += purchase.driving_meters
        fuel -= purchase.driving_meters
        if fuel < 0 or fuel != purchase.arrival_fuel_meters:
            raise RuntimeError("The fuel plan contains an invalid arrival.")
        fuel += purchase.fuel_bought_meters
        if fuel > capacity or purchase.fuel_bought_meters <= 0:
            raise RuntimeError("The fuel plan contains an invalid purchase.")
    fuel -= plan.final_leg_meters
    if fuel < 0 or fuel != plan.remaining_fuel_meters or driven != route_meters + plan.access_meters:
        raise RuntimeError("The fuel plan does not reconcile.")
