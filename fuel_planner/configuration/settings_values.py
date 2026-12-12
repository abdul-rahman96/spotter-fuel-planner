from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class PlannerConfiguration:
    routing_mode: str
    database: str | Path
    debug: bool
    allowed_hosts: tuple[str, ...]
    django_secret_key: str = field(repr=False)
    geoapify_api_key: str = field(repr=False)
