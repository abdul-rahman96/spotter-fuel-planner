import math

from fuel_planner.routing.coordinates import coordinate_from_geometry
from fuel_planner.routing.measurements import distribute_distance
from fuel_planner.routing.types import Coordinates, DrivingRoute, NoDrivingRoute


def extract_driving_route(payload: dict) -> DrivingRoute:
    features = payload["features"]
    if not features:
        raise NoDrivingRoute("No driving route was found.")
    feature = features[0]
    geometry = feature["geometry"]
    properties = feature["properties"]
    lines = [geometry["coordinates"]] if geometry["type"] == "LineString" else geometry["coordinates"]
    if geometry["type"] not in ("LineString", "MultiLineString") or properties.get("ferry"):
        raise NoDrivingRoute("No continuous driving route was found.")
    route_points: list[Coordinates] = []
    for line in lines:
        part = [coordinate_from_geometry(longitude, latitude) for longitude, latitude in line]
        if route_points and (not part or part[0] != route_points[-1]):
            raise NoDrivingRoute("No continuous driving route was found.")
        route_points.extend(part[1:] if route_points else part)
    points = tuple(route_points)
    distance = math.ceil(properties["distance"])
    if len(points) < 2 or not 0 <= distance:
        raise ValueError("The provider route is incomplete.")
    steps = properties.get("legs", [{}])[0].get("steps", []) if len(lines) == 1 else []
    segment_meters = apportion_step_distances(points, steps, distance)
    return DrivingRoute(points, segment_meters, "Geoapify")


def apportion_step_distances(points: tuple[Coordinates, ...], steps: list[dict], distance: int) -> tuple[int, ...]:
    if not steps:
        return distribute_distance(points, distance)
    segment_meters = []
    previous_index = 0
    previous_meter = 0
    stated_distance = sum(step["distance"] for step in steps)
    if not stated_distance:
        return distribute_distance(points, distance)
    completed = 0
    for step in steps:
        start, finish = step["from_index"], step["to_index"]
        if start != previous_index or finish < start or finish >= len(points):
            return distribute_distance(points, distance)
        completed += step["distance"]
        end_meter = round(completed * distance / stated_distance)
        if start == finish and end_meter != previous_meter:
            return distribute_distance(points, distance)
        segment_meters.extend(distribute_distance(points[start:finish + 1], end_meter - previous_meter))
        previous_index, previous_meter = finish, end_meter
    if previous_index != len(points) - 1:
        return distribute_distance(points, distance)
    return tuple(segment_meters)
