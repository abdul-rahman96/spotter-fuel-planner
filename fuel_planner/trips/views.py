import json
import logging
from time import perf_counter

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from fuel_planner.fuel.exceptions import NoFeasibleFuelPlan
from fuel_planner.fuel.ledger import distance_in_miles
from fuel_planner.routing.types import AmbiguousLocation, LocationNotFound, NoDrivingRoute, ProviderUnavailable
from fuel_planner.stations.contracts import NoStationCatalog

from .composition import build_planner
from .presentation import plan_response

logger = logging.getLogger(__name__)

PLANNING_ERRORS = {
    LocationNotFound: (422, "location_not_found"),
    AmbiguousLocation: (422, "ambiguous_location"),
    NoDrivingRoute: (422, "route_unavailable"),
    NoStationCatalog: (503, "station_catalog_missing"),
    NoFeasibleFuelPlan: (422, "fuel_plan_unavailable"),
    ProviderUnavailable: (503, "provider_unavailable"),
}
HANDLED_ERRORS = tuple(PLANNING_ERRORS)


def problem(status: int, code: str, message: str, **details) -> JsonResponse:
    return JsonResponse({"error": {"code": code, "message": message, **details}}, status=status)


@csrf_exempt
@require_POST
def fuel_plans(request):
    if request.content_type != "application/json":
        return problem(400, "invalid_request", "The request must contain JSON.")
    try:
        payload = json.loads(request.body)
    except (UnicodeError, ValueError, RequestDataTooBig):
        return problem(400, "invalid_request", "The request does not contain valid JSON.")
    if not isinstance(payload, dict) or any(
        not isinstance(payload.get(field), str) or not 1 <= len(payload[field].strip()) <= 256
        for field in ("start", "finish")
    ):
        return problem(400, "invalid_request", "Start and finish must contain 1 to 256 characters.")

    start_time = perf_counter()
    planner, provider = build_planner()
    try:
        result = planner.plan(payload["start"].strip(), payload["finish"].strip())
    except HANDLED_ERRORS as error:
        # Use the first matching type, including a subclass of an expected error.
        status, code = next(PLANNING_ERRORS[kind] for kind in PLANNING_ERRORS if isinstance(error, kind))
        if isinstance(error, NoFeasibleFuelPlan):
            return problem(
                status, code, str(error),
                farthest_reachable_station_mile=distance_in_miles(error.reachable_route_meter),
                provider_calls=provider.call_count,
            )
        return problem(status, code, str(error), provider_calls=provider.call_count)
    finally:
        logger.info("Fuel plan request completed in %.1f ms with %d provider calls.",
                    (perf_counter() - start_time) * 1000, provider.call_count)
    return JsonResponse(plan_response(result, provider.call_count))


@require_GET
def map_page(request):
    return render(request, "map.html", {"routing_mode": settings.ROUTING_MODE})
