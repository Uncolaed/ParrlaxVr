"""Generate the README graphs from the recorded trials and projection math.

Optional developer tool: needs matplotlib, which is not required to run the app.
"""

from __future__ import annotations

import csv
import statistics
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
RESULTS = ROOT / "Results"
IMAGES = ROOT / "docs" / "images"
STILL = (136 / 255, 88 / 255, 206 / 255)
MOVE = (18 / 255, 158 / 255, 150 / 255)
ACCENT = (250 / 255, 128 / 255, 42 / 255)


def rows(name: str):
    path = RESULTS / f"{name}.csv"
    if not path.is_file():
        return []
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def style(axis, title: str, ylabel: str):
    axis.set_title(title, fontsize=13, pad=10)
    axis.set_ylabel(ylabel)
    axis.grid(alpha=.25)
    axis.spines[["top", "right"]].set_visible(False)


def frame_times():
    still, move = rows("still"), rows("move")
    if not still or not move:
        return
    figure, axis = plt.subplots(figsize=(8, 3.6))
    for data, color, label in ((still, STILL, "Relatively still"),
                               (move, MOVE, "Deliberate movement")):
        axis.plot([float(row["elapsed_s"]) for row in data],
                  [float(row["frame_ms"]) for row in data],
                  color=color, linewidth=1.2, label=label)
    axis.axhline(1000 / 60, color="black", linewidth=1, linestyle="--",
                 alpha=.55, label="60 FPS budget")
    axis.set_xlabel("Trial time (s)")
    style(axis, "Recorded trial frame time (pre-async build)", "Frame time (ms)")
    axis.set_ylim(0, 60)
    axis.legend(frameon=False, loc="lower right")
    figure.tight_layout()
    figure.savefig(IMAGES / "frame-time.svg", bbox_inches="tight")
    plt.close(figure)


def jitter():
    still, move = rows("still"), rows("move")
    if not still or not move:
        return
    if not any(row["valid"] == "1" for row in still) or not any(
            row["valid"] == "1" for row in move):
        return
    figure, axis = plt.subplots(figsize=(6.4, 3.6))
    labels = ("x", "y", "z")
    still_values = []
    move_values = []
    for index in range(3):
        axis_name = labels[index]
        still_values.append(statistics.pstdev(
            [float(row[f"eye_{axis_name}_m"]) for row in still
             if row["valid"] == "1"]) * 1000)
        move_values.append(statistics.pstdev(
            [float(row[f"eye_{axis_name}_m"]) for row in move
             if row["valid"] == "1"]) * 1000)
    positions = range(3)
    axis.bar([p - .2 for p in positions], still_values, width=.4,
             color=STILL, label="Relatively still")
    axis.bar([p + .2 for p in positions], move_values, width=.4,
             color=MOVE, label="Deliberate movement")
    axis.set_xticks(list(positions), ["x", "y", "z"])
    style(axis, "Eye-coordinate spread (recorded trial)", "Standard deviation (mm)")
    axis.legend(frameon=False)
    figure.tight_layout()
    figure.savefig(IMAGES / "eye-jitter.svg", bbox_inches="tight")
    plt.close(figure)


def validity():
    still, move = rows("still"), rows("move")
    if not still or not move:
        return
    figure, axis = plt.subplots(figsize=(5.6, 3.2))
    names = ["Relatively still", "Deliberate movement"]
    values = [100 * sum(row["valid"] == "1" for row in still) / len(still),
              100 * sum(row["valid"] == "1" for row in move) / len(move)]
    bars = axis.bar(names, values, color=(STILL, MOVE), width=.55)
    for bar, value in zip(bars, values):
        axis.text(bar.get_x() + bar.get_width() / 2, value + 1,
                  f"{value:.1f}%", ha="center", va="bottom", fontsize=11)
    axis.set_ylim(0, 105)
    style(axis, "Valid tracked frames (recorded trial)", "Valid frames (%)")
    figure.tight_layout()
    figure.savefig(IMAGES / "validity.svg", bbox_inches="tight")
    plt.close(figure)


def parallax():
    from src.projection import Eye, frustum

    def screen_x(eye, depth):
        left, right, _, _, near, _ = frustum(eye, .343, .215)
        camera_x = -eye.x
        camera_z = -depth - eye.z
        ndc_x = (2 * near * camera_x / (right - left) +
                 (right + left) * camera_z / (right - left)) / -camera_z
        return .343 * ndc_x

    depths = [index / 20 for index in range(1, 81)]
    shifts = []
    for depth in depths:
        shifts.append(1000 * (screen_x(Eye(.1, 0, .6), depth) -
                              screen_x(Eye(-.1, 0, .6), depth)))
    figure, axis = plt.subplots(figsize=(7, 3.4))
    axis.plot(depths, shifts, color=ACCENT, linewidth=2)
    axis.axhline(0, color="black", linewidth=.6)
    axis.set_xlabel("Object distance behind the screen (m)")
    style(axis, "Depth-dependent parallax for a ±0.10 m eye shift",
          "Screen displacement (mm)")
    figure.tight_layout()
    figure.savefig(IMAGES / "parallax.svg", bbox_inches="tight")
    plt.close(figure)


def main():
    IMAGES.mkdir(parents=True, exist_ok=True)
    frame_times()
    jitter()
    validity()
    parallax()
    print(f"Wrote graphs to {IMAGES}")


if __name__ == "__main__":
    main()
