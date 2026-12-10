"""Automatic neutral pose and viewing-distance estimate.

The first stable second of tracking is treated as the screen centre. That
removes the manual measurement wizard and also cancels any constant webcam
lens offset, because only eye *deltas* drive the parallax projection.
"""

import math
import statistics
from dataclasses import dataclass, field

from .projection import Eye


def robust_median(eyes) -> Eye | None:
    """Component-wise median after dropping samples far from the centre."""
    eyes = [eye for eye in eyes
            if all(map(math.isfinite, (eye.x, eye.y, eye.z)))]
    if not eyes:
        return None
    centre = Eye(statistics.median(eye.x for eye in eyes),
                 statistics.median(eye.y for eye in eyes),
                 statistics.median(eye.z for eye in eyes))
    distances = [math.dist((eye.x, eye.y, eye.z), (centre.x, centre.y, centre.z))
                 for eye in eyes]
    spread = statistics.median(distances)
    limit = 3 * 1.4826 * spread
    kept = [eye for eye, distance in zip(eyes, distances) if distance <= limit]
    if not kept:
        kept = eyes
    return Eye(statistics.median(eye.x for eye in kept),
               statistics.median(eye.y for eye in kept),
               statistics.median(eye.z for eye in kept))


@dataclass
class AutoCalibrator:
    started_at: float
    window_s: float = 1.5
    min_samples: int = 8
    max_wait_s: float = 12.0
    samples: list[Eye] = field(default_factory=list)
    done: bool = False
    result: Eye | None = None
    max_spread_m: float = .03

    def spread(self) -> float:
        """Largest per-axis median absolute deviation in metres."""
        if len(self.samples) < 2:
            return math.inf
        spreads = []
        for axis in ("x", "y", "z"):
            values = [getattr(eye, axis) for eye in self.samples]
            centre = statistics.median(values)
            spreads.append(statistics.median(abs(value - centre) for value in values))
        return max(spreads)

    def add(self, eye: Eye, now: float) -> None:
        if self.done:
            return
        if not all(map(math.isfinite, (eye.x, eye.y, eye.z, now))):
            return
        self.samples.append(eye)
        elapsed = now - self.started_at
        if elapsed >= self.window_s and len(self.samples) >= self.min_samples:
            self._finish()

    def tick(self, now: float) -> None:
        if self.done:
            return
        if now - self.started_at >= self.max_wait_s:
            self._finish(force=True)

    def _finish(self, force: bool = False) -> None:
        if not force and self.spread() > self.max_spread_m and len(self.samples) >= 2:
            return
        self.result = robust_median(self.samples)
        self.done = True

    @property
    def failed(self) -> bool:
        return self.done and self.result is None

    def progress(self, now: float) -> float:
        if self.done:
            return 1.0
        return min(1.0, max(0.0, (now - self.started_at) / self.window_s))

    def apply(self, calibration) -> bool:
        if self.result is None:
            return False
        calibration.center_on_mapped(self.result)
        return True
