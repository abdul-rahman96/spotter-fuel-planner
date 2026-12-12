import json
from http.client import HTTPException
from threading import Lock
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from fuel_planner.routing.types import NoDrivingRoute, ProviderUnavailable

from .http_errors import is_unavailable_route


class GeoapifyTransport:
    def __init__(self, key: str, timeout: float = 5):
        self.key = key
        self.timeout = timeout
        self.call_count = 0
        self.lock = Lock()

    def request(self, endpoint: str, parameters: dict, body: list | None = None) -> dict | list:
        if not self.key:
            raise ProviderUnavailable("The routing provider is not configured.")
        query = urlencode({**parameters, "apiKey": self.key})
        request = Request(
            f"https://api.geoapify.com/v1/{endpoint}?{query}",
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
        )
        with self.lock:
            self.call_count += 1
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.load(response)
        except HTTPError as error:
            with error:
                unavailable_route = endpoint == "routing" and is_unavailable_route(error)
            if unavailable_route:
                raise NoDrivingRoute("No driving route was found.") from None
            raise ProviderUnavailable("The routing provider returned an error.") from None
        except (HTTPException, OSError, ValueError):
            raise ProviderUnavailable("The routing provider could not be reached or returned invalid data.") from None
