import math
from dataclasses import dataclass

from .measurements import EARTH_RADIUS_METERS, longitude_delta
from .types import Coordinates


@dataclass(frozen=True)
class Segment:
    number: int
    start: Coordinates
    finish: Coordinates
    start_meter: int
    meters: int

    def project(self, point: Coordinates) -> tuple[float, int]:
        scale = math.pi * EARTH_RADIUS_METERS / 180
        longitude_scale = scale * math.cos(math.radians(point.latitude))
        east = longitude_delta(self.finish.longitude, self.start.longitude) * longitude_scale
        north = (self.finish.latitude - self.start.latitude) * scale
        point_east = longitude_delta(point.longitude, self.start.longitude) * longitude_scale
        point_north = (point.latitude - self.start.latitude) * scale
        length_squared = east * east + north * north
        fraction = max(0, min(1, (point_east * east + point_north * north) / length_squared)) if length_squared else 0
        lateral = math.hypot(point_east - fraction * east, point_north - fraction * north)
        return lateral, self.start_meter + round(fraction * self.meters)
