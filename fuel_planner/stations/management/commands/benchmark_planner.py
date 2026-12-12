import math
from time import perf_counter

from django.core.cache import cache
from django.core.management.base import BaseCommand, CommandError
from django.test import Client, override_settings


class Command(BaseCommand):
    help = "Measure Django request latency, local planning time, and provider calls."

    def add_arguments(self, parser):
        parser.add_argument("--start", default="Los Angeles, CA")
        parser.add_argument("--finish", default="Dallas, TX")
        parser.add_argument("--samples", default=25, type=int)
        parser.add_argument("--cold", action="store_true")

    def handle(self, *args, **options):
        count = options["samples"]
        if not 1 <= count <= 100:
            raise CommandError("Sample count must be between 1 and 100.")
        client = Client()
        request = {"start": options["start"], "finish": options["finish"]}
        latencies, local, provider_calls = [], [], set()
        with override_settings(ALLOWED_HOSTS=["testserver"]):
            if not options["cold"]:
                self.measure(client, request)
            for _ in range(count):
                if options["cold"]:
                    cache.clear()
                elapsed_ms, plan = self.measure(client, request)
                latencies.append(elapsed_ms)
                local.append(plan["diagnostics"]["local_planning_ms"])
                provider_calls.add(plan["diagnostics"]["provider_calls"])

        self.stdout.write(
            f"{request['start']} → {request['finish']} · {count} samples · "
            f"{plan['diagnostics']['source']} · {plan['diagnostics']['candidate_count']} candidates"
        )
        self.stdout.write(f"Request p50 {percentile(latencies, 0.50):.2f} ms · p95 {percentile(latencies, 0.95):.2f} ms")
        self.stdout.write(f"Local p50 {percentile(local, 0.50):.2f} ms · p95 {percentile(local, 0.95):.2f} ms")
        self.stdout.write(f"Provider calls per request: {', '.join(map(str, sorted(provider_calls)))}")

    def measure(self, client: Client, request: dict) -> tuple[float, dict]:
        began = perf_counter()
        response = client.post("/api/v1/fuel-plans", request, content_type="application/json")
        elapsed_ms = (perf_counter() - began) * 1000
        result = response.json()
        if response.status_code != 200:
            raise CommandError(result["error"]["message"])
        return elapsed_ms, result


def percentile(values: list[float], quantile: float) -> float:
    return sorted(values)[math.ceil(len(values) * quantile) - 1]
