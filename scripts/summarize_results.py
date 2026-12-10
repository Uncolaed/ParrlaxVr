"""Summarize a recorded trial; use a stationary trial for eye jitter."""

import argparse
import csv
import math
import statistics


def summarize(rows):
    if not rows:
        raise ValueError("No frames in trial")
    valid = [row for row in rows if row["valid"] == "1"]
    timings = sorted(float(row["frame_ms"]) for row in rows)
    capture = sorted(float(row["capture_pose_ms"]) for row in rows)
    result = {
        "frames": len(rows),
        "valid_percent": round(100 * len(valid) / len(rows), 1),
        "frame_median_ms": round(statistics.median(timings), 2),
        "frame_p95_ms": round(timings[math.ceil(.95 * len(timings)) - 1], 2),
        "capture_pose_median_ms": round(statistics.median(capture), 2),
    }
    for axis in "xyz":
        values = [float(row[f"eye_{axis}_m"]) for row in valid]
        result[f"eye_{axis}_jitter_mm"] = (round(statistics.pstdev(values) * 1000, 2)
                                         if values else None)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file")
    args = parser.parse_args()
    with open(args.csv_file, newline="") as file:
        rows = [row for row in csv.DictReader(file) if row["mode"] == "webcam"]
    for name, value in summarize(rows).items():
        print(f"{name}: {value}")


if __name__ == "__main__":
    main()
