from unittest import TestCase
from unittest.mock import Mock

from fuel_planner.integrations.geoapify.provider import Geoapify
from fuel_planner.routing.types import AmbiguousLocation, LocationNotFound, ProviderUnavailable


class GeocodedAddressTests(TestCase):
    def setUp(self):
        self.transport = Mock()
        self.provider = Geoapify(self.transport)

    def test_full_address_rejects_confident_city_and_wrong_number(self):
        city = {
            "formatted": "Austin, TX", "country_code": "us", "result_type": "city",
            "lat": 30.27, "lon": -97.74, "rank": {"confidence": 0.8, "match_type": "match_by_city_or_disrict"},
        }
        building = {
            **city, "formatted": "108 Congress Avenue, Austin, TX", "result_type": "building", "lat": 30.26,
            "street": "Congress Avenue", "housenumber": "108",
            "rank": {"confidence": 0.79, "match_type": "match_by_building"},
        }
        payload = {
            "query": {"parsed": {"expected_type": "building", "housenumber": "108", "street": "Congress Ave."}},
            "results": [city, {**building, "housenumber": "180"}],
        }
        self.transport.request.return_value = payload
        with self.assertRaises(LocationNotFound):
            self.provider.resolve("108 Congress Ave., Austin, TX")

        payload["results"].append(building)
        self.assertEqual(self.provider.resolve("108 Congress Ave., Austin, TX").name, building["formatted"])

    def test_general_search_preserves_locality_amenity_and_postcode(self):
        for name, result_type in (("Austin, TX", "city"), ("Austin Central Library", "amenity"), ("78701", "postcode")):
            with self.subTest(name=name):
                self.transport.request.return_value = {
                    "query": {"parsed": {"expected_type": result_type}},
                    "results": [{
                        "formatted": name, "country_code": "us", "result_type": result_type,
                        "lat": 30.27, "lon": -97.74, "rank": {"confidence": 0.85},
                    }],
                }
                self.assertEqual(self.provider.resolve(name).name, name)

    def test_preserves_ambiguity_foreign_location_and_bad_provider_data(self):
        first = {"formatted": "Springfield A", "lat": 35, "lon": -100, "country_code": "us",
                 "rank": {"confidence": 0.9}}
        second = {**first, "formatted": "Springfield B", "lat": 37}
        self.transport.request.return_value = {"results": [first, second]}
        with self.assertRaises(AmbiguousLocation):
            self.provider.resolve("Springfield")
        self.transport.request.return_value = {"query": {"parsed": {"country": "Canada"}}, "results": [first]}
        with self.assertRaises(LocationNotFound):
            self.provider.resolve("Springfield, Canada")
        self.transport.request.return_value = {"results": [{**first, "lat": None}]}
        with self.assertRaises(ProviderUnavailable):
            self.provider.resolve("Springfield")
