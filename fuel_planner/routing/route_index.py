import math

from .measurements import longitude_delta, meters_between, tiles_between
from .segment import Segment
from .types import Coordinates


class RouteIndex:
    def __init__(self, points: tuple[Coordinates, ...], segment_meters: tuple[int, ...]):
        self.tiles: dict[tuple[int, int], list[Segment]] = {}
        route_meter = 0
        for segment_number, (start, finish) in enumerate(zip(points, points[1:])):
            meters = segment_meters[segment_number]
            segment = Segment(segment_number, start, finish, route_meter, meters)
            route_meter += meters
            end_longitude = start.longitude + longitude_delta(finish.longitude, start.longitude)
            for tile in tiles_between(
                min(start.latitude, finish.latitude),
                min(start.longitude, end_longitude),
                max(start.latitude, finish.latitude),
                max(start.longitude, end_longitude),
            ):
                self.tiles.setdefault(tile, []).append(segment)

    def project(self, point: Coordinates, corridor_meters: float) -> tuple[float, int] | None:
        return min(self.project_visits(point, corridor_meters), default=None)

    def project_visits(self, point: Coordinates, corridor_meters: float) -> tuple[tuple[float, int], ...]:
        latitude_margin = corridor_meters / 110_000
        longitude_margin = latitude_margin / max(0.01, math.cos(math.radians(point.latitude)))
        possible = set()
        for center in (point.longitude - 360, point.longitude, point.longitude + 360):
            for tile in tiles_between(
                point.latitude - latitude_margin, center - longitude_margin,
                point.latitude + latitude_margin, center + longitude_margin,
            ):
                possible.update(self.tiles.get(tile, ()))
        visits = []
        previous_number = None
        for segment in sorted(possible, key=lambda candidate: candidate.number):
            projection = segment.project(point)
            if projection[0] > corridor_meters:
                continue
            continues_visit = (
                previous_number == segment.number - 1
                and meters_between(point, segment.start) <= corridor_meters
            )
            if continues_visit:
                visits[-1] = min(visits[-1], projection)
            else:
                visits.append(projection)
            previous_number = segment.number
        return tuple(visits)
