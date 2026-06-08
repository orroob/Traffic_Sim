"""
gui.py — Real-time pygame visualisation for the traffic simulator.

Layout
------
  Left panel  : road animation (lanes + vehicles + traffic light)
  Right panel : live metrics dashboard + control buttons

Controls (keyboard)
-------------------
  SPACE       : pause / resume
  S           : cycle signal mode  (fixed → adaptive → v2i → ...)
  I           : cycle injection mode (poisson ↔ scripted)
  +/-         : increase / decrease simulation speed
  Q / ESC     : quit
"""

import sys
import math
import time
try:
    import pygame
except ImportError:
    print("pygame not found. Install with:  pip install pygame")
    sys.exit(1)

import config
from traffic_light import SignalState

# ── Layout constants ──────────────────────────────────────────────────────────
_PANEL_W     = 280          # right-side dashboard width
_ROAD_W      = config.WINDOW_WIDTH - _PANEL_W
_ROAD_H      = config.WINDOW_HEIGHT
_LANE_H      = 48           # pixels per lane
_ROAD_PAD_Y  = 60           # top padding before first lane
_CAR_W       = 18           # car rectangle width  (pixels)
_CAR_H       = 10           # car rectangle height (pixels)

_SIGNAL_MODES    = ["fixed", "adaptive", "v2i"]
_INJECTION_MODES = ["poisson", "scripted"]


def _road_x(position_m: float) -> int:
    """Convert a position in metres to an x-pixel on the road canvas."""
    frac = position_m / config.ROAD_LENGTH_M
    return int(10 + frac * (_ROAD_W - 20))


def _lane_y(lane: int) -> int:
    """Centre y-pixel for a given lane index."""
    return _ROAD_PAD_Y + lane * _LANE_H + _LANE_H // 2


class GUI:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Traffic Simulator")
        self.screen  = pygame.display.set_mode(
            (config.WINDOW_WIDTH, config.WINDOW_HEIGHT))
        self.clock   = pygame.time.Clock()
        self._font_s = pygame.font.SysFont("monospace", 12)
        self._font_m = pygame.font.SysFont("monospace", 14, bold=True)
        self._font_l = pygame.font.SysFont("monospace", 18, bold=True)
        self.paused  = False
        self.running = True
        self._sim_speed_factor = config.REAL_TIME_FACTOR

    # ── Event handling ────────────────────────────────────────────────────────

    def handle_events(self, road) -> bool:
        """Process input events. Returns False if quit requested."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_q, pygame.K_ESCAPE):
                    return False
                elif event.key == pygame.K_SPACE:
                    self.paused = not self.paused
                elif event.key == pygame.K_s:
                    self._cycle_signal(road)
                elif event.key == pygame.K_i:
                    self._cycle_injection(road)
                elif event.key in (pygame.K_PLUS, pygame.K_EQUALS,
                                   pygame.K_KP_PLUS):
                    self._sim_speed_factor = min(self._sim_speed_factor * 2, 16)
                elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    self._sim_speed_factor = max(self._sim_speed_factor / 2, 0.25)
        return True

    # ── Drawing ───────────────────────────────────────────────────────────────

    def draw(self, road):
        self.screen.fill(config.COLOR_BG)
        self._draw_road(road)
        self._draw_panel(road)
        pygame.display.flip()
        self.clock.tick(config.FPS)

    def _draw_road(self, road):
        # Road background
        road_rect = pygame.Rect(0, 0, _ROAD_W, _ROAD_H)
        pygame.draw.rect(self.screen, config.COLOR_ROAD, road_rect)

        # Lane dividers
        for lane in range(road.num_lanes + 1):
            y = _ROAD_PAD_Y + lane * _LANE_H
            if lane == 0 or lane == road.num_lanes:
                pygame.draw.line(self.screen, (180, 180, 180),
                                 (0, y), (_ROAD_W, y), 2)
            else:
                # Dashed centre lines
                for x in range(0, _ROAD_W, 30):
                    pygame.draw.line(self.screen, config.COLOR_LANE_MARK,
                                     (x, y), (min(x + 15, _ROAD_W), y), 1)

        # Traffic light stop-line
        sl_x = _road_x(road.traffic_light.position_m)
        signal_color = {
            SignalState.GREEN  : config.COLOR_GREEN,
            SignalState.YELLOW : config.COLOR_YELLOW,
            SignalState.RED    : config.COLOR_RED,
        }[road.traffic_light.state]

        pygame.draw.line(self.screen, signal_color,
                         (sl_x, _ROAD_PAD_Y),
                         (sl_x, _ROAD_PAD_Y + road.num_lanes * _LANE_H), 3)

        # Traffic light bulb icon
        bulb_y = _ROAD_PAD_Y - 22
        pygame.draw.circle(self.screen, signal_color, (sl_x, bulb_y), 8)
        pygame.draw.circle(self.screen, (200, 200, 200), (sl_x, bulb_y), 8, 1)

        # Vehicles
        for veh in road.vehicles:
            x = _road_x(veh.position_m)
            y = _lane_y(veh.lane)
            # Colour encodes speed: green=fast, yellow=medium, red=slow
            ratio = veh.speed_ms / veh.desired_speed_ms if veh.desired_speed_ms > 0 else 0
            if ratio > 0.7:
                color = config.COLOR_CAR_FAST
            elif ratio > 0.3:
                color = config.COLOR_CAR
            else:
                color = config.COLOR_CAR_SLOW
            rect = pygame.Rect(x - _CAR_W // 2, y - _CAR_H // 2,
                               _CAR_W, _CAR_H)
            pygame.draw.rect(self.screen, color, rect, border_radius=3)

            # V2I indicator: small dot
            if veh.v2i_active:
                pygame.draw.circle(self.screen, (255, 255, 100),
                                   (x, y - _CAR_H // 2 - 3), 2)

        # Labels
        self._blit(f"Road: {road.length_m:.0f}m  |  {road.num_lanes} lane(s)",
                   10, 8, self._font_s, config.COLOR_TEXT)
        self._blit(f"Stop-line @ {road.traffic_light.position_m:.0f}m",
                   10, 22, self._font_s, (180, 180, 180))

        # Paused overlay
        if self.paused:
            surf = pygame.Surface((_ROAD_W, _ROAD_H), pygame.SRCALPHA)
            surf.fill((0, 0, 0, 100))
            self.screen.blit(surf, (0, 0))
            self._blit("PAUSED", _ROAD_W // 2 - 40,
                       _ROAD_H // 2, self._font_l, (255, 220, 50))

    def _draw_panel(self, road):
        panel_rect = pygame.Rect(_ROAD_W, 0, _PANEL_W, _ROAD_H)
        pygame.draw.rect(self.screen, config.COLOR_PANEL_BG, panel_rect)
        pygame.draw.line(self.screen, (80, 80, 80),
                         (_ROAD_W, 0), (_ROAD_W, _ROAD_H), 2)

        x0 = _ROAD_W + 12
        y  = 14

        def row(label, value, color=config.COLOR_TEXT):
            nonlocal y
            self._blit(label, x0, y, self._font_s, (150, 150, 150))
            self._blit(str(value), x0 + 140, y, self._font_s, color)
            y += 18

        def sep():
            nonlocal y
            pygame.draw.line(self.screen, (60, 60, 60),
                             (x0, y + 2), (_ROAD_W + _PANEL_W - 12, y + 2), 1)
            y += 10

        self._blit("TRAFFIC SIMULATOR", x0, y, self._font_m, (200, 200, 255))
        y += 24
        sep()

        # ── Time ─────────────────────────────────────────────────────────────
        self._blit("TIME", x0, y, self._font_s, (160, 160, 255))
        y += 16
        row("Sim time",    f"{road.sim_time:.1f} s")
        row("Speed factor", f"{self._sim_speed_factor:.2f}×")
        sep()

        # ── Signal ───────────────────────────────────────────────────────────
        self._blit("SIGNAL", x0, y, self._font_s, (160, 160, 255))
        y += 16
        sig_state = road.traffic_light.state.name
        sig_color = {
            "GREEN" : config.COLOR_GREEN,
            "YELLOW": config.COLOR_YELLOW,
            "RED"   : config.COLOR_RED,
        }.get(sig_state, config.COLOR_TEXT)
        row("State",      sig_state, sig_color)
        row("Mode",       road.traffic_light.mode.upper())
        row("Cycle #",    road.traffic_light.cycle_count)
        row("Green total", f"{road.traffic_light.total_green_s:.0f} s")
        row("Red total",  f"{road.traffic_light.total_red_s:.0f} s")
        sep()

        # ── Flow metrics ──────────────────────────────────────────────────────
        self._blit("FLOW METRICS", x0, y, self._font_s, (160, 160, 255))
        y += 16
        row("Vehicles on road", road.vehicle_count())
        row("Density",    f"{road.density_veh_per_m():.3f} v/m")
        row("Occupancy",  f"{road.density_ratio()*100:.1f} %")
        row("Mean speed", f"{road.mean_speed_kmh():.1f} km/h")
        row("Flow rate",  f"{road.flow_veh_per_hour():.0f} v/h")
        row("Queue",      f"{road.queue_length_m():.0f} m")
        sep()

        # ── Injection ─────────────────────────────────────────────────────────
        self._blit("INJECTION", x0, y, self._font_s, (160, 160, 255))
        y += 16
        row("Mode",       road._injection_mode.upper())
        sep()

        # ── Controls ─────────────────────────────────────────────────────────
        self._blit("CONTROLS", x0, y, self._font_s, (160, 160, 255))
        y += 16
        controls = [
            ("SPACE",  "Pause / Resume"),
            ("S",      "Cycle signal mode"),
            ("I",      "Cycle inject mode"),
            ("+/-",    "Sim speed"),
            ("Q/ESC",  "Quit"),
        ]
        for key, desc in controls:
            self._blit(f"[{key}]", x0, y, self._font_s, (120, 200, 120))
            self._blit(desc,       x0 + 55, y, self._font_s, (180, 180, 180))
            y += 16

        # ── Legend ────────────────────────────────────────────────────────────
        sep()
        self._blit("VEHICLE COLOUR", x0, y, self._font_s, (160, 160, 255))
        y += 16
        for color, label in [
            (config.COLOR_CAR_FAST, "Fast (>70% desired)"),
            (config.COLOR_CAR,      "Medium"),
            (config.COLOR_CAR_SLOW, "Slow / queued"),
        ]:
            pygame.draw.rect(self.screen, color,
                             pygame.Rect(x0, y + 2, 12, 10), border_radius=2)
            self._blit(label, x0 + 18, y, self._font_s, (180, 180, 180))
            y += 16
        self._blit("• yellow dot = V2I active",
                   x0, y, self._font_s, (200, 200, 100))

    def _blit(self, text, x, y, font, color):
        surf = font.render(str(text), True, color)
        self.screen.blit(surf, (x, y))

    # ── Mode cycling ──────────────────────────────────────────────────────────

    def _cycle_signal(self, road):
        idx  = _SIGNAL_MODES.index(road.traffic_light.mode)
        next_mode = _SIGNAL_MODES[(idx + 1) % len(_SIGNAL_MODES)]
        road.set_signal_mode(next_mode)

    def _cycle_injection(self, road):
        idx  = _INJECTION_MODES.index(road._injection_mode)
        next_mode = _INJECTION_MODES[(idx + 1) % len(_INJECTION_MODES)]
        road.set_injection_mode(next_mode)
