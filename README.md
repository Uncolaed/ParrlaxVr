# ParallaxVR

A webcam-tracked **motion-parallax virtual window**. Move your head and the
scene behind the screen moves with you, with objects at different depths
shifting by different amounts. No headset, no manual screen measurements, and
no model training.

![ParallaxVR room](docs/images/room.png)

## Demo

[![Watch the ParallaxVR demo](docs/images/demo-thumbnail.png)](Demo.mp4)

**[▶ Watch the full demo (2:07)](Demo.mp4)** — start screen, auto-calibration,
live head tracking with the face preview, depth-dependent parallax, tracking
loss, and mouse fallback.

The project runs on Python 3.11 with MediaPipe Face Landmarker, OpenCV
`solvePnP`, Pygame/OpenGL, and a vendored CC0 low-poly room.

## What it does

- Tracks one face with a webcam and estimates a six-degree head pose.
- Auto-calibrates the neutral eye position and viewing distance in about 1.5 s.
- Renders a fixed 3D room through an off-axis frustum from the tracked eye.
- Shows a live face preview with landmarks, pose axes, eye position, and a
  top-down radar so tracking failures are visible immediately.
- Runs capture and inference on a worker thread, keeping rendering at ~60 FPS.
- Falls back to mouse mode with no webcam or model.
- Uses a furnished low-poly room (KayKit Furniture Bits, CC0) instead of
  placeholder boxes.

## Requirements

- Python **3.11** (or `uv`, which can install it).
- A graphical desktop session with OpenGL and a webcam for live tracking.
- Internet access during setup, to download the MediaPipe model.

On Linux, install the usual SDL/OpenGL runtime packages if they are missing
(package names vary by distribution):

```sh
# Debian/Ubuntu example
sudo apt install libsdl2-2.0-0 libgl1-mesa-dri libglu1-mesa
```

## Step-by-step setup

### 1. Get the project

```sh
git clone https://github.com/Uncolaed/ParrlaxVr.git
cd ParrlaxVr
```

### 2. Create the environment and download the model

**Linux/macOS**

```sh
sh setup.sh
```

**Windows**

```bat
setup.bat
```

This creates `.venv`, installs the runtime dependencies, and downloads
`models/face_landmarker.task`. The model is excluded from Git; the setup script
can fetch it again if needed.

### 3. Run

**Linux/macOS**

```sh
.venv/bin/python main.py
```

**Windows**

```bat
.venv\Scripts\python.exe main.py
```

### 4. Choose your setup

The launcher always appears first:

1. Pick the **display** you want to use.
2. Pick **Windowed** or **Fullscreen**. Fullscreen is recommended because the
   window is the virtual screen.
3. Leave **Face preview** on unless you want the maximum scene area.
4. Choose **Webcam** (or **Mouse** if you have no camera).
5. Select **START**.

### 5. Let it calibrate

Hold roughly still while the overlay says:

```text
HOLD STILL · AUTO-CALIBRATING
```

The first stable ~1.5 s becomes the neutral position. If you move too much or
are out of view, it waits and retries. You can restart calibration with `R` or
recenter instantly with `C`.

### 6. Verify tracking

Move left/right and forward/back. Objects at different depths should shift by
different amounts, and the preview should show:

- faint landmarks and the six highlighted `solvePnP` points,
- the eye marker and projected pose axes,
- eye position, yaw/pitch/roll, reprojection error, tracker rate, and FPS.

If the preview says **FACE LOST**, the scene holds the last valid viewpoint
instead of jumping.

### 7. Mouse fallback

No webcam, or just testing the projection:

```sh
.venv/bin/python main.py --no-launch --mouse
```

`--no-launch` skips the start screen and uses the configured display. This is
also useful for scripted recordings.

## Controls

| Key | Action |
| --- | --- |
| `M` | Toggle mouse/webcam when a camera is available |
| `V` | Toggle the face/pose preview and radar |
| `R` | Restart auto-calibration |
| `C` | Recenter on the latest valid face |
| `Up` | Move farther from the screen (mouse mode) |
| `Down` | Move closer to the screen (mouse mode) |
| `Esc` | Quit |

The status line shows mode, FPS, measured eye position, yaw/pitch/roll,
reprojection error, and tracker rate.

## How it works

```mermaid
flowchart LR
    subgraph Input
        C[Webcam] --> L[MediaPipe Face Landmarker]
        M[Mouse]
    end
    L --> P[solvePnP + reprojection gate]
    P --> F[One Euro filter]
    P --> V[Live face preview]
    E[EDID / Hyprland geometry] --> A[Auto-calibration]
    F --> A
    M --> A
    A --> Q[Virtual eye + depth response]
    Q --> R[Off-axis glFrustum]
    R --> S[OpenGL room + HUD]
    S --> O[Screen]
```

Startup path:

```mermaid
flowchart TD
    A[python main.py] --> B[Start screen]
    B --> C{Display · mode · preview · input}
    C --> D[Create OpenGL window]
    D --> E[Load KayKit room into display lists]
    E --> F[Start tracker worker]
    F --> G{Webcam available?}
    G -- yes --> H[Hold still: auto-calibrate]
    G -- no --> I[Mouse mode]
    H --> J[60 FPS render loop]
    I --> J
```

### Projection

The screen is the plane `z=0`; the viewer is `(ex, ey, ez)` with `ez>0`; the
scene is behind the screen at negative z. For near plane `n`, screen width `W`,
and height `H`, the asymmetric frustum bounds are:

```text
left   = (-W/2 - ex) * n/ez
right  = ( W/2 - ex) * n/ez
bottom = (-H/2 - ey) * n/ez
top    = ( H/2 - ey) * n/ez
```

`glFrustum` receives those bounds and the model-view matrix translates the
fixed scene by `-eye`.

### Deliberate depth response

The renderer mirrors the measured eye depth around the nominal distance before
projecting:

```text
z_rendered = max(0.40, 2 * nominal_distance - z_measured)
```

This makes the demo intuitive: **moving closer to the screen brings the scene
closer**, and moving away pushes it farther. The HUD, radar, and CSV keep the
measured eye distance. This is a deliberate non-physical depth response, not a
calibration error.

### Automatic calibration

- Monitor physical size comes from EDID on Linux (sysfs) and `screeninfo` on
  Windows/macOS. Rounded centimetre values are reconciled with the pixel aspect.
- Hyprland display origin/scale is read when available for correct fullscreen
  placement and HiDPI window sizing.
- The first stable eye samples set the neutral x/y and nominal z.
- A constant webcam lens offset cancels after neutralisation, so it does not
  need measuring.

The generic six-point face model still makes absolute metric depth approximate.
A calibrated camera focal length (`camera_focal_px`) and an individual face model
would improve absolute accuracy.

## The room environment

The scene is built from the **KayKit Furniture Bits** pack by Kay Lousberg
(CC0). The meshes, materials, shared 1024×1024 atlas, and license are vendored
under `Assets/environment/kaykit/`.

- `src/obj_loader.py` parses OBJ/MTL.
- `src/environment.py` compiles the static room and props into OpenGL display
  lists, adds lighting, fog, a sunlit window, and wall art.
- `Assets/environment/kaykit/scene.json` is the editable layout. Each object
  has `position`, `rotation_y`, `scale`, and an `anchor` (`floor` or `none`).
- If the environment is missing, the original procedural scene in
  `src/scenes.py` is used automatically.

Example:

```json
{
  "file": "armchair",
  "position": [-1.0, 0.0, -2.35],
  "rotation_y": 55,
  "scale": 0.5,
  "anchor": "floor"
}
```

See [Assets](Assets/README.md) and the pack
[license](Assets/environment/kaykit/LICENSE.txt).

## Evaluation

The repository includes recorded webcam trials in `Results/`. The numbers below
come from the earlier synchronous build; the current build runs capture and
inference on a worker thread and renders at ~60 FPS. Re-record trials before
quoting final latency or frame-time numbers.

| Measure | Relatively still | Deliberate movement |
| --- | ---: | ---: |
| Frames | 409 | 409 |
| Valid tracked frames | 94.9% | 77.8% |
| Median application frame time | 51.08 ms | 50.99 ms |
| 95th percentile frame time | 53.61 ms | 53.68 ms |
| Median capture + pose time | 50.71 ms | 50.66 ms |
| Eye x/y/z spread (SD) | 22.5 / 17.6 / 20.3 mm | 62.3 / 44.6 / 121.4 mm |

![Recorded frame time](docs/images/frame-time.svg)

![Valid tracked frames](docs/images/validity.svg)

![Eye jitter](docs/images/eye-jitter.svg)

The geometric control below is deterministic and comes from the projection
math, not from camera noise. A ±0.10 m eye shift at 0.60 m produces a larger
screen displacement for deeper objects:

![Depth-dependent parallax](docs/images/parallax.svg)

Regenerate the graphs after new trials:

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/make_plots.py
```

`capture_pose_ms` is internal processing time, **not** camera-to-display latency.
The still trial includes real participant movement, so its spread is not a
sensor-only error estimate. The current build's depth response is mirrored, as
described above.

## Project layout

```text
main.py                     entry point, main loop, recording, calibration state
src/
  launcher.py               start screen
  display_geometry.py       EDID / monitor origin / physical geometry
  tracker.py                webcam + MediaPipe + pose worker
  head_pose.py              six-point solvePnP and pose diagnostics
  calibration.py            camera-to-screen coordinate mapping
  autocalibrate.py          stable-sample neutral + nominal distance
  filters.py                One Euro filter
  projection.py             off-axis frustum + depth response
  renderer.py               OpenGL window, scene, resize, HUD pass
  environment.py            KayKit room, lights, display lists
  obj_loader.py             minimal OBJ/MTL loader
  preview.py                camera annotation + preview texture
  hud.py                    text, panels, radar, calibration overlay
  scenes.py                 procedural fallback scene
tests/                      unit and regression tests
Assets/environment/kaykit/  vendored CC0 room and scene.json
docs/                       architecture, references, images
Results/                    recorded trials and analysis
scripts/                    model download, result summary, plot generation
```

## Tests and code quality

```sh
.venv/bin/python -m pytest -q
uvx ruff check main.py src tests scripts
```

Current status: **38 tests pass** and Ruff reports no errors with the project
configuration in `ruff.toml`.

The tests cover projection geometry, calibration, auto-calibration, the PnP
layout regression, EDID parsing, window sizing, OBJ parsing, every vendored
mesh, preview annotation, tracker lifecycle, and result summarisation.

## Troubleshooting

**No launcher window appears**
The process may be on another workspace or monitor. Check your compositor's
window list. On a tiling compositor, make the launcher floating. As a quick
bypass, use `--no-launch --mouse`.

**Webcam/model unavailable**
Run `scripts/download_models.py`, check camera permissions, and make sure no
other application is holding the camera. The app falls back to mouse mode.

**Auto-calibration never finishes**
Stand in frame, face the camera, and hold still. Press `R` to retry, or `C` to
recenter manually once a face is detected.

**Fullscreen opens on the wrong display**
Hyprland is handled explicitly; other Wayland compositors may ignore SDL's
display request. Retry, or choose windowed mode and make the window floating.

**Window is a narrow tile**
A tiling compositor is resizing it. Toggle the window to floating. The renderer
scales the virtual screen to the real viewport either way.

**Linux OpenGL/display errors**
Run inside a graphical session, not SSH/headless, and install the SDL/OpenGL
runtime packages listed above.

**Depth feels reversed**
The current build deliberately mirrors depth: closer to the screen means the
scene gets closer. See `swapped_depth_eye` in `src/projection.py`.

## Assets, licenses, and credits

- Code and scene layout: MIT License, Copyright (c) 2026 Mazen Belal (222004168).
- Room: KayKit Furniture Bits by Kay Lousberg, **CC0**; credit appreciated.
- Face model: Google MediaPipe Face Landmarker; downloaded by setup and not
  redistributed.
- Libraries: MediaPipe, OpenCV, NumPy, Pygame, PyOpenGL, pytest. See
  [`docs/references.md`](docs/references.md).

## Report and demo

`Paper.pdf`/`Paper.docx` describe the final automatic-calibration, furnished,
threaded build. `Demo.mp4` is the included 2:07 screen recording of the working
system; the clickable preview is at the top of this README.
