class NoFeasibleFuelPlan(Exception):
    def __init__(self, reachable_route_meter: int):
        self.reachable_route_meter = reachable_route_meter
        super().__init__("The available fuel stops cannot complete the route within range.")
