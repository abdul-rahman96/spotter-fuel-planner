from time import monotonic, sleep

from fuel_planner.routing.types import ProviderUnavailable

from .transport import GeoapifyTransport


def submit_station_batch(transport: GeoapifyTransport, addresses: list[str], wait_seconds: int) -> list[dict]:
    endpoint = "batch/geocode/search"
    status = transport.request(endpoint, {"filter": "countrycode:us", "type": "amenity"}, addresses)
    if not isinstance(status, dict) or not status.get("id"):
        raise ProviderUnavailable("The batch provider did not return a job identifier.")
    deadline = monotonic() + wait_seconds
    while monotonic() < deadline:
        result = transport.request(endpoint, {"id": status["id"], "format": "json"})
        if isinstance(result, list) and len(result) == len(addresses):
            return result
        if not isinstance(result, dict) or result.get("status") not in {"pending", "processing"}:
            raise ProviderUnavailable("The batch provider did not return a result for every station.")
        sleep(5)
    raise ProviderUnavailable("The batch geocode did not finish before the timeout.")
