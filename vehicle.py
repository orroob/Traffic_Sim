"""
vehicle.py — Car agent for macroscopic traffic simulation.

In macroscopic mode each vehicle carries:
  - position along the road (metres from entry)
  - instantaneous speed
  - desired speed (sampled from a distribution at spawn)
  - lane assignment

The physics are simplified LWR-inspired: speed is modulated by
local density rather than explicit car-following equations, keeping
the model truly macroscopic while still animating individual cars.
"""

import random
import config

# ── Constants ─────────────────────────────────────────────────────────────────
_SPEED_MEAN_KMH  = config.SPEED_LIMIT_KMH * 0.85   # average desired speed
_SPEED_STD_KMH   = config.SPEED_LIMIT_KMH * 0.10   # speed variation
_MIN_SPEED_KMH   = 5.0                               # crawl speed in jam
_CAR_LENGTH_M    = 4.5                               # average car body length

def _kmh_to_ms(kmh: float) -> float:
    return kmh / 3.6

def _ms_to_kmh(ms: float) -> float:
    return ms * 3.6


class Vehicle:
    """Single car on the road."""

    _id_counter = 0

    def __init__(self, lane: int, v2i_enabled: bool = False):
        Vehicle._id_counter += 1
        self.id: int          = Vehicle._id_counter
        self.lane: int        = lane                          # 0-indexed
        self.position_m: float = 0.0                         # metres from entry
        self.length_m: float  = _CAR_LENGTH_M

        # Desired (free-flow) speed in m/s
        desired_kmh = random.gauss(_SPEED_MEAN_KMH, _SPEED_STD_KMH)
        desired_kmh = max(_MIN_SPEED_KMH,
                          min(desired_kmh, config.SPEED_LIMIT_KMH))
        self.desired_speed_ms: float = _kmh_to_ms(desired_kmh)
        self.speed_ms: float         = self.desired_speed_ms

        # V2I: whether this vehicle broadcasts its state to infrastructure
        self.v2i_active: bool = v2i_enabled and random.random() < 0.7

        self.active: bool = True   # False once it exits the road

    # ── Physics ───────────────────────────────────────────────────────────────

    def update(self, density_ratio: float, signal_allows: bool, dt: float):
        """
        Advance vehicle one time-step.

        density_ratio : local occupancy [0..1] from the road model
        signal_allows : True if vehicle is free to move through light
        dt            : time-step in seconds
        """
        # Speed modulation: Greenshields-style linear speed-density model
        # v = v_desired * (1 - density_ratio)
        target_speed = self.desired_speed_ms * max(0.0, 1.0 - density_ratio)
        target_speed = max(_kmh_to_ms(_MIN_SPEED_KMH), target_speed)

        # Stop at red light (only vehicles near the stop-line are affected)
        if not signal_allows:
            target_speed = 0.0

        # Smooth acceleration / deceleration (first-order lag)
        alpha = 0.15  # responsiveness [0..1]
        self.speed_ms += alpha * (target_speed - self.speed_ms)
        self.speed_ms  = max(0.0, self.speed_ms)

        self.position_m += self.speed_ms * dt

        # Mark vehicle as exited once it clears the road
        if self.position_m >= config.ROAD_LENGTH_M:
            self.active = False

    # ── Accessors ─────────────────────────────────────────────────────────────

    @property
    def speed_kmh(self) -> float:
        return _ms_to_kmh(self.speed_ms)

    @property
    def desired_speed_kmh(self) -> float:
        return _ms_to_kmh(self.desired_speed_ms)

    def __repr__(self):
        return (f"Vehicle(id={self.id}, lane={self.lane}, "
                f"pos={self.position_m:.1f}m, spd={self.speed_kmh:.1f}km/h)")
