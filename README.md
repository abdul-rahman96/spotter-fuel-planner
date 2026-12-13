# Spotter Fuel Planner

A Django API that finds fuel stops along a U.S. driving route and minimizes estimated fuel spend using the station prices in the active OPIS snapshot. The truck starts with 50 prepaid gallons and can drive up to 500 miles at 10 mpg.

## Run the demo

```sh
docker build -t spotter-fuel-planner .
docker run --rm -p 127.0.0.1:8000:8000 spotter-fuel-planner
```

Open [the map](http://127.0.0.1:8000/map) or send a request. Fixture mode needs neither the private CSV nor a Geoapify key. The browser uses Leaflet and a public basemap.

```sh
curl --json '{"start":"Demo Origin","finish":"Demo Finish"}' \
  http://127.0.0.1:8000/api/v1/fuel-plans
```

The demo returns 1,150 miles, two stops, and $223.00. Try `Demo Short Trip` for a $0.00 plan or `Demo Gap` for a `422` response with the farthest reachable position.

To run directly with Python 3.12 or later, activate a virtual environment and run the following.

```sh
python -m pip install -r requirements.txt
python manage.py migrate
SPOTTER_ROUTING_MODE=fixture python manage.py runserver
```

## Recorded or live routes

The included Los Angeles–Dallas route geometry comes from the public OSRM service. Long routes require an active station catalog.

Provide your own price CSV and verified coordinate manifest. See `python manage.py help import_stations` for the import command and `python manage.py help geocode_stations` for batch matching. Store local inputs under `data/`.

Select `recorded` or `geoapify` in `data/planner.local.toml`. Live mode requires a Geoapify API key in `data/secrets.toml`. Local TOML overrides environment variables, which override `planner.toml`. The [Geoapify dashboard](https://myprojects.geoapify.com/) provides an API key.

## API and code

- `POST /api/v1/fuel-plans` accepts `start` and `finish` and returns GeoJSON, estimated miles, itemized purchases, and total spend. `400` indicates invalid input, `422` covers unresolved locations, unavailable routes, or fuel gaps, and `503` covers provider or catalog failures.
- `trips/` validates requests and coordinates routing, station selection, and fuel planning. `fuel/` owns the vehicle model, optimizer, and receipt calculations. `stations/` manages the SQLite catalog. `integrations/geoapify/` handles the provider.
- Geoapify takes three backend calls for two uncached endpoints and one with both cached. Station access miles are estimates. An optional replay command checks a plan against independently measured legs supplied by the reviewer.

## Verify

```sh
docker run --rm --network none spotter-fuel-planner python manage.py test
python manage.py help verify_recorded_route
```

The test suite runs offline with synthetic prices. The recorded route comes from [FOSSGIS OSRM](https://routing.openstreetmap.de/about.html) using [OpenStreetMap data](https://www.openstreetmap.org/copyright).
