from decimal import Decimal

from fuel_planner.fuel.ledger import distance_in_miles, gallons, money, purchase_cost
from fuel_planner.routing.types import Coordinates

from .result import TripPlan


def map_point(coordinates: Coordinates, role: str, name: str, **properties) -> dict:
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": coordinates.geojson()},
        "properties": {"role": role, "name": name, **properties},
    }


def plan_response(result: TripPlan, provider_calls: int) -> dict:
    vehicle = result.vehicle
    tank_gallons = vehicle.tank_gallons
    stops = []
    map_features = [
        {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [point.geojson() for point in result.route.points]},
            "properties": {"role": "route"},
        },
        map_point(result.start.coordinates, "start", result.start.name),
        map_point(result.finish.coordinates, "finish", result.finish.name),
    ]
    total = Decimal(0)
    for number, purchase in enumerate(result.fuel.purchases, 1):
        location = purchase.location
        station = location.station
        cost = purchase_cost(purchase, vehicle)
        total += cost
        stops.append({
            "station_id": station.id,
            "name": station.name,
            "route_mile": distance_in_miles(location.route_meter),
            "estimated_one_way_access_miles": distance_in_miles(location.access_meters),
            "leg_miles": distance_in_miles(purchase.driving_meters),
            "arrival_gallons": gallons(purchase.arrival_fuel_meters, vehicle),
            "gallons_purchased": gallons(purchase.fuel_bought_meters, vehicle),
            "price_per_gallon_usd": format(station.price.normalize(), "f"),
            "cost_usd": str(cost),
            "departure_range_miles": distance_in_miles(purchase.arrival_fuel_meters + purchase.fuel_bought_meters),
        })
        map_features.append(map_point(station.coordinates, "stop", station.name, order=number, station_id=station.id))

    return {
        "map": {"type": "FeatureCollection", "features": map_features},
        "stops": stops,
        "route_miles": distance_in_miles(result.route.distance_meters),
        "estimated_access_miles": distance_in_miles(result.fuel.access_meters),
        "final_leg_miles": distance_in_miles(result.fuel.final_leg_meters),
        "gallons_consumed": gallons(result.route.distance_meters + result.fuel.access_meters, vehicle),
        "gallons_purchased": gallons(result.fuel.fuel_bought_meters, vehicle),
        "arrival_gallons": gallons(result.fuel.remaining_fuel_meters, vehicle),
        "total_spend_usd": str(money(total)),
        "assumptions": {
            "maximum_range_miles": vehicle.maximum_range_miles,
            "miles_per_gallon": vehicle.miles_per_gallon,
            "starting_gallons": int(tank_gallons) if tank_gallons == int(tank_gallons) else float(tank_gallons),
            "starting_fuel_prepaid": True,
            "access": "Off-route access estimates add a quarter mile to twice the lateral distance, per direction.",
            "pricing": "Upper median of distinct observed prices. Charges are rounded per stop.",
        },
        "diagnostics": {
            "source": result.route.source,
            "provider_calls": provider_calls,
            "local_planning_ms": round(result.local_planning_ms, 3),
            "candidate_count": result.candidate_count,
            "snapshot_id": result.catalog.snapshot_id,
            "matched_domestic_stations": result.catalog.confirmed_station_count,
            "source_domestic_stations": result.catalog.domestic_station_count,
        },
    }
