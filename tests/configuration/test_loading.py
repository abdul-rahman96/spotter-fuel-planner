from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fuel_planner.configuration.loading import load_configuration


class ConfigurationTests(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        defaults = Path(__file__).resolve().parents[2] / "planner.toml"
        (self.root / "planner.toml").write_bytes(defaults.read_bytes())
        (self.root / "data").mkdir()

    def test_defaults_work_without_optional_files_or_live_key(self):
        configuration = load_configuration(self.root, {})
        self.assertEqual(configuration.routing_mode, "geoapify")
        self.assertEqual(configuration.database, self.root / "planner.sqlite3")
        self.assertFalse(configuration.debug)
        self.assertEqual(configuration.geoapify_api_key, "")

    def test_legacy_values_fill_keys_absent_from_local_files(self):
        (self.root / "data" / "planner.local.toml").write_text('routing_mode = "fixture"')
        configuration = load_configuration(self.root, {
            "SPOTTER_ROUTING_MODE": "recorded",
            "SPOTTER_DATABASE": "relative.sqlite3",
            "DJANGO_DEBUG": "1",
            "DJANGO_ALLOWED_HOSTS": "first.example,second.example",
            "DJANGO_SECRET_KEY": "legacy-secret",
            "GEOAPIFY_API_KEY": "legacy-provider-token",
        })
        self.assertEqual(configuration.routing_mode, "fixture")
        self.assertEqual(configuration.database, "relative.sqlite3")
        self.assertTrue(configuration.debug)
        self.assertEqual(configuration.allowed_hosts, ("first.example", "second.example"))
        self.assertEqual(configuration.django_secret_key, "legacy-secret")
        self.assertEqual(configuration.geoapify_api_key, "legacy-provider-token")

    def test_local_files_override_environment_per_key(self):
        (self.root / "data" / "planner.local.toml").write_text(
            'routing_mode = "recorded"\ndatabase = "data/local.sqlite3"\ndebug = false\nallowed_hosts = []\n'
        )
        (self.root / "data" / "secrets.toml").write_text(
            'geoapify_api_key = ""\ndjango_secret_key = "file-secret"\n'
        )
        configuration = load_configuration(self.root, {
            "SPOTTER_ROUTING_MODE": "geoapify",
            "SPOTTER_DATABASE": "legacy.sqlite3",
            "DJANGO_DEBUG": "1",
            "DJANGO_ALLOWED_HOSTS": "legacy.example",
            "DJANGO_SECRET_KEY": "legacy-secret",
            "GEOAPIFY_API_KEY": "legacy-provider-token",
        })
        self.assertEqual(configuration.routing_mode, "recorded")
        self.assertEqual(configuration.database, self.root / "data" / "local.sqlite3")
        self.assertFalse(configuration.debug)
        self.assertEqual(configuration.allowed_hosts, ())
        self.assertEqual(configuration.django_secret_key, "file-secret")
        self.assertEqual(configuration.geoapify_api_key, "")

    def test_invalid_files_identify_source_without_echoing_values(self):
        local = self.root / "data" / "planner.local.toml"
        for value, expected in (
            ('routing_mode = "private-placeholder"', "routing_mode setting in planner.local.toml"),
            ('debug = "private-placeholder"', "debug setting in planner.local.toml"),
            ('allowed_hosts = ["", 3]', "allowed_hosts setting in planner.local.toml"),
            ('database = ""', "database setting in planner.local.toml"),
            ('private-placeholder = "unknown"', "unsupported setting"),
            ('routing_mode = "private-placeholder', "could not be read as TOML"),
        ):
            with self.subTest(value=value):
                local.write_text(value, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, expected) as failure:
                    load_configuration(self.root, {})
                self.assertNotIn("private-placeholder", str(failure.exception))
        local.unlink()
        with self.assertRaisesRegex(ValueError, "SPOTTER_ROUTING_MODE"):
            load_configuration(self.root, {"SPOTTER_ROUTING_MODE": "invalid"})
