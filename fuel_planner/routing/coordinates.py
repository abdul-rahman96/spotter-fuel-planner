from .types import Coordinates


def coordinate_from_geometry(longitude: float, latitude: float) -> Coordinates:
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Coordinates are outside the supported range.")
    return Coordinates(latitude, longitude)
