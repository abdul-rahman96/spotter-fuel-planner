from django.core.cache import cache
from django.utils.crypto import salted_hmac

from .locations import normalize_location
from .types import Geocoder, Place


class CachedGeocoder:
    def __init__(self, provider: Geocoder):
        self.provider = provider

    def resolve(self, text: str) -> Place:
        key = "geoapify-usa-address-v2:" + salted_hmac("spotter.geocode", normalize_location(text)).hexdigest()
        cached = cache.get(key)
        if cached is not None:
            return cached
        result = self.provider.resolve(text)
        cache.set(key, result, timeout=86400)
        return result
