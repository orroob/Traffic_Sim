"""
config.py — Global simulation parameters.
Modify these values to reconfigure the simulation without touching core logic.
"""

# ── Road ─────────────────────────────────────────────────────────────────────
ROAD_LENGTH_M       = 1000       # Road length in metres (configurable)
NUM_LANES           = 3          # Number of lanes (1–6)
SPEED_LIMIT_KMH     = 80         # Posted speed limit

# ── Simulation ────────────────────────────────────────────────────────────────
SIM_STEP_S          = 0.5        # Simulation time-step in seconds
SIM_DURATION_S      = 300        # Total simulation duration in seconds (0 = unlimited)
REAL_TIME_FACTOR    = 1.0        # 1.0 = real-time, 2.0 = 2× speed, etc.

# ── Vehicle injection ─────────────────────────────────────────────────────────
# Mode: "poisson" | "scripted"
INJECTION_MODE      = "poisson"
POISSON_RATE_VEH_S  = 0.4        # Mean vehicles per second (Poisson mode)

# Scripted scenario: list of (time_s, num_vehicles) tuples
SCRIPTED_ARRIVALS   = [
    (0,   5),
    (30,  10),
    (60,  2),
    (120, 15),
    (180, 3),
]

# ── Traffic light ─────────────────────────────────────────────────────────────
# Mode: "fixed" | "adaptive" | "v2i"
SIGNAL_MODE         = "adaptive"

# Fixed timing (seconds)
FIXED_GREEN_S       = 30
FIXED_YELLOW_S      = 4
FIXED_RED_S         = 30

# Adaptive thresholds
ADAPTIVE_HIGH_DENSITY   = 0.6    # density ratio → extend green
ADAPTIVE_LOW_DENSITY    = 0.2    # density ratio → shorten green
ADAPTIVE_MIN_GREEN_S    = 10
ADAPTIVE_MAX_GREEN_S    = 60

# V2I: minimum vehicles that must broadcast before extending green
V2I_BROADCAST_THRESHOLD = 3

# ── Export ────────────────────────────────────────────────────────────────────
EXPORT_ENABLED      = True
EXPORT_PATH         = "simulation_output.csv"
EXPORT_INTERVAL_S   = 5          # Write a row every N simulated seconds

# ── GUI ───────────────────────────────────────────────────────────────────────
WINDOW_WIDTH        = 1200
WINDOW_HEIGHT       = 600
FPS                 = 60
SHOW_GUI            = True

# Colours (R, G, B)
COLOR_BG            = (30,  30,  30)
COLOR_ROAD          = (60,  60,  60)
COLOR_LANE_MARK     = (200, 200, 100)
COLOR_CAR           = (100, 180, 255)
COLOR_CAR_FAST      = (100, 255, 150)
COLOR_CAR_SLOW      = (255, 120, 80)
COLOR_GREEN         = (50,  220, 80)
COLOR_YELLOW        = (240, 200, 40)
COLOR_RED           = (220, 60,  60)
COLOR_TEXT          = (220, 220, 220)
COLOR_PANEL_BG      = (20,  20,  20)