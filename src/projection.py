"""Physical screen plane at z=0; viewer is at positive z, scene at negative z."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Eye:
    x: float
    y: float
    z: float


def swapped_depth_eye(eye: Eye, nominal: float) -> Eye:
    """Mirror eye depth around the nominal distance.

    The physical window projection is correct but reads as reversed for this
    demo: moving closer widens the view and makes objects look farther away.
    Mirroring z keeps the reported eye coordinates unchanged while making the
    rendered scene approach when the viewer approaches the screen.
    """
    if not math.isfinite(nominal) or nominal <= 0:
        return eye
    z = max(.40, 2 * nominal - eye.z)
    return Eye(eye.x, eye.y, z)


def frustum(eye: Eye, screen_width: float, screen_height: float,
            near: float = 0.1, far: float = 100.0) -> tuple[float, ...]:
    """Return left, right, bottom, top, near, far for glFrustum, in meters."""
    if (not all(map(math.isfinite, (eye.x, eye.y, eye.z, screen_width,
                                     screen_height, near, far)))
            or screen_width <= 0 or screen_height <= 0 or near <= 0
            or eye.z <= near or far <= near):
        raise ValueError("Invalid screen size, viewer distance, or clipping planes")
    scale = near / eye.z
    return ((-screen_width / 2 - eye.x) * scale,
            (screen_width / 2 - eye.x) * scale,
            (-screen_height / 2 - eye.y) * scale,
            (screen_height / 2 - eye.y) * scale, near, far)
