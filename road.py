"""
road.py — Road and lane model.

Responsibilities:
  - Hold the list of active vehicles
  - Compute macroscopic flow metrics (density, flow rate, mean speed)
  - Manage vehicle injection (Poisson and scripted modes)
  - Delegate per-vehicle physics updates
"""

import random
import math
from typing import List, Tuple
import config
from vehicle import Vehicle
from traffic_light import TrafficLight


# ── Injection helpers ─────────────────────────────────────────────────────────

class PoissonInjector:
    """Generates vehicle arrivals as a Poisson process."""

    def __init__(self, rate_per_s: float):
        self.rate      = rate_per_s   # λ  (vehicles / second)
        self._residual = 0.0          # fractional carry-over between steps

    def arrivals(self, dt: float) -> int:
        """Return number of vehicles to spawn in this time-step."""
        expected         = self.rate * dt + self._residual
        count            = int(expected)
        self._residual   = expected - count
        # Stochastic rounding to maintain correct long-run average
        if random.random() < self._residual:
            count         += 1
            self._residual = 0.0
        return count


class ScriptedInjector:
    """Spawns batches of vehicles at pre-defined simulation times."""

    def __init__(self, schedule: List[Tuple[float, int]]):
        # schedule: [(time_s, num_vehicles), ...]  must be sorted by time
        self._schedule = sorted(schedule, key=lambda x: x[0])
        self._index    = 0

    def arrivals(self, sim_time: float, dt: float) -> int:
        count = 0
        while (self._index < len(self._schedule) and
               self._schedule[self._index][0] <= sim_time):
            count       += self._schedule[self._index][1]
            self._index += 1
        return count


# ── Road ─────────────────────────────────────────────────────────────────────

class Road:
    """
    Straight multi-lane road segment.

    Macroscopic metrics are computed over a sliding measurement window
    (the full road length by default) following the fundamental diagram:
        flow (veh/s) = density (veh/m) × mean_speed (m/s)
    """

    # Jam density: max vehicles per metre per lane (bumper-to-bumper)
    _JAM_DENSITY_PER_LANE = 1.0 / 6.0   # ~6 m per vehicle at standstill

    def __init__(self):
        self.length_m   : float         = config.ROAD_LENGTH_M
        self.num_lanes  : int           = config.NUM_LANES
        self.vehicles   : List[Vehicle] = []
        self.traffic_light              = TrafficLight(
            position_m = self.length_m * 0.75   # stop-line at 75% of road
        )

        # Choose injector
        mode = config.INJECTION_MODE
        if mode == "poisson":
            self._injector = PoissonInjector(config.POISSON_RATE_VEH_S)
        elif mode == "scripted":
            self._injector = ScriptedInjector(config.SCRIPTED_ARRIVALS)
        else:
            raise ValueError(f"Unknown injection mode: {mode}")

        self._injection_mode = mode

        # Metrics history (appended every step, read by exporter & GUI)
        self.history: List[dict] = []
        self._sim_time = 0.0

    # ── Public API ────────────────────────────────────────────────────────────

    def step(self, dt: float):
        """Advance the entire road one time-step."""
        self._sim_time += dt

        # 1. Inject new vehicles
        self._inject_vehicles(dt)

        # 2. Compute current density for signal & physics
        density_ratio  = self.density_ratio()
        v2i_count      = self._v2i_broadcast_count()

        # 3. Update traffic light
        self.traffic_light.update(dt,
                                  density_ratio   = density_ratio,
                                  v2i_broadcast_count = v2i_count)

        # 4. Update each vehicle
        for veh in self.vehicles:
            signal_ok = self.traffic_light.allows_passage(veh.position_m)
            veh.update(density_ratio, signal_ok, dt)

        # 5. Remove exited vehicles
        self.vehicles = [v for v in self.vehicles if v.active]

        # 6. Record metrics
        self._record_metrics()

    def set_signal_mode(self, mode: str):
        self.traffic_light.set_mode(mode)

    def set_injection_mode(self, mode: str):
        assert mode in ("poisson", "scripted")
        self._injection_mode = mode
        if mode == "poisson":
            self._injector = PoissonInjector(config.POISSON_RATE_VEH_S)
        else:
            self._injector = ScriptedInjector(config.SCRIPTED_ARRIVALS)

    # ── Macroscopic metrics ───────────────────────────────────────────────────

    def vehicle_count(self) -> int:
        return len(self.vehicles)

    def density_veh_per_m(self) -> float:
        """Vehicles per metre (summed over all lanes, divided by road length)."""
        if self.length_m == 0:
            return 0.0
        return len(self.vehicles) / self.length_m

    def density_ratio(self) -> float:
        """Occupancy relative to jam density [0..1]."""
        jam = self._JAM_DENSITY_PER_LANE * self.num_lanes
        return min(self.density_veh_per_m() / jam, 1.0) if jam > 0 else 0.0

    def mean_speed_ms(self) -> float:
        if not self.vehicles:
            return 0.0
        return sum(v.speed_ms for v in self.vehicles) / len(self.vehicles)

    def mean_speed_kmh(self) -> float:
        return self.mean_speed_ms() * 3.6

    def flow_veh_per_s(self) -> float:
        """Fundamental diagram: q = k × v"""
        return self.density_veh_per_m() * self.mean_speed_ms()

    def flow_veh_per_hour(self) -> float:
        return self.flow_veh_per_s() * 3600

    def queue_length_m(self) -> float:
        """Distance from stop-line back to last stopped/slow vehicle."""
        stop_line = self.traffic_light.position_m
        slow_threshold_ms = 2.0   # < 7.2 km/h → considered queued
        queued = [v for v in self.vehicles
                  if v.position_m < stop_line and
                     v.speed_ms   < slow_threshold_ms]
        if not queued:
            return 0.0
        return stop_line - min(v.position_m for v in queued)

    @property
    def sim_time(self) -> float:
        return self._sim_time

    # ── Internal ──────────────────────────────────────────────────────────────

    def _inject_vehicles(self, dt: float):
        if self._injection_mode == "poisson":
            n = self._injector.arrivals(dt)
        else:
            n = self._injector.arrivals(self._sim_time, dt)

        v2i_mode = (self.traffic_light.mode == "v2i")
        for _ in range(n):
            lane = random.randint(0, self.num_lanes - 1)
            self.vehicles.append(Vehicle(lane=lane, v2i_enabled=v2i_mode))

    def _v2i_broadcast_count(self) -> int:
        """Count V2I-active vehicles approaching the stop-line."""
        stop_line = self.traffic_light.position_m
        return sum(1 for v in self.vehicles
                   if v.v2i_active and v.position_m < stop_line)

    def _record_metrics(self):
        self.history.append({
            "time_s"            : round(self._sim_time, 2),
            "vehicle_count"     : self.vehicle_count(),
            "density_veh_per_m" : round(self.density_veh_per_m(), 4),
            "density_ratio"     : round(self.density_ratio(), 4),
            "mean_speed_kmh"    : round(self.mean_speed_kmh(), 2),
            "flow_veh_per_hour" : round(self.flow_veh_per_hour(), 1),
            "queue_length_m"    : round(self.queue_length_m(), 1),
            "signal_state"      : self.traffic_light.state.name,
            "signal_mode"       : self.traffic_light.mode,
            "injection_mode"    : self._injection_mode,
        })
