import gzip
import json
from functools import lru_cache
from pathlib import Path

from .coordinates import coordinate_from_geometry
from .types import DrivingRoute


@lru_cache(maxsize=2)
def load_recorded_route(path: Path) -> DrivingRoute:
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        payload = json.load(stream)
    points = tuple(coordinate_from_geometry(longitude, latitude) for longitude, latitude in payload["coordinates"])
    return DrivingRoute(points, tuple(payload["segment_meters"]), "OSRM (recorded)")
