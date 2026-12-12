from fuel_planner.fuel.types import Station
from fuel_planner.routing.types import Coordinates, DrivingRoute

from .contracts import CatalogSelection, NoStationCatalog, StationCatalog
from .models import ActiveCatalog, CatalogStation


class DatabaseStationCatalog:
    def select(self, route: DrivingRoute) -> CatalogSelection:
        active = ActiveCatalog.objects.select_related("snapshot").filter(pk=1).first()
        if active is None:
            return CatalogSelection(None, 0, 0, ())
        snapshot = active.snapshot
        latitudes = [point.latitude for point in route.points]
        longitudes = [point.longitude for point in route.points]
        candidates = CatalogStation.objects.filter(
            snapshot=snapshot,
            latitude__range=(min(latitudes) - 0.03, max(latitudes) + 0.03),
        )
        if max(longitudes) - min(longitudes) < 180:
            # A degree of longitude shrinks toward the poles. This is a coarse
            # prefilter for the United States; projection applies the real cutoff.
            candidates = candidates.filter(longitude__range=(min(longitudes) - 0.10, max(longitudes) + 0.10))
        stations = tuple(
            Station(station.station_id, station.name, Coordinates(station.latitude, station.longitude), station.price)
            for station in candidates
        )
        return CatalogSelection(snapshot.pk, snapshot.confirmed_station_count, snapshot.domestic_station_count, stations)
