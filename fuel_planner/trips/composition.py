from django.conf import settings

from fuel_planner.integrations.geoapify.provider import Geoapify
from fuel_planner.integrations.geoapify.transport import GeoapifyTransport
from fuel_planner.routing.cache import CachedGeocoder
from fuel_planner.routing.recorded import RecordedCorridor
from fuel_planner.stations.catalog import DatabaseStationCatalog

from .fixture_provider import FixtureProvider
from .planner import TripPlanner


def build_recorded_planner() -> tuple[TripPlanner, RecordedCorridor]:
    recorded = RecordedCorridor(settings.PUBLIC_ROUTE_FIXTURE)
    return TripPlanner(recorded, recorded, DatabaseStationCatalog()), recorded


def build_fixture_planner() -> tuple[TripPlanner, FixtureProvider]:
    fixture = FixtureProvider()
    return TripPlanner(fixture, fixture, fixture), fixture


def build_geoapify_planner() -> tuple[TripPlanner, GeoapifyTransport]:
    transport = GeoapifyTransport(settings.GEOAPIFY_API_KEY)
    provider = Geoapify(transport)
    return TripPlanner(CachedGeocoder(provider), provider, DatabaseStationCatalog()), transport


PLANNER_FACTORIES = {
    "recorded": build_recorded_planner,
    "fixture": build_fixture_planner,
    "geoapify": build_geoapify_planner,
}


def build_planner() -> tuple[TripPlanner, RecordedCorridor | FixtureProvider | GeoapifyTransport]:
    return PLANNER_FACTORIES[settings.ROUTING_MODE]()
