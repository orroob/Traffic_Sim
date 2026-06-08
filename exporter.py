"""
exporter.py — Writes simulation metrics to a CSV file.

A new row is appended every EXPORT_INTERVAL_S simulated seconds.
The file is flushed immediately so data is readable even mid-run.
"""

import csv
import os
import config


_FIELDS = [
    "time_s",
    "vehicle_count",
    "density_veh_per_m",
    "density_ratio",
    "mean_speed_kmh",
    "flow_veh_per_hour",
    "queue_length_m",
    "signal_state",
    "signal_mode",
    "injection_mode",
]


class Exporter:
    def __init__(self, path: str = config.EXPORT_PATH):
        self.path            = path
        self._last_export_t  = -config.EXPORT_INTERVAL_S  # export on first step
        self._file           = open(path, "w", newline="")
        self._writer         = csv.DictWriter(self._file, fieldnames=_FIELDS)
        self._writer.writeheader()
        self._file.flush()

    def update(self, road):
        """Call once per simulation step; writes row when interval elapses."""
        if not config.EXPORT_ENABLED:
            return
        t = road.sim_time
        if t - self._last_export_t >= config.EXPORT_INTERVAL_S:
            if road.history:
                self._writer.writerow(road.history[-1])
                self._file.flush()
            self._last_export_t = t

    def close(self):
        self._file.close()
        print(f"[Exporter] Data saved → {os.path.abspath(self.path)}")
