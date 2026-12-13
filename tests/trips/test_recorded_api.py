import gzip
import json
from io import BytesIO
from itertools import accumulate
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase, override_settings

from fuel_planner.fuel.types import METERS_PER_MILE
from fuel_planner.stations.importing import activate_snapshot


class RecordedApiTests(TestCase):
    @override_settings(ROUTING_MODE="geoapify", GEOAPIFY_API_KEY="unit-test-key")
    def test_recorded_geometry_with_test_prices_and_provider_call_budget(self):
        cache.clear()
        self.addCleanup(cache.clear)
        with gzip.open(settings.PUBLIC_ROUTE_FIXTURE, "rt", encoding="utf-8") as stream:
            recorded = json.load(stream)

        coordinates = recorded["coordinates"]
        segments = recorded["segment_meters"]
        positions = tuple(accumulate(segments, initial=0))
        prices = ["OPIS Truckstop ID,Truckstop Name,Address,City,State,Retail Price"]
        verified = ["station_id,latitude,longitude,source"]
        for station_id, target_mile in enumerate((375, 750, 1125), start=1):
            target_meter = target_mile * METERS_PER_MILE
            position = min(range(len(positions)), key=lambda index: abs(positions[index] - target_meter))
            longitude, latitude = coordinates[position]
            prices.append(f"{station_id},Fuel {station_id},Main Street,Test City,TX,4.00")
            verified.append(f"{station_id},{latitude},{longitude},https://example.org/{station_id}")
        activate_snapshot("\n".join(prices), "\n".join(verified))

        endpoints = {"Los Angeles, CA": coordinates[0], "Dallas, TX": coordinates[-1]}

        def provider(request, **kwargs):
            url = urlsplit(request.full_url)
            if url.path == "/v1/geocode/search":
                name = parse_qs(url.query)["text"][0]
                longitude, latitude = endpoints[name]
                payload = {"results": [{
                    "formatted": name, "country_code": "us", "lat": latitude,
                    "lon": longitude, "rank": {"confidence": 1},
                }]}
            else:
                self.assertEqual(url.path, "/v1/routing")
                payload = {"features": [{
                    "geometry": {"type": "LineString", "coordinates": coordinates},
                    "properties": {"distance": positions[-1], "legs": [{"steps": [
                        {"distance": length, "from_index": index, "to_index": index + 1}
                        for index, length in enumerate(segments)
                    ]}]},
                }]}
            return BytesIO(json.dumps(payload).encode())

        request = {"start": "Los Angeles, CA", "finish": "Dallas, TX"}
        with patch("fuel_planner.integrations.geoapify.transport.urlopen", side_effect=provider) as upstream:
            cold = self.client.post("/api/v1/fuel-plans", request, content_type="application/json")
            warm = self.client.post("/api/v1/fuel-plans", request, content_type="application/json")
        self.assertEqual(upstream.call_count, 4)
        for response, expected_calls in ((cold, 3), (warm, 1)):
            self.assertEqual(response.status_code, 200)
            plan = response.json()
            self.assertEqual(plan["route_miles"], 1437.982)
            self.assertEqual([stop["station_id"] for stop in plan["stops"]], ["1", "2", "3"])
            self.assertEqual(plan["total_spend_usd"], "375.19")
            self.assertEqual(plan["diagnostics"]["provider_calls"], expected_calls)
