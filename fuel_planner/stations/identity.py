import re
from collections import defaultdict
from collections.abc import Mapping

from fuel_planner.routing.addresses import normalize_street
from fuel_planner.routing.locations import normalize_location

from .profiles import PriceProfile

BRANCH = re.compile(r"(?:#\s*|\b(?:branch|store)\s+)(\d+)\b", re.IGNORECASE)
EXIT_ADDRESS = re.compile(r"\s*(.+?)[, ]+exit\s+([0-9]+[a-z]?)\s*", re.IGNORECASE)
STREET_ADDRESS = re.compile(r"\s*(\d+[a-z]?(?:-\d+[a-z]?)?)\s+(.+?)\s*", re.IGNORECASE)
COMMON_NAME_WORDS = frozenset({"center", "centers", "plaza", "stop", "stops", "travel", "truck", "truckstop", "the", "of"})

Alias = tuple[tuple[str, ...], str, str]
AmbiguousAliases = Mapping[Alias, Mapping[str, PriceProfile]]


def identity_words(name: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", name.casefold())) - COMMON_NAME_WORDS


def station_name_matches(source: str, observed: str) -> bool:
    source_branch = BRANCH.search(source)
    if source_branch is not None and source_branch[1] not in identity_words(observed):
        return False
    expected = identity_words(BRANCH.sub("", source))
    return bool(expected) and expected <= identity_words(observed)


def station_alias(name: str, profile: PriceProfile) -> Alias:
    return tuple(sorted(identity_words(BRANCH.sub("", name)))), normalize_location(profile.city), profile.state


def build_ambiguous_aliases(profiles: Mapping[str, PriceProfile]) -> AmbiguousAliases:
    aliases = defaultdict(dict)
    for station_id, profile in profiles.items():
        for name in profile.names:
            key = station_alias(name, profile)
            if key[0]:
                aliases[key][station_id] = profile
    return {
        alias: stations for alias, stations in aliases.items()
        if len({normalize_street(profile.address) for profile in stations.values()}) > 1
    }


def address_evidence(profile: PriceProfile, result: dict) -> bool:
    street = result.get("street")
    number = result.get("housenumber")
    source_street = STREET_ADDRESS.fullmatch(profile.address)
    if source_street and isinstance(street, str) and isinstance(number, (int, str)):
        return (
            source_street[1].casefold() == str(number).strip().casefold()
            and normalize_street(source_street[2]) == normalize_street(street)
        )
    source_exit = EXIT_ADDRESS.fullmatch(profile.address)
    if not source_exit:
        return False
    for field in ("street", "address_line1"):
        value = result.get(field)
        observed_exit = EXIT_ADDRESS.fullmatch(value) if isinstance(value, str) else None
        if observed_exit and (
            source_exit[2].casefold() == observed_exit[2].casefold()
            and normalize_street(source_exit[1]) == normalize_street(observed_exit[1])
        ):
            return True
    return False


def branch_evidence(profile: PriceProfile, observed_branch: str) -> bool:
    return any((branch := BRANCH.search(name)) and branch[1] == observed_branch for name in profile.names)


def identifies_station(
    station_id: str, profile: PriceProfile, result: dict, aliases: AmbiguousAliases,
) -> bool:
    observed_name = result["name"]
    competitors = {}
    for name in profile.names:
        if station_name_matches(name, observed_name):
            competitors.update(aliases.get(station_alias(name, profile), {}))
    if not competitors:
        return True
    address_matches = {key for key, candidate in competitors.items() if address_evidence(candidate, result)}
    branch = BRANCH.search(observed_name)
    branch_matches = (
        {key for key, candidate in competitors.items() if branch_evidence(candidate, branch[1])}
        if branch else set()
    )
    return (address_matches | branch_matches) == {station_id}
