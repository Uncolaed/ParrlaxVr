# Evaluation record

Graphs for this record are in `docs/images/` and can be regenerated with
`.venv/bin/python scripts/make_plots.py` after installing `requirements-dev.txt`.

> **Note (current code):** the trial below was recorded with the earlier
> manual-calibration, synchronous tracking build. The program now detects the
> panel automatically, auto-centres on the first stable pose, shows a live face
> preview, and runs capture/inference on a worker thread. Re-record the trials
> before quoting new frame-time or responsiveness numbers; the data below is
> still the honest record of the hardware trial it describes.

Tested on 10 December 2026 using an ASUS FHD built-in webcam and the laptop display (BOE NE160QDM-NZC, 2560 × 1600 physical pixels, 1600 × 1000 desktop logical pixels). The display controller reports a 340 × 220 mm panel. The demo used those reported dimensions, an **estimated** 110 mm lens height above the screen center, and an assumed 600 mm eye distance. The visible area, lens offset, and focal length were not independently measured, so absolute geometry accuracy is unverified. `config.local.json` contains the local trial settings and is excluded from Git.

Run `sh setup.sh`, `python main.py --calibrate`, then `python main.py --record Results/still.csv` and `python main.py --record Results/move.csv` from the activated environment. The `still` trial was the second run and was relatively steady; the `move` trial was the first run and involved deliberate head movement. The names were corrected after the participant confirmed this order. Each trial lasted about 22 seconds. The CSVs are excluded from the public repo but included in the local submission package.

| Measure | Relatively still | Deliberate movement |
| --- | ---: | ---: |
| Frames | 409 | 409 |
| Valid tracked frames | 94.9% | 77.8% |
| Median application frame time | 51.08 ms | 50.99 ms |
| 95th percentile frame time | 53.61 ms | 53.68 ms |
| Median capture and pose time | 50.71 ms | 50.66 ms |
| Eye x/y/z spread (SD) | 22.49 / 17.57 / 20.31 mm | 62.31 / 44.62 / 121.43 mm |

Generate the numbers with `python scripts/summarize_results.py Results/still.csv` and the same command for `Results/move.csv`. The relatively still trial includes any real participant movement, so its standard deviation is **not** a sensor-only error estimate. Capture and pose time excludes camera exposure and display scanout; it is **not** end-to-end response latency. `live.png` shows the application on the selected laptop display during the steadier trial.

For a geometry control, move a synthetic eye from x = -0.10 m to +0.10 m at z = 0.60 m with a 0.60 × 0.40 m test screen. The off-axis frustum projects a point 0.52 m behind the screen through a 92.86 mm screen displacement and a point 2.40 m behind it through 160.00 mm. This deterministic result is checked by `test_deeper_object_moves_more_across_screen_for_same_eye_shift`.

`environment.txt` lists the installed versions used in this trial. The included
`Demo.mp4` is a 2:07 screen recording covering the launcher, auto-calibration,
live tracking with the preview panel, and mouse fallback. It captures the
rendered display (including the app's preview panel), not a separate raw camera
feed.
