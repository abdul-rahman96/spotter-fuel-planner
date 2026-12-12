import math

from .types import Coordinates

EARTH_RADIUS_METERS = 6_371_008.8
TILE_DEGREES = 0.25


def longitude_delta(longitude: float, reference: float) -> float:
    return (longitude - reference + 180) % 360 - 180


def meters_between(first: Coordinates, second: Coordinates) -> float:
    first_latitude = math.radians(first.latitude)
    second_latitude = math.radians(second.latitude)
    longitude = math.radians(longitude_delta(second.longitude, first.longitude))
    term = (
        math.sin((second_latitude - first_latitude) / 2) ** 2
        + math.cos(first_latitude) * math.cos(second_latitude) * math.sin(longitude / 2) ** 2
    )
    return 2 * EARTH_RADIUS_METERS * math.asin(math.sqrt(min(1, term)))


def distribute_distance(points: tuple[Coordinates, ...], road_meters: int) -> tuple[int, ...]:
    lengths = [meters_between(first, second) for first, second in zip(points, points[1:])]
    total = sum(lengths)
    if total == 0:
        if road_meters:
            raise ValueError("Positive route distance requires route geometry.")
        return (0,) * len(lengths)
    previous = 0
    cumulative = 0.0
    apportioned = []
    for length in lengths:
        cumulative += length
        position = round(road_meters * cumulative / total)
        apportioned.append(position - previous)
        previous = position
    return tuple(apportioned)


def tiles_between(south: float, west: float, north: float, east: float):
    for latitude in range(math.floor(south / TILE_DEGREES), math.floor(north / TILE_DEGREES) + 1):
        for longitude in range(math.floor(west / TILE_DEGREES), math.floor(east / TILE_DEGREES) + 1):
            yield latitude, longitude
