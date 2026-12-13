import json
from decimal import Decimal
from http.client import IncompleteRead
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from django.core.cache import cache
from django.test import TestCase, override_settings


class FakeProvider:
    def __init__(self):
        self.endpoints = []
        self.route_error = None
        self.route_geometry = [[[-98.0, 32.0], [-97.0, 32.0]]]
        self.route_properties = {"distance": 95_000}

    def __call__(self, request, **kwargs):
        url = urlsplit(request.full_url)
        self.endpoints.append(url.path)
        if url.path == "/v1/geocode/search":
            name = parse_qs(url.query)["text"][0]
            return BytesIO(json.dumps({"results": [{
                "formatted": name, "country_code": "us", "lat": 32.0,
                "lon": -98.0 if name == "Start" else -97.0,
                "rank": {"confidence": 1},
            }]}).encode())
        if self.route_error is not None:
            raise self.route_error
        return BytesIO(json.dumps({
            "features": [{
                "geometry": {"type": "MultiLineString", "coordinates": self.route_geometry},
                "properties": self.route_properties,
            }],
        }).encode())


class FuelPlanTests(TestCase):
    endpoint = "/api/v1/fuel-plans"

    def post_trip(self, start="Start", finish="Finish"):
        return self.client.post(self.endpoint, {"start": start, "finish": finish}, content_type="application/json")

    @override_settings(ROUTING_MODE="fixture")
    def test_synthetic_route_and_short_route(self):
        response = self.post_trip("Demo Origin", "Demo Finish")
        self.assertEqual(response.status_code, 200)
        plan = response.json()
        self.assertEqual(plan["total_spend_usd"], "223.00")
        self.assertEqual(len(plan["stops"]), 2)
        self.assertEqual([stop["leg_miles"] for stop in plan["stops"]], [300.0, 460.0])
        self.assertEqual(plan["map"]["features"][3]["properties"]["role"], "stop")
        self.assertEqual(plan["diagnostics"]["provider_calls"], 0)
        self.assertEqual(sum(Decimal(stop["cost_usd"]) for stop in plan["stops"]), Decimal(plan["total_spend_usd"]))
        short = self.post_trip("Demo Origin", "Demo Short Trip").json()
        self.assertEqual(short["stops"], [])
        self.assertEqual(short["total_spend_usd"], "0.00")

    @override_settings(ROUTING_MODE="geoapify", GEOAPIFY_API_KEY="unit-test-key")
    def test_cold_and_warm_call_budget(self):
        cache.clear()
        provider = FakeProvider()
        with patch("fuel_planner.integrations.geoapify.transport.urlopen", side_effect=provider):
            cold = self.post_trip()
            warm = self.post_trip()
        self.assertEqual(cold.status_code, 200)
        self.assertEqual(warm.status_code, 200)
        self.assertEqual(cold.json()["diagnostics"]["provider_calls"], 3)
        self.assertEqual(warm.json()["diagnostics"]["provider_calls"], 1)
        self.assertEqual(provider.endpoints.count("/v1/routing"), 2)

    @override_settings(ROUTING_MODE="geoapify", GEOAPIFY_API_KEY="unit-test-key")
    def test_timeout_and_quota(self):
        for failure in (URLError(TimeoutError()), HTTPError("https://example.com", 429, "", None, None)):
            cache.clear()
            with self.subTest(failure=failure), patch("fuel_planner.integrations.geoapify.transport.urlopen", side_effect=failure):
                result = self.post_trip()
                self.assertEqual(result.status_code, 503)
                self.assertEqual(result.json()["error"]["code"], "provider_unavailable")
                self.assertEqual(result.json()["error"]["provider_calls"], 2)

    @override_settings(ROUTING_MODE="geoapify", GEOAPIFY_API_KEY="unit-test-key")
    def test_full_address_rejects_city_fallback_before_routing(self):
        cache.clear()
        self.addCleanup(cache.clear)

        def lookup(request, **kwargs):
            self.assertEqual(urlsplit(request.full_url).path, "/v1/geocode/search")
            return BytesIO(json.dumps({
                "query": {"parsed": {"expected_type": "building", "street": "Congress Ave", "housenumber": "108"}},
                "results": [{
                    "formatted": "Austin, TX", "country_code": "us", "result_type": "city",
                    "lat": 30.27, "lon": -97.74, "rank": {"confidence": 0.8},
                }],
            }).encode())

        with patch("fuel_planner.integrations.geoapify.transport.urlopen", side_effect=lookup):
            response = self.post_trip("108 Congress Ave, Austin, TX", "Dallas, TX")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "location_not_found")
        self.assertEqual(response.json()["error"]["provider_calls"], 2)

    @override_settings(ROUTING_MODE="geoapify", GEOAPIFY_API_KEY="")
    def test_missing_live_key_fails_without_upstream_calls(self):
        cache.clear()
        with patch("fuel_planner.integrations.geoapify.transport.urlopen") as provider:
            response = self.post_trip()
        provider.assert_not_called()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "provider_unavailable")
        self.assertEqual(response.json()["error"]["provider_calls"], 0)

    def test_input_validation_does_not_contact_provider(self):
        with patch("fuel_planner.integrations.geoapify.transport.urlopen") as provider:
            result = self.client.post(self.endpoint, '{"start":', content_type="application/json")
            self.assertEqual(result.status_code, 400)
            self.assertEqual(self.post_trip(finish=" ").status_code, 400)
            provider.assert_not_called()

    @override_settings(ROUTING_MODE="geoapify", GEOAPIFY_API_KEY="unit-test-key")
    def test_known_no_path_response_and_unexpected_bad_request(self):
        for message, status, code in (
            ("No path could be found for input", 422, "route_unavailable"),
            ("Failed to parse location", 503, "provider_unavailable"),
        ):
            cache.clear()
            provider = FakeProvider()
            provider.route_error = HTTPError(
                "https://example.com", 400, "", None,
                BytesIO(json.dumps({"message": message}).encode()),
            )
            with self.subTest(message=message), patch("fuel_planner.integrations.geoapify.transport.urlopen", side_effect=provider):
                response = self.post_trip()
            self.assertEqual(response.status_code, status)
            self.assertEqual(response.json()["error"]["code"], code)

    @override_settings(ROUTING_MODE="geoapify", GEOAPIFY_API_KEY="unit-test-key")
    def test_malformed_and_incomplete_provider_routes(self):
        for route_error in (None, IncompleteRead(b"partial", 40)):
            cache.clear()
            provider = FakeProvider()
            provider.route_properties = None
            provider.route_error = route_error
            with self.subTest(route_error=route_error), patch("fuel_planner.integrations.geoapify.transport.urlopen", side_effect=provider):
                response = self.post_trip()
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["error"]["code"], "provider_unavailable")

    @override_settings(ROUTING_MODE="geoapify", GEOAPIFY_API_KEY="unit-test-key")
    def test_route_cannot_snap_a_long_distance_away_from_the_finish(self):
        cache.clear()
        provider = FakeProvider()
        provider.route_geometry[0][-1] = [-97.5, 32.0]
        with patch("fuel_planner.integrations.geoapify.transport.urlopen", side_effect=provider):
            response = self.post_trip()
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "route_unavailable")

    @override_settings(ROUTING_MODE="geoapify", GEOAPIFY_API_KEY="unit-test-key")
    def test_route_needing_fuel_distinguishes_missing_catalog_from_a_station_gap(self):
        cache.clear()
        provider = FakeProvider()
        provider.route_properties["distance"] = 900_000
        with patch("fuel_planner.integrations.geoapify.transport.urlopen", side_effect=provider):
            response = self.post_trip()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "station_catalog_missing")

    @override_settings(ROUTING_MODE="fixture")
    def test_unknown_location_and_invalid_method(self):
        self.assertEqual(self.post_trip("Demo Origin", "Unknown").json()["error"]["code"], "location_not_found")
        self.assertEqual(self.client.get(self.endpoint).status_code, 405)
        self.assertContains(self.client.get("/map"), "Offline demo using synthetic stops and prices.")
        self.assertContains(self.client.get("/map"), "Estimated driving miles")

    @override_settings(ROUTING_MODE="fixture")
    def test_infeasible_trip_reports_the_station_gap(self):
        response = self.post_trip("Demo Origin", "Demo Gap")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "fuel_plan_unavailable")
        self.assertEqual(response.json()["error"]["farthest_reachable_station_mile"], 760.0)
