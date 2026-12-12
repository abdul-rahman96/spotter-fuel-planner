import tomllib
from collections.abc import Mapping
from pathlib import Path

from .settings_values import PlannerConfiguration

ROUTING_MODES = frozenset({"fixture", "recorded", "geoapify"})
LOCAL_OPTIONS = frozenset({"routing_mode", "database", "debug", "allowed_hosts"})
SECRET_OPTIONS = frozenset({"django_secret_key", "geoapify_api_key"})
DEVELOPMENT_SECRET_KEY = "spotter-local-development-only"


def read_configuration(path: Path, keys: frozenset[str], *, optional: bool = False) -> dict:
    try:
        with path.open("rb") as stream:
            document = tomllib.load(stream)
    except FileNotFoundError:
        if optional:
            return {}
        raise ValueError(f"The configuration file {path.name} is missing.") from None
    except (OSError, ValueError):
        raise ValueError(f"The configuration file {path.name} could not be read as TOML.") from None
    if document.keys() - keys:
        # An unrecognized key can itself contain sensitive text.
        raise ValueError(f"The configuration file {path.name} contains an unsupported setting.")

    for key, value in document.items():
        if key == "debug":
            valid = type(value) is bool
        elif key == "allowed_hosts":
            valid = isinstance(value, list) and all(isinstance(host, str) and host.strip() for host in value)
        else:
            valid = isinstance(value, str) and (key == "geoapify_api_key" or bool(value.strip()))
            if key == "routing_mode":
                valid = valid and value in ROUTING_MODES
        if not valid:
            raise ValueError(f"The {key} setting in {path.name} is invalid.")
    if not optional and keys - document.keys():
        raise ValueError(f"The configuration file {path.name} is missing required settings.")
    return document


def configured_database(value: str, base_directory: Path) -> str | Path:
    if value == ":memory:" or value.startswith("file:"):
        return value
    return base_directory / value


def load_configuration(base_directory: Path, environment: Mapping[str, str]) -> PlannerConfiguration:
    defaults = read_configuration(base_directory / "planner.toml", LOCAL_OPTIONS)
    local = read_configuration(base_directory / "data" / "planner.local.toml", LOCAL_OPTIONS, optional=True)
    secrets = read_configuration(base_directory / "data" / "secrets.toml", SECRET_OPTIONS, optional=True)
    routing_mode = local.get("routing_mode", environment.get("SPOTTER_ROUTING_MODE", defaults["routing_mode"]))
    if routing_mode not in ROUTING_MODES:
        raise ValueError("The SPOTTER_ROUTING_MODE environment variable is invalid.")

    if "database" in local:
        database = configured_database(local["database"], base_directory)
    else:
        # Relative legacy values continue to resolve from the current working directory.
        database = environment.get("SPOTTER_DATABASE", configured_database(defaults["database"], base_directory))
    debug = environment["DJANGO_DEBUG"] == "1" if "DJANGO_DEBUG" in environment else defaults["debug"]
    allowed_hosts = (
        environment["DJANGO_ALLOWED_HOSTS"].split(",") if "DJANGO_ALLOWED_HOSTS" in environment
        else defaults["allowed_hosts"]
    )
    return PlannerConfiguration(
        routing_mode=routing_mode,
        database=database,
        debug=local.get("debug", debug),
        allowed_hosts=tuple(local.get("allowed_hosts", allowed_hosts)),
        django_secret_key=secrets.get("django_secret_key", environment.get("DJANGO_SECRET_KEY", DEVELOPMENT_SECRET_KEY)),
        geoapify_api_key=secrets.get("geoapify_api_key", environment.get("GEOAPIFY_API_KEY", "")),
    )
