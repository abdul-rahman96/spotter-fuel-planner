from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, override_settings

from fuel_planner.stations.identity import build_ambiguous_aliases, identifies_station
from fuel_planner.stations.importing import read_prices

PRICES = """OPIS Truckstop ID,Truckstop Name,Address,City,State,Retail Price
1,PILOT TRAVEL CENTER,"I-10, EXIT 20",Tucson,AZ,3.50
2,PILOT TRAVEL CENTER,"I-10, EXIT 25",Tucson,AZ,3.60
3,OTHER FUEL,104 Main Street,Tucson,AZ,3.70
4,OTHER FUEL,124 Main Street,Tucson,AZ,3.80
"""
FUEL_RESULT = {
    "name": "Pilot Travel Center", "category": "service.vehicle.fuel",
    "result_type": "amenity", "country_code": "us", "state_code": "AZ",
    "city": "Tucson", "rank": {"confidence": 0.9}, "lat": 32.1, "lon": -110.1,
}


@override_settings(GEOAPIFY_API_KEY="unit-test-key")
class VerifiedManifestTests(SimpleTestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.prices = Path(temporary.name, "prices.csv")
        self.prices.write_text(PRICES, encoding="utf-8")
        self.manifest = Path(temporary.name, "verified.csv")
        self.manifest.write_text("previous manifest", encoding="utf-8")
        self.output = StringIO()

    def run_batch(self, *outcomes, offset=0, limit=None):
        def request(endpoint, parameters, body=None):
            if body is not None:
                addresses.extend(body)
                return {"id": "test-batch"}
            return [
                {"query": {"text": address}, **outcome}
                for address, outcome in zip(addresses, outcomes)
            ]

        addresses = []
        with patch("fuel_planner.stations.geocoding.GeoapifyTransport.request", side_effect=request):
            call_command(
                "geocode_stations", prices=self.prices, output=self.manifest,
                offset=offset, limit=limit or len(outcomes), stdout=self.output,
            )

    def test_same_name_across_batches_requires_unique_exit(self):
        with self.assertRaisesMessage(CommandError, "No station results could be verified."):
            self.run_batch(FUEL_RESULT, offset=1)
        self.assertIn("Unverified station 2 (ambiguous)", self.output.getvalue())
        self.assertEqual(self.manifest.read_text(), "previous manifest")

        unique = {**FUEL_RESULT, "address_line1": "I-10, exit 20"}
        self.run_batch(unique)
        self.assertIn("\n1,32.1,-110.1,", self.manifest.read_text())
        with self.assertRaisesMessage(CommandError, "No station results could be verified."):
            self.run_batch(unique, offset=1)
        self.assertIn("\n1,32.1,-110.1,", self.manifest.read_text())

    def test_mixed_results_publish_valid_rows_and_report_bad_coordinates(self):
        bad = dict(FUEL_RESULT)
        bad.pop("lon")
        self.run_batch({**FUEL_RESULT, "address_line1": "I-10 exit 20"}, bad)
        self.assertIn("\n1,32.1,-110.1,", self.manifest.read_text())
        self.assertNotIn("\n2,", self.manifest.read_text())
        self.assertIn("Unverified station 2 (invalid_coordinate)", self.output.getvalue())

    def test_short_response_and_wholly_rejected_batch_preserve_previous_manifest(self):
        with self.assertRaisesMessage(CommandError, "did not return a result for every station"):
            self.run_batch(FUEL_RESULT, limit=2)
        self.assertEqual(self.manifest.read_text(), "previous manifest")

        for value in ("-110.1", float("nan"), 181, True):
            with self.subTest(value=value):
                with self.assertRaisesMessage(CommandError, "No station results could be verified."):
                    self.run_batch({**FUEL_RESULT, "lon": value})
                self.assertEqual(self.manifest.read_text(), "previous manifest")

    def test_distinct_number_or_explicit_branch_can_disambiguate(self):
        _, profiles = read_prices(PRICES)
        aliases = build_ambiguous_aliases(profiles)
        street = {"name": "Other Fuel", "street": "Main St.", "housenumber": "104"}
        self.assertTrue(identifies_station("3", profiles["3"], street, aliases))
        self.assertFalse(identifies_station("4", profiles["4"], street, aliases))

        with_branches = PRICES.replace('CENTER,"I-10, EXIT 20', 'CENTER #12,"I-10, EXIT 20')
        with_branches = with_branches.replace('CENTER,"I-10, EXIT 25', 'CENTER #13,"I-10, EXIT 25')
        _, branched = read_prices(with_branches)
        aliases = build_ambiguous_aliases(branched)
        self.assertTrue(identifies_station("1", branched["1"], {"name": "Pilot Travel Center #12"}, aliases))
        conflicting = {"name": "Pilot Travel Center #12", "street": "I-10 exit 25"}
        self.assertFalse(identifies_station("1", branched["1"], conflicting, aliases))
