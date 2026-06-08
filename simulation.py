"""
simulation.py — Main entry point for the traffic simulator.

Usage
-----
    python simulation.py                     # run with defaults from config.py
    python simulation.py --no-gui            # headless (data export only)
    python simulation.py --signal adaptive   # override signal mode
    python simulation.py --inject scripted   # override injection mode
    python simulation.py --lanes 3 --length 2000  # road dimensions
    python simulation.py --duration 600      # run for 10 minutes sim-time

All overrides can be combined freely.
"""

import argparse
import time
import sys
import config


def parse_args():
    p = argparse.ArgumentParser(description="Macroscopic Traffic Simulator")
    p.add_argument("--no-gui",   action="store_true",
                   help="Disable pygame window (headless mode)")
    p.add_argument("--signal",   choices=["fixed", "adaptive", "v2i"],
                   help="Signal control mode")
    p.add_argument("--inject",   choices=["poisson", "scripted"],
                   help="Vehicle injection mode")
    p.add_argument("--lanes",    type=int,   help="Number of lanes")
    p.add_argument("--length",   type=float, help="Road length in metres")
    p.add_argument("--duration", type=float, help="Simulation duration in seconds")
    p.add_argument("--rate",     type=float, help="Poisson arrival rate (veh/s)")
    return p.parse_args()


def apply_args(args):
    """Override config.py values with CLI arguments where provided."""
    if args.signal:   config.SIGNAL_MODE         = args.signal
    if args.inject:   config.INJECTION_MODE       = args.inject
    if args.lanes:    config.NUM_LANES            = args.lanes
    if args.length:   config.ROAD_LENGTH_M        = args.length
    if args.duration: config.SIM_DURATION_S       = args.duration
    if args.rate:     config.POISSON_RATE_VEH_S   = args.rate
    if args.no_gui:   config.SHOW_GUI             = False


def run():
    args = parse_args()
    apply_args(args)

    # Late imports so config overrides are in place before modules read them
    from road     import Road
    from exporter import Exporter

    road     = Road()
    exporter = Exporter() if config.EXPORT_ENABLED else None

    gui = None
    if config.SHOW_GUI:
        from gui import GUI
        gui = GUI()

    print("=" * 55)
    print("  Traffic Simulator  —  starting")
    print(f"  Road      : {config.ROAD_LENGTH_M}m × {config.NUM_LANES} lane(s)")
    print(f"  Signal    : {config.SIGNAL_MODE}")
    print(f"  Injection : {config.INJECTION_MODE}")
    print(f"  Duration  : {config.SIM_DURATION_S}s  (0 = unlimited)")
    print(f"  GUI       : {'yes (pygame)' if gui else 'no (headless)'}")
    print("=" * 55)

    dt          = config.SIM_STEP_S
    wall_per_step = dt / max(config.REAL_TIME_FACTOR, 0.01)
    last_wall   = time.perf_counter()

    try:
        while True:
            # ── GUI events ────────────────────────────────────────────────────
            if gui:
                if not gui.handle_events(road):
                    break
                if gui.paused:
                    gui.draw(road)
                    time.sleep(0.05)
                    continue
                wall_per_step = dt / max(gui._sim_speed_factor, 0.01)

            # ── Simulation step ───────────────────────────────────────────────
            road.step(dt)
            if exporter:
                exporter.update(road)

            # ── Duration check ────────────────────────────────────────────────
            if (config.SIM_DURATION_S > 0 and
                    road.sim_time >= config.SIM_DURATION_S):
                print(f"\n[Simulation] Reached {config.SIM_DURATION_S}s — stopping.")
                break

            # ── Render ────────────────────────────────────────────────────────
            if gui:
                gui.draw(road)

            # ── Real-time pacing (headless) ───────────────────────────────────
            if not gui:
                now   = time.perf_counter()
                sleep = wall_per_step - (now - last_wall)
                if sleep > 0:
                    time.sleep(sleep)
                last_wall = time.perf_counter()

                # Headless progress print every 10 sim-seconds
                if round(road.sim_time, 1) % 10 == 0:
                    print(f"  t={road.sim_time:6.1f}s | "
                          f"vehicles={road.vehicle_count():3d} | "
                          f"density={road.density_ratio()*100:5.1f}% | "
                          f"speed={road.mean_speed_kmh():5.1f} km/h | "
                          f"flow={road.flow_veh_per_hour():6.0f} v/h | "
                          f"queue={road.queue_length_m():5.0f}m | "
                          f"signal={road.traffic_light.state.name}")

    except KeyboardInterrupt:
        print("\n[Simulation] Interrupted by user.")

    finally:
        if exporter:
            exporter.close()
        if gui:
            import pygame
            pygame.quit()

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n── Final summary ─────────────────────────────────────")
    print(f"  Simulated time   : {road.sim_time:.1f} s")
    print(f"  Signal cycles    : {road.traffic_light.cycle_count}")
    print(f"  Total green      : {road.traffic_light.total_green_s:.1f} s")
    print(f"  Total red        : {road.traffic_light.total_red_s:.1f} s")
    print(f"  Final vehicle cnt: {road.vehicle_count()}")
    print(f"  Final mean speed : {road.mean_speed_kmh():.1f} km/h")
    print(f"  Final flow rate  : {road.flow_veh_per_hour():.0f} veh/h")
    print("──────────────────────────────────────────────────────\n")


if __name__ == "__main__":
    run()
