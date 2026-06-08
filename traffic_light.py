"""
traffic_light.py — Traffic signal controller.

Supports three switchable modes:
  "fixed"    — classic pre-timed green/yellow/red cycle
  "adaptive" — extends or shortens green based on upstream density
  "v2i"      — responds to V2I broadcast count from approaching vehicles

All modes share the same public interface so the simulation loop
never needs to branch on mode itself.
"""

from enum import Enum, auto
import config


class SignalState(Enum):
    GREEN  = auto()
    YELLOW = auto()
    RED    = auto()


class TrafficLight:
    """
    Traffic signal placed at a fixed position on the road.

    Parameters
    ----------
    position_m : distance from road entry where the stop-line sits
    mode       : "fixed" | "adaptive" | "v2i"
    """

    def __init__(self, position_m: float, mode: str = config.SIGNAL_MODE):
        self.position_m  = position_m
        self.mode        = mode
        self.state       = SignalState.GREEN
        self._timer      = 0.0          # seconds spent in current state
        self._green_dur  = float(config.FIXED_GREEN_S)
        self._yellow_dur = float(config.FIXED_YELLOW_S)
        self._red_dur    = float(config.FIXED_RED_S)

        # Metrics
        self.total_green_s  = 0.0
        self.total_red_s    = 0.0
        self.cycle_count    = 0

    # ── Public API ────────────────────────────────────────────────────────────

    def update(self, dt: float, density_ratio: float = 0.0,
               v2i_broadcast_count: int = 0):
        """
        Advance the signal one time-step.

        density_ratio        : upstream occupancy [0..1]  (used by adaptive)
        v2i_broadcast_count  : number of V2I-active vehicles approaching
        """
        self._timer += dt

        # Accumulate state time for metrics
        if self.state == SignalState.GREEN:
            self.total_green_s += dt
        elif self.state == SignalState.RED:
            self.total_red_s   += dt

        # Recalculate green duration each step for adaptive / v2i modes
        if self.state == SignalState.GREEN:
            self._update_green_duration(density_ratio, v2i_broadcast_count)

        # ── State machine ────────────────────────────────────────────────────
        if self.state == SignalState.GREEN and self._timer >= self._green_dur:
            self._transition(SignalState.YELLOW)

        elif self.state == SignalState.YELLOW and self._timer >= self._yellow_dur:
            self._transition(SignalState.RED)

        elif self.state == SignalState.RED and self._timer >= self._red_dur:
            self._transition(SignalState.GREEN)
            self.cycle_count += 1

    def allows_passage(self, vehicle_position_m: float) -> bool:
        """
        Returns True if a vehicle at the given position may proceed.
        Vehicles past the stop-line are always free; vehicles before it
        are blocked on red/yellow.
        """
        if vehicle_position_m >= self.position_m:
            return True  # already through
        return self.state == SignalState.GREEN

    def set_mode(self, mode: str):
        """Hot-swap signal mode at runtime."""
        assert mode in ("fixed", "adaptive", "v2i"), f"Unknown mode: {mode}"
        self.mode = mode

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _transition(self, new_state: SignalState):
        self.state  = new_state
        self._timer = 0.0

    def _update_green_duration(self, density_ratio: float,
                                v2i_count: int):
        """Compute the green phase length based on active mode."""
        if self.mode == "fixed":
            self._green_dur = float(config.FIXED_GREEN_S)

        elif self.mode == "adaptive":
            if density_ratio >= config.ADAPTIVE_HIGH_DENSITY:
                # Heavy traffic → push toward max green
                self._green_dur = config.ADAPTIVE_MAX_GREEN_S
            elif density_ratio <= config.ADAPTIVE_LOW_DENSITY:
                # Light traffic → shorten green, give red to cross-flow
                self._green_dur = config.ADAPTIVE_MIN_GREEN_S
            else:
                # Linear interpolation between min and max
                span  = (config.ADAPTIVE_HIGH_DENSITY -
                         config.ADAPTIVE_LOW_DENSITY)
                frac  = ((density_ratio - config.ADAPTIVE_LOW_DENSITY) / span)
                g_span = (config.ADAPTIVE_MAX_GREEN_S -
                          config.ADAPTIVE_MIN_GREEN_S)
                self._green_dur = config.ADAPTIVE_MIN_GREEN_S + frac * g_span

        elif self.mode == "v2i":
            # Extend green proportionally to connected vehicles queuing
            extra = min(v2i_count * 2, 20)   # up to +20 s from V2I
            base  = float(config.FIXED_GREEN_S)
            if v2i_count >= config.V2I_BROADCAST_THRESHOLD:
                self._green_dur = min(base + extra,
                                      config.ADAPTIVE_MAX_GREEN_S)
            else:
                self._green_dur = base

    # ── Repr ──────────────────────────────────────────────────────────────────

    def __repr__(self):
        return (f"TrafficLight(pos={self.position_m}m, "
                f"mode={self.mode}, state={self.state.name}, "
                f"timer={self._timer:.1f}s)")
