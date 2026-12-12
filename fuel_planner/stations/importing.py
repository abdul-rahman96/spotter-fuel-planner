import csv
import hashlib
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from io import StringIO

from django.db import transaction

from fuel_planner.routing.types import Coordinates

from .models import ActiveCatalog, CatalogStation, StationSnapshot
from .profiles import PriceProfile, StationMatch

UNITED_STATES = frozenset("""
    AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT
    NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY
""".split())
PRICE_FIELDS = {"OPIS Truckstop ID", "Truckstop Name", "Address", "City", "State", "Retail Price"}
MATCH_FIELDS = {"station_id", "latitude", "longitude", "source"}


def normalize_cell(value: str | None) -> str:
    return " ".join((value or "").split())


def read_prices(text: str) -> tuple[int, dict[str, PriceProfile]]:
    reader = csv.DictReader(StringIO(text, newline=""))
    if not PRICE_FIELDS.issubset(reader.fieldnames or []):
        raise ValueError("The price CSV is missing required columns.")
    grouped = defaultdict(list)
    total_rows = 0
    for row_number, row in enumerate(reader, 2):
        total_rows += 1
        station_id, name, address, city, state, raw_price = (
            normalize_cell(row[field]) for field in
            ("OPIS Truckstop ID", "Truckstop Name", "Address", "City", "State", "Retail Price")
        )
        state = state.upper()
        if state not in UNITED_STATES:
            continue
        try:
            price = Decimal(raw_price)
            if not price.is_finite() or not 0 < price < 1_000_000 or price.as_tuple().exponent < -8:
                raise InvalidOperation
        except InvalidOperation:
            raise ValueError(f"Invalid retail price on row {row_number}.") from None
        if not all((station_id, name, address, city)) or len(station_id) > 32 or len(name) > 160:
            raise ValueError(f"Invalid station identity on row {row_number}.")
        grouped[station_id].append((name, address, city, state, price))

    profiles = {}
    for station_id, group in grouped.items():
        name, address, city, state, _ = group[0]
        if any((other_city.casefold(), other_state) != (city.casefold(), state)
               for _, _, other_city, other_state, _ in group):
            raise ValueError(f"Conflicting locations for station {station_id}.")
        prices = sorted({record[-1] for record in group})
        names = tuple(sorted({record[0] for record in group}))
        profiles[station_id] = PriceProfile(name, names, address, city, state, prices[len(prices) // 2])
    return total_rows, profiles


def read_matches(text: str) -> dict[str, StationMatch]:
    reader = csv.DictReader(StringIO(text, newline=""))
    if not MATCH_FIELDS.issubset(reader.fieldnames or []):
        raise ValueError("The verified station CSV is missing required columns.")
    matches = {}
    for row_number, row in enumerate(reader, 2):
        station_id = normalize_cell(row["station_id"])
        source = normalize_cell(row["source"])
        try:
            latitude = float(row["latitude"])
            longitude = float(row["longitude"])
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError(f"Invalid coordinates on match row {row_number}.") from None
        if not station_id or not source or len(source) > 512 or station_id in matches:
            raise ValueError(f"Invalid station match on row {row_number}.")
        matches[station_id] = StationMatch(Coordinates(latitude, longitude), source)
    return matches


def activate_snapshot(price_csv: str, match_csv: str) -> StationSnapshot:
    total_rows, profiles = read_prices(price_csv)
    matches = read_matches(match_csv)
    if matches.keys() - profiles.keys():
        raise ValueError("The match CSV references stations absent from the U.S. price data.")
    if not profiles or not matches:
        raise ValueError("A station snapshot requires at least one verified U.S. station.")
    digest = hashlib.sha256()
    for document in (price_csv, match_csv):
        digest.update(hashlib.sha256(document.encode()).digest())
    with transaction.atomic():
        snapshot, created = StationSnapshot.objects.get_or_create(
            id=digest.hexdigest(),
            defaults={
                "source_rows": total_rows,
                "domestic_station_count": len(profiles),
                "confirmed_station_count": len(matches),
            },
        )
        if created:
            CatalogStation.objects.bulk_create(
                CatalogStation(
                    snapshot=snapshot, station_id=station_id, name=profiles[station_id].name,
                    latitude=match.coordinates.latitude, longitude=match.coordinates.longitude,
                    price=profiles[station_id].price, source=match.source,
                )
                for station_id, match in matches.items()
            )
        ActiveCatalog.objects.update_or_create(pk=1, defaults={"snapshot": snapshot})
    return snapshot
