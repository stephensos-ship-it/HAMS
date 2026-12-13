"""Independent scan/command timing and measured travel for one selected robot.

Runs in the suite process, outside the contended pipelines. Position interpolation
uses Gazebo ground truth, not commanded speed or the pipeline's possibly lagging clock.
"""

from bisect import bisect_left
import math


class StopObserver:
    """Measure one stop using scan timestamps and ground-truth positions in metres."""

    def __init__(self, stop_distance):
        self.stop_distance = stop_distance
        self.positions = []  # (sim stamp, true x, forward speed)
        self.moving = False
        self.seen = None  # (scan sim stamp, publication wall stamp)
        self.zeros = []
        self.command = None  # (observer sim time, publication wall stamp)
        self.still_since = None
        self.rest_x = None

    def position(self, stamp, x, speed):
        if self.positions and stamp <= self.positions[-1][0]:
            return
        self.positions.append((stamp, x, speed))
        self.moving |= speed > 0.05
        if self.command is None or self.rest_x is not None:
            return
        if not abs(speed) < 0.01:
            self.still_since = None
            return
        if self.still_since is None:
            self.still_since = stamp
        if stamp - self.still_since >= 0.5:
            self.rest_x = x

    def scan(self, scan, published):
        if not self.moving or self.seen is not None:
            return
        for i, distance in enumerate(scan.ranges):
            if not scan.range_min < distance < scan.range_max:
                continue
            angle = scan.angle_min + i * scan.angle_increment
            x, y = distance * math.cos(angle), distance * math.sin(angle)
            # Same declared grid/strip as the controller; timing and positions are external.
            if (
                x > 0
                and 0 <= round(x / 0.1) * 0.1 < self.stop_distance
                and abs(round(y / 0.1) * 0.1) < 0.35
            ):
                stamp = scan.header.stamp.sec + scan.header.stamp.nanosec / 1e9
                self.seen = (stamp, published)
                self.select_command()
                break

    def stop_command(self, sim, published):
        if sim is not None:
            self.zeros.append((sim, published))
            self.select_command()

    def select_command(self):
        # Cross-topic delivery can reorder messages. Use source timestamps so a
        # command received just before its triggering scan is still counted.
        if self.seen is None or self.command is not None:
            return

        scan_sim, scan_published = self.seen
        candidates = []
        for command_sim, command_published in self.zeros:
            # A zero source timestamp means the middleware did not provide one.
            if command_published and scan_published:
                follows_scan = command_published >= scan_published
            else:
                follows_scan = command_sim >= scan_sim
            if follows_scan:
                candidates.append((command_sim, command_published))

        if candidates:
            self.command = min(candidates, key=lambda command: command[1] or command[0])

    def interpolate(self, stamp, column=1):
        if not self.positions or not self.positions[0][0] <= stamp <= self.positions[-1][0]:
            return None
        index = bisect_left(self.positions, stamp, key=lambda point: point[0])
        after = self.positions[index]
        if after[0] == stamp:
            return after[column]
        before = self.positions[index - 1]
        # Missing ground truth must not silently turn into an estimated measurement.
        if after[0] - before[0] > 0.05:
            return None
        fraction = (stamp - before[0]) / (after[0] - before[0])
        return before[column] + fraction * (after[column] - before[column])

    def measurements(self):
        start = self.interpolate(self.seen[0]) if self.seen else None
        command_x = self.interpolate(self.command[0]) if self.command else None
        return {
            'observer_reaction_real_ms': (
                (self.command[1] - self.seen[1]) * 1000
                if self.command and self.seen and self.command[1] and self.seen[1]
                else None
            ),
            'observer_reaction_sim_ms': (
                (self.command[0] - self.seen[0]) * 1000 if self.command and self.seen else None
            ),
            'reaction_distance_m': (
                command_x - start if command_x is not None and start is not None else None
            ),
            'stopping_travel_m': (
                self.rest_x - start if self.rest_x is not None and start is not None else None
            ),
            'actual_speed_mps': self.interpolate(self.seen[0], 2) if self.seen else None,
            'brake_scan_stamp': self.seen[0] if self.seen else None,
            'brake_scan_true_gap_m': 5.8 - 0.252 - start if start is not None else None,
            'observer_rest_gap_m': (
                5.8 - 0.252 - self.rest_x if self.rest_x is not None else None
            ),
        }
