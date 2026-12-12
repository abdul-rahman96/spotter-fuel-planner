from collections.abc import Iterator

from fuel_planner.integrations.geoapify.batch import submit_station_batch
from fuel_planner.integrations.geoapify.transport import GeoapifyTransport
from fuel_planner.routing.coordinates import coordinate_from_geometry

from .identity import AmbiguousAliases, build_ambiguous_aliases, identifies_station, station_name_matches
from .profiles import PriceProfile, StationMatch

MAXIMUM_BATCH_SIZE = 1000
FUEL_CATEGORY = "service.vehicle.fuel"


def rejection_reason(profile: PriceProfile, result: dict) -> str | None:
    observed = result.get("name")
    category = result.get("category")
    city, state = result.get("city"), result.get("state_code")
    rank = result.get("rank")
    confidence = rank.get("confidence") if isinstance(rank, dict) else None
    if not isinstance(category, str) or not (category == FUEL_CATEGORY or category.startswith(FUEL_CATEGORY + ".")):
        return "non_fuel"
    if (
        result.get("result_type") != "amenity"
        or result.get("country_code") != "us"
        or not isinstance(state, str) or state.upper() != profile.state
        or not isinstance(city, str) or city.casefold() != profile.city.casefold()
        or type(confidence) not in (int, float) or not 0.75 <= confidence <= 1
        or not isinstance(observed, str)
        or not any(station_name_matches(name, observed) for name in profile.names)
    ):
        return "unmatched"
    return None


def verify_station_result(profile: PriceProfile, result: dict) -> tuple[StationMatch | None, str | None]:
    reason = rejection_reason(profile, result)
    if reason:
        return None, reason
    longitude, latitude = result.get("lon"), result.get("lat")
    if type(longitude) not in (int, float) or type(latitude) not in (int, float):
        return None, "invalid_coordinate"
    try:
        coordinates = coordinate_from_geometry(longitude, latitude)
    except ValueError:
        return None, "invalid_coordinate"
    return StationMatch(coordinates, "https://www.geoapify.com/geocoding-api/"), None


def match_station(profile: PriceProfile, result: dict) -> StationMatch | None:
    match, _ = verify_station_result(profile, result)
    return match


def station_outcomes(
    transport: GeoapifyTransport, profiles: dict[str, PriceProfile], wait_seconds: int, aliases: AmbiguousAliases,
) -> Iterator[tuple[str, StationMatch | None, str | None]]:
    requested = list(profiles.items())
    addresses = [f"{profile.name}, {profile.address}, {profile.city}, {profile.state}, USA"
                 for _, profile in requested]
    results = submit_station_batch(transport, addresses, wait_seconds)
    for (station_id, profile), address, result in zip(requested, addresses, results, strict=True):
        query = result.get("query") if isinstance(result, dict) else None
        if not isinstance(query, dict) or query.get("text") != address:
            yield station_id, None, "query_mismatch"
            continue
        match, reason = verify_station_result(profile, result)
        if match is not None and not identifies_station(station_id, profile, result, aliases):
            yield station_id, None, "ambiguous"
            continue
        yield station_id, match, reason


def geocode_stations(transport: GeoapifyTransport, profiles: dict[str, PriceProfile], wait_seconds: int):
    for station_id, match, _ in station_outcomes(transport, profiles, wait_seconds, build_ambiguous_aliases(profiles)):
        yield station_id, match
