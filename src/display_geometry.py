"""Detect monitor identity, physical size, and virtual-screen geometry.

Linux reads EDID straight from sysfs, which works on Wayland where X11-only
libraries cannot. Other platforms fall back to ``screeninfo`` when available
and finally to a 24-inch assumption so the app still starts.
"""

import json
import math
import shutil
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path

DRM_ROOT = Path("/sys/class/drm")
EDID_HEADER = bytes.fromhex("00ffffffffffff00")
FALLBACK_DIAGONAL_MM = 609.6  # 24-inch class display


@dataclass(frozen=True)
class EdidInfo:
    name: str
    width_mm: float
    height_mm: float
    preferred_px: tuple[int, int] | None = None


@dataclass(frozen=True)
class Monitor:
    index: int
    name: str
    width_mm: float
    height_mm: float
    pixel_size: tuple[int, int]
    connector: str | None = None
    estimated: bool = False
    x_px: int | None = None
    y_px: int | None = None
    scale: float = 1.0
    logical_size: tuple[int, int] | None = None

    @property
    def window_base(self) -> tuple[int, int]:
        return self.logical_size or self.pixel_size

    @property
    def width_m(self) -> float:
        return self.width_mm / 1000

    @property
    def height_m(self) -> float:
        return self.height_mm / 1000

    def label(self) -> str:
        width, height = self.pixel_size
        suffix = " (size estimated)" if self.estimated else ""
        return f"{self.name} | {width}x{height} | {self.width_mm:.0f}x{self.height_mm:.0f} mm{suffix}"


@dataclass(frozen=True)
class ScreenGeometry:
    """Physical size of the area the renderer actually fills."""

    width_m: float
    height_m: float
    viewport_px: tuple[int, int]


def parse_edid(raw: bytes) -> EdidInfo | None:
    """Extract monitor name and physical size from a raw EDID block."""
    if len(raw) < 128 or not raw.startswith(EDID_HEADER):
        return None
    width_cm, height_cm = raw[21], raw[22]
    if width_cm <= 0 or height_cm <= 0:
        return None

    name = ""
    for offset in range(54, 126, 18):
        descriptor = raw[offset:offset + 18]
        if (descriptor[:3] == b"\x00\x00\x00" and descriptor[3] == 0xFC):
            name = descriptor[5:18].decode("ascii", errors="ignore").strip("\x00 \r\n")
            if name:
                break

    preferred = None
    descriptor = raw[54:72]
    if descriptor[:2] != b"\x00\x00":
        horizontal = descriptor[2] | ((descriptor[4] & 0xF0) << 4)
        vertical = descriptor[5] | ((descriptor[7] & 0xF0) << 4)
        if horizontal > 0 and vertical > 0:
            preferred = (horizontal, vertical)

    return EdidInfo(name or "Unknown monitor", width_cm * 10.0, height_cm * 10.0,
                    preferred)


def parse_modes(text: str) -> set[tuple[int, int]]:
    modes = set()
    for line in text.splitlines():
        width, _, height = line.strip().partition("x")
        if width.isdigit() and height.isdigit():
            modes.add((int(width), int(height)))
    return modes


def refine_size(width_mm: float, height_mm: float,
                pixel_size: tuple[int, int]) -> tuple[float, float]:
    """Reconcile rounded EDID centimetres with the real pixel aspect ratio."""
    pixel_width, pixel_height = pixel_size
    if min(width_mm, height_mm, pixel_width, pixel_height) <= 0:
        raise ValueError("Physical and pixel dimensions must be positive")
    diagonal_mm = math.hypot(width_mm, height_mm)
    pixel_diagonal = math.hypot(pixel_width, pixel_height)
    scale = diagonal_mm / pixel_diagonal
    return pixel_width * scale, pixel_height * scale


def fallback_size(pixel_size: tuple[int, int],
                  diagonal_mm: float = FALLBACK_DIAGONAL_MM) -> tuple[float, float]:
    pixel_width, pixel_height = pixel_size
    pixel_diagonal = math.hypot(pixel_width, pixel_height)
    scale = diagonal_mm / pixel_diagonal
    return pixel_width * scale, pixel_height * scale


def _read_text(path: Path) -> str:
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def _linux_candidates():
    candidates = []
    if not DRM_ROOT.is_dir():
        return candidates
    for directory in sorted(DRM_ROOT.iterdir()):
        edid_path = directory / "edid"
        if not edid_path.is_file():
            continue
        if _read_text(directory / "status") != "connected":
            continue
        if _read_text(directory / "enabled") == "disabled":
            continue
        try:
            info = parse_edid(edid_path.read_bytes())
        except OSError:
            info = None
        if info is None:
            continue
        modes = parse_modes(_read_text(directory / "modes"))
        if info.preferred_px:
            modes.add(info.preferred_px)
        candidates.append((directory.name, info, modes))
    return candidates


def linux_monitors(desktop_sizes, layout=None) -> list[Monitor]:
    layout = layout or {}
    candidates = _linux_candidates()
    monitors = []
    used = set()
    for index, pixel_size in enumerate(desktop_sizes):
        pixel_size = tuple(pixel_size)
        matches = [item for item in candidates
                   if item[0] not in used and pixel_size in item[2]]
        if not matches:
            matches = [item for item in candidates
                       if item[0] not in used and item[1].preferred_px == pixel_size]
        if not matches:
            for connector, info, modes in candidates:
                if connector in used:
                    continue
                short = connector.split("-", 1)[1] if connector.startswith("card") else connector
                scale = (layout.get(short) or (0, 0, 1.0))[2] or 1.0
                scaled = (round(pixel_size[0] * scale), round(pixel_size[1] * scale))
                if scaled in modes:
                    matches = [(connector, info, modes)]
                    break
        if matches:
            connector, info, modes = matches[0]
            used.add(connector)
            short = connector.split("-", 1)[1] if connector.startswith("card") else connector
            scale = (layout.get(short) or (0, 0, 1.0))[2] or 1.0
            if pixel_size in modes:
                physical = pixel_size
            else:
                scaled = (round(pixel_size[0] * scale), round(pixel_size[1] * scale))
                physical = scaled if scaled in modes else (info.preferred_px or pixel_size)
            width_mm, height_mm = refine_size(info.width_mm, info.height_mm, physical)
            logical = (max(1, round(physical[0] / scale)),
                       max(1, round(physical[1] / scale)))
            monitors.append(Monitor(index, info.name, width_mm, height_mm,
                                    physical, connector, scale=scale,
                                    logical_size=logical))
        else:
            width_mm, height_mm = fallback_size(pixel_size)
            monitors.append(Monitor(index, f"Display {index}", width_mm, height_mm,
                                    pixel_size, None, estimated=True))
    return monitors


def _screeninfo_monitors(desktop_sizes) -> list[Monitor]:
    try:
        import screeninfo
    except ImportError:
        return []
    try:
        infos = screeninfo.get_monitors()
    except Exception:
        return []
    monitors = []
    used = set()
    for index, pixel_size in enumerate(desktop_sizes):
        pixel_size = tuple(pixel_size)
        match = None
        for position, info in enumerate(infos):
            if position in used:
                continue
            if (int(info.width), int(info.height)) == pixel_size:
                match = (position, info)
                break
        if match is None:
            width_mm, height_mm = fallback_size(pixel_size)
            monitors.append(Monitor(index, f"Display {index}", width_mm, height_mm,
                                    pixel_size, None, estimated=True))
            continue
        position, info = match
        used.add(position)
        width_mm = float(getattr(info, "width_mm", 0) or 0)
        height_mm = float(getattr(info, "height_mm", 0) or 0)
        if width_mm <= 0 or height_mm <= 0:
            width_mm, height_mm = fallback_size(pixel_size)
            estimated = True
        else:
            width_mm, height_mm = refine_size(width_mm, height_mm, pixel_size)
            estimated = False
        monitors.append(Monitor(index, getattr(info, "name", "") or f"Display {index}",
                                width_mm, height_mm, pixel_size, None, estimated))
    return monitors


def hyprland_layout() -> dict[str, tuple[int, int, float]]:
    """Read monitor origin and scale from Hyprland; empty when unavailable."""
    if not shutil.which("hyprctl"):
        return {}
    try:
        completed = subprocess.run(["hyprctl", "monitors", "-j"],
                                   capture_output=True, text=True, timeout=1.5,
                                   check=False)
        data = json.loads(completed.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}
    layout = {}
    for item in data if isinstance(data, list) else ():
        name = item.get("name")
        if not name:
            continue
        try:
            layout[name] = (int(item["x"]), int(item["y"]),
                            float(item.get("scale", 1.0)))
        except (KeyError, TypeError, ValueError):
            continue
    return layout


def _apply_layout(monitors: list[Monitor], layout=None) -> list[Monitor]:
    layout = hyprland_layout() if layout is None else layout
    if not layout:
        return monitors
    result = []
    for monitor in monitors:
        connector = monitor.connector or ""
        short = connector.split("-", 1)[1] if connector.startswith("card") else connector
        entry = layout.get(short) or layout.get(short.upper())
        if entry:
            scale = entry[2] or 1.0
            logical = (max(1, round(monitor.pixel_size[0] / scale)),
                       max(1, round(monitor.pixel_size[1] / scale)))
            monitor = replace(monitor, x_px=entry[0], y_px=entry[1], scale=scale,
                              logical_size=logical)
        result.append(monitor)
    return result


def detect_monitors(desktop_sizes) -> list[Monitor]:
    if not desktop_sizes:
        return []
    layout = hyprland_layout()
    if sys.platform.startswith("linux"):
        monitors = linux_monitors(desktop_sizes, layout)
        if monitors:
            return _apply_layout(monitors, layout)
    monitors = _screeninfo_monitors(desktop_sizes)
    if monitors:
        return _apply_layout(monitors, layout)
    fallback = [Monitor(index, f"Display {index}", *fallback_size(tuple(size)),
                        tuple(size), None, True)
                for index, size in enumerate(desktop_sizes)]
    return _apply_layout(fallback, layout)


def screen_geometry(monitor: Monitor, viewport_px: tuple[int, int]) -> ScreenGeometry:
    """Physical size of a viewport measured against the panel's pixel density.

    SDL reports logical window sizes on scaled Wayland desktops, so the
    compositor scale converts them back to physical panel pixels.
    """
    panel_width, panel_height = monitor.pixel_size
    width, height = viewport_px
    if min(width, height, panel_width, panel_height) <= 0:
        raise ValueError("Viewport and panel sizes must be positive")
    scale = monitor.scale or 1.0
    return ScreenGeometry(monitor.width_m * width * scale / panel_width,
                          monitor.height_m * height * scale / panel_height,
                          (width, height))


def default_window_size(monitor: Monitor, fraction: float = .7,
                        minimum: tuple[int, int] = (960, 600)) -> tuple[int, int]:
    base_width, base_height = monitor.window_base
    width = max(minimum[0], int(base_width * fraction))
    height = max(minimum[1], int(base_height * fraction))
    width = min(width, base_width) & ~1
    height = min(height, base_height) & ~1
    return width, height
