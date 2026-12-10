# Architecture and coordinate frames

`main.py` owns the loop, the start screen hand-off, auto-calibration state, and
optional CSV recording. `launcher.py` draws a resolution-independent setup
screen (monitor, fullscreen/windowed, preview, webcam/mouse). `display_geometry.py`
detects monitors from EDID (Linux sysfs), refines the physical dimensions with
the pixel aspect ratio, and reads compositor origin/scale from Hyprland so
fullscreen lands on the selected display. The app opens on the selected display;
windowed mode uses the actual viewport size and treats the window as the virtual
screen.

`tracker.py` runs capture, MediaPipe Face Landmarker in VIDEO mode, and
`solvePnP` on a worker thread, publishing the latest `TrackResult` (pose, raw
frame, landmarks, timings) under a lock. `head_pose.py` uses nominal metric face
geometry, a camera matrix with known or estimated focal length, and a
reprojection-error gate. It tries SQPnP/EPnP and iterative refinement, keeping
the lowest-error solution because six near-coplanar face points can make plain
iterative PnP collapse. The output contains approximate eye position in OpenCV
camera coordinates, yaw/pitch/roll diagnostics, projected eye pixel, and pose
axis pixels.

`calibration.py` maps camera x-right/y-down/z-forward to screen
x-right/y-up/z-toward-viewer. `autocalibrate.py` collects the first stable
window of valid poses, rejects outliers, and sets the neutral x/y and nominal
distance. Because the neutral offset absorbs a constant camera offset, only eye
deltas drive the projection and the lens position does not need measuring.
`C` and `R` replace the automatic neutral. `filters.py` smooths x/y/z with a One
Euro filter.

`projection.py` calculates the asymmetric frustum from validated eye position
and physical screen dimensions. `renderer.py` mirrors the measured eye depth
around the nominal distance before projecting, deliberately reversing the depth
response so approaching the screen brings the scene closer; the HUD and CSV
still show the measured distance. `renderer.py` translates a fixed procedural
scene by negative eye position and draws a 2D HUD in an orthographic pass:
the annotated camera preview (`preview.py`), the top-down eye radar, the
calibration overlay, and status text (`hud.py`). When the vendored KayKit room
is present, `environment.py` replaces the procedural scene with a furnished
room: `obj_loader.py` parses OBJ/MTL, static meshes are compiled into OpenGL
display lists, and `Assets/environment/kaykit/scene.json` controls placement,
scale, rotation, lighting, and the window. Missing assets fall back to
`scenes.py`. Missing detections hold the last valid viewpoint.

The render loop never blocks on inference: poses update at roughly 15–25 Hz
while the scene renders at 60 FPS. The preview is re-annotated only when a new
camera frame arrives. If profiling shows the worker is still a bottleneck, the
next step is reducing capture resolution or inference frequency, not adding a
second model or engine.

## Known limits

- Generic facial geometry and default focal length make metric depth
  approximate. A calibrated lens and individual face model would improve it.
- Auto-calibration treats the first stable pose as screen centre. If you move
  during the sample window, it waits for stability; at the timeout it accepts
  the median, so an unusual stance can shift the origin.
- The demo assumes one viewer and one face. Windowed parallax assumes the window
  stays centered on the panel; fullscreen is exact.
- EDID can be absent or wrong on VMs/docks. The app falls back to a 24-inch
  assumption and labels the size as estimated.
- Wayland compositor scaling and tiling vary. Hyprland origin/scale detection is
  used when available; other compositors fall back to SDL display indexes and
  physical sizes derived from the viewport.
- Pygame uses a compatibility OpenGL context with immediate-mode drawing. It
  favors a quick demonstrable baseline over rendering sophistication.
- No claims about tracking accuracy, latency, or performance should be made
  until the target webcam and display have been tested.
