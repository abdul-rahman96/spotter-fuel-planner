from fuel_planner.routing.addresses import normalize_street
from fuel_planner.routing.coordinates import coordinate_from_geometry
from fuel_planner.routing.measurements import meters_between
from fuel_planner.routing.types import AmbiguousLocation, LocationNotFound, Place, ProviderUnavailable


def matches_address_level(parsed: dict, candidate: dict) -> bool:
    number = parsed.get("housenumber")
    street = parsed.get("street")
    if parsed.get("expected_type") != "building" and not (number and street):
        return True
    if candidate.get("result_type") not in {"building", "amenity"}:
        return False
    match_type = candidate["rank"].get("match_type")
    if match_type and match_type not in {"full_match", "inner_part", "match_by_building"}:
        return False
    candidate_street = candidate.get("street")
    candidate_number = candidate.get("housenumber")
    return bool(
        number and street and candidate_number and candidate_street
        and str(number).strip().casefold() == str(candidate_number).strip().casefold()
        and normalize_street(street) == normalize_street(candidate_street)
    )


def extract_place(result: dict) -> tuple[float, Place]:
    return (
        float(result["rank"]["confidence"]),
        Place(result["formatted"], coordinate_from_geometry(result["lon"], result["lat"])),
    )


def select_place(result: dict) -> Place:
    try:
        parsed = result.get("query", {}).get("parsed", {})
        country = (parsed.get("country") or "").casefold()
        if country and country not in {"us", "usa", "united states", "united states of america", "u.s.", "u.s.a."}:
            raise LocationNotFound("A U.S. location could not be matched.")
        matches = sorted(
            (
                extract_place(candidate)
                for candidate in result["results"]
                if candidate.get("country_code") == "us" and matches_address_level(parsed, candidate)
            ),
            key=lambda candidate: candidate[0],
            reverse=True,
        )
    except (AttributeError, KeyError, ValueError, TypeError):
        raise ProviderUnavailable("The geocoder returned invalid data.") from None
    if not matches or matches[0][0] < 0.72:
        raise LocationNotFound("A U.S. location could not be matched.")
    confidence, best = matches[0]
    if any(
        confidence - other_confidence < 0.06 and meters_between(best.coordinates, other.coordinates) > 2000
        for other_confidence, other in matches[1:]
    ):
        raise AmbiguousLocation("Multiple U.S. locations match the input.")
    return best
