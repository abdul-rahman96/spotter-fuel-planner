import json
from http.client import HTTPException
from urllib.error import HTTPError


def is_unavailable_route(error: HTTPError) -> bool:
    if error.code in (404, 422):
        return True
    if error.code != 400 or error.fp is None:
        return False
    try:
        payload = json.loads(error.read(4096))
        message = payload["message"].casefold()
    except (AttributeError, HTTPException, KeyError, OSError, TypeError, ValueError):
        return False
    return message.startswith((
        "no path could be found",
        "no suitable edges near location",
        "too long distance between locations",
    ))
