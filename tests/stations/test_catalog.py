from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.db import IntegrityError
from django.test import TestCase, override_settings

from fuel_planner.stations.geocoding import match_station
from fuel_planner.stations.importing import activate_snapshot, read_prices
from fuel_planner.stations.models import ActiveCatalog, CatalogStation, StationSnapshot

PRICES = """OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price
1,PILOT #42,"I-10, EXIT 20", Tucson ,AZ,1,2.70
1,PILOT #42,"I-10, EXIT 20",Tucson,AZ,1,2.70
1,PILOT #42,"I-10, EXIT 20",Tucson,AZ,1,3.90
2,Another Stop,Main Street,Calgary,AB,2,7.00
"""
MATCHES = "station_id,latitude,longitude,source\n1,32.1,-110.1,https://example.org/location\n"


class ImportTests(TestCase):
    def test_price_choice_and_filtering(self):
        count, profiles = read_prices(PRICES)
        self.assertEqual(count, 4)
        self.assertEqual(set(profiles), {"1"})
        self.assertEqual(profiles["1"].price, Decimal("3.90"))
        self.assertEqual(profiles["1"].city, "Tucson")

    def test_import_is_idempotent_and_preserves_active_snapshot_on_failure(self):
        snapshot = activate_snapshot(PRICES, MATCHES)
        self.assertEqual(activate_snapshot(PRICES, MATCHES).pk, snapshot.pk)
        with patch.object(CatalogStation.objects, "bulk_create", side_effect=IntegrityError):
            with self.assertRaises(IntegrityError):
                activate_snapshot(PRICES.replace("3.90", "3.80"), MATCHES)
        self.assertEqual(StationSnapshot.objects.count(), 1)
        self.assertEqual(CatalogStation.objects.count(), 1)
        self.assertEqual(ActiveCatalog.objects.get(pk=1).snapshot, snapshot)

    def test_match_policy_rejects_localities_and_wrong_branch(self):
        _, profiles = read_prices(PRICES)
        result = {
            "name": "Pilot Travel Center #42", "category": "service.vehicle.fuel",
            "result_type": "amenity", "country_code": "us", "state_code": "AZ",
            "city": "Tucson", "rank": {"confidence": 0.9}, "lat": 32.1, "lon": -110.1,
        }
        self.assertIsNotNone(match_station(profiles["1"], result))
        self.assertIsNone(match_station(profiles["1"], {**result, "result_type": "city"}))
        self.assertIsNone(match_station(profiles["1"], {**result, "name": "Pilot Travel Center #24"}))
        self.assertIsNone(match_station(profiles["1"], {
            **result, "name": "Pilot Travel Center #42 EV Charging", "category": "service.vehicle.charging_station",
        }))
        self.assertIsNone(match_station(profiles["1"], {**result, "category": None}))

    @override_settings(GEOAPIFY_API_KEY="unit-test-key")
    def test_geocode_command_rejects_source_overwrite_and_multiple_batches(self):
        with TemporaryDirectory() as folder:
            prices = Path(folder) / "prices.csv"
            prices.write_text(PRICES, encoding="utf-8")
            alias = Path(folder) / "alias.csv"
            alias.symlink_to(prices)
            manifest = Path(folder) / "manifest.csv"
            with patch("fuel_planner.integrations.geoapify.transport.urlopen") as provider:
                for output in (prices, alias):
                    with self.assertRaisesMessage(CommandError, "different paths"):
                        call_command("geocode_stations", prices=prices, output=output)
                with self.assertRaisesMessage(CommandError, "at most 1000"):
                    call_command("geocode_stations", prices=prices, output=manifest, limit=1001)
                provider.assert_not_called()
            self.assertEqual(prices.read_text(encoding="utf-8"), PRICES)
            self.assertFalse(manifest.exists())
