"""One Euro adaptive low-pass filter (time in seconds)."""

import math


class OneEuro:
    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.08,
                 d_cutoff: float = 1.0):
        if min_cutoff <= 0 or beta < 0 or d_cutoff <= 0:
            raise ValueError("Invalid filter cutoff")
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.previous: float | None = None
        self.derivative = 0.0
        self.time: float | None = None

    @staticmethod
    def _alpha(dt: float, cutoff: float) -> float:
        return 1.0 / (1.0 + 1.0 / (2.0 * math.pi * cutoff * dt))

    def __call__(self, value: float, time: float) -> float:
        if not math.isfinite(value) or not math.isfinite(time):
            raise ValueError("Filter inputs must be finite")
        if self.previous is None:
            self.previous, self.time = value, time
            return value
        dt = time - self.time
        if dt <= 0:
            return self.previous
        raw_derivative = (value - self.previous) / dt
        a = self._alpha(dt, self.d_cutoff)
        self.derivative += a * (raw_derivative - self.derivative)
        a = self._alpha(dt, self.min_cutoff + self.beta * abs(self.derivative))
        self.previous += a * (value - self.previous)
        self.time = time
        return self.previous


class EyeFilter:
    def __init__(self):
        self.axes = [OneEuro() for _ in range(3)]

    def __call__(self, eye, time):
        from .projection import Eye
        return Eye(*(f(v, time) for f, v in zip(self.axes, (eye.x, eye.y, eye.z))))
