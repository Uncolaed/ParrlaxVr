"""Run a virtual window; M switches between webcam and mouse simulation."""

import argparse
import csv
import json
import math
import time
from collections import deque
from pathlib import Path

import pygame

from src import launcher
from src.autocalibrate import AutoCalibrator
from src.calibration import Calibration
from src.display_geometry import detect_monitors
from src.filters import EyeFilter
from src.preview import annotate
from src.projection import Eye
from src.renderer import Renderer

ROOT = Path(__file__).resolve().parent
LOCAL_CONFIG = ROOT / "config.local.json"
ENVIRONMENT_DIR = ROOT / "Assets" / "environment" / "kaykit"
RECORD_FIELDS = ("elapsed_s", "mode", "detected", "valid", "eye_x_m", "eye_y_m",
                 "eye_z_m", "capture_pose_ms", "frame_ms")


def load_config(path):
    data = json.loads(path.read_text())
    data.setdefault("window_px", None)
    data.setdefault("display_index", 0)
    data.setdefault("camera_index", None)
    data.setdefault("camera_focal_px", None)
    data.setdefault("auto_calibrate", True)
    data.setdefault("show_preview", True)
    data.setdefault("fullscreen", None)
    if path == ROOT / "config.json" and LOCAL_CONFIG.exists():
        local = json.loads(LOCAL_CONFIG.read_text())
        data["calibration"].update(local.get("calibration", {}))
        data["display_index"] = local.get("display_index", data["display_index"])
    size = data["window_px"]
    if size is not None and (len(size) != 2 or any(not isinstance(v, int) or v <= 0 for v in size)):
        raise ValueError("window_px must be null or two positive integers")
    if data["camera_index"] is not None and (not isinstance(data["camera_index"], int)
                                              or data["camera_index"] < 0):
        raise ValueError("camera_index must be null or a nonnegative integer")
    focal = data.get("camera_focal_px")
    if focal is not None and (not isinstance(focal, (int, float))
                              or not math.isfinite(focal) or focal <= 0):
        raise ValueError("camera_focal_px must be null or positive and finite")
    if not isinstance(data["display_index"], int) or data["display_index"] < 0:
        raise ValueError("display_index must be a nonnegative integer")
    for key in ("auto_calibrate", "show_preview"):
        if not isinstance(data[key], bool):
            raise ValueError(f"{key} must be true or false")
    if data["fullscreen"] not in (None, True, False):
        raise ValueError("fullscreen must be null, true, or false")
    calibration = Calibration(**data["calibration"])
    values = vars(calibration).values()
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values):
        raise ValueError("Calibration values must be finite numbers")
    if min(calibration.screen_width_m, calibration.screen_height_m) <= 0:
        raise ValueError("Screen size must be positive")
    if calibration.nominal_eye_distance_m <= .2:
        raise ValueError("Viewing distance must exceed 0.2 m")
    return data, calibration


def guide_calibration(calibration, display_index):
    pygame.display.init()
    try:
        displays = pygame.display.get_desktop_sizes()
    finally:
        pygame.display.quit()
    print("Available displays:", ", ".join(f"{i}: {w}x{h}" for i, (w, h) in enumerate(displays)))
    raw = input(f"display_index [{display_index}]: ").strip()
    display_index = int(raw) if raw else display_index
    if display_index not in range(len(displays)):
        raise ValueError("Invalid display_index")
    print("Measure the visible display area and webcam lens from the screen center, in meters.")
    print("Camera x: right positive; y: up positive; z: toward you positive.")
    names = ("screen_width_m", "screen_height_m", "camera_x_m", "camera_y_m",
             "camera_z_m", "nominal_eye_distance_m")
    values = {}
    for name in names:
        previous = getattr(calibration, name)
        raw = input(f"{name} [{previous}]: ").strip()
        value = float(raw) if raw else previous
        if (not math.isfinite(value) or
                (name in ("screen_width_m", "screen_height_m") and value <= 0) or
                (name == "nominal_eye_distance_m" and value <= .2)):
            raise ValueError(f"Invalid {name}")
        values[name] = value
    temporary = LOCAL_CONFIG.with_suffix(".tmp")
    temporary.write_text(json.dumps({"display_index": display_index,
                                     "calibration": values}, indent=2) + "\n")
    temporary.replace(LOCAL_CONFIG)
    print(f"Saved {LOCAL_CONFIG}. Auto-calibration uses these only as a fallback.")


def mouse_eye(calibration, window_size, screen_width_m=None, screen_height_m=None,
              origin=None):
    x, y = pygame.mouse.get_pos()
    width, height = window_size
    width_m = screen_width_m or calibration.screen_width_m
    height_m = screen_height_m or calibration.screen_height_m
    origin_x, origin_y = origin if origin is not None else (width / 2, height / 2)
    return Eye(((x - origin_x) / width) * width_m * 1.2,
               ((y - origin_y) / height) * height_m * 1.2,
               calibration.nominal_eye_distance_m)


def desktop_sizes():
    pygame.display.init()
    return pygame.display.get_desktop_sizes()


def resolve_launch(args, data):
    monitors = detect_monitors(desktop_sizes())
    if not monitors:
        raise RuntimeError("No displays were reported by the OS")
    if args.no_launch:
        index = args.display if args.display is not None else data["display_index"]
        if index not in range(len(monitors)):
            index = 0
        if args.fullscreen:
            fullscreen = True
        elif args.windowed:
            fullscreen = False
        else:
            fullscreen = bool(data.get("fullscreen"))
        preview = args.preview if args.preview is not None else data["show_preview"]
        return launcher.LaunchChoice(monitors[index], fullscreen, preview, args.mouse)
    initial_fullscreen = (True if args.fullscreen else
                          False if args.windowed else bool(data.get("fullscreen")))
    initial_preview = (args.preview if args.preview is not None
                       else data["show_preview"])
    initial_display = (args.display if args.display is not None
                       else data["display_index"])
    return launcher.choose(monitors, display_index=initial_display,
                           fullscreen=initial_fullscreen, preview=initial_preview,
                           mouse=args.mouse)


def open_tracker(data, mouse):
    if mouse:
        return None
    model = ROOT / "models" / "face_landmarker.task"
    if not model.exists():
        print("Model missing. Run python scripts/download_models.py; using mouse mode.")
        return None
    try:
        from src.tracker import ThreadedFaceTracker
        tracker = ThreadedFaceTracker(str(model), data["camera_index"],
                                      data.get("camera_focal_px")).start()
        try:
            tracker.wait_ready()
        except Exception:
            tracker.close()
            raise
        return tracker
    except Exception as exc:
        print(f"Webcam/model unavailable ({exc}); using mouse mode.")
        return None


def attach_environment(renderer):
    scene = ENVIRONMENT_DIR / "scene.json"
    if not scene.exists():
        print("Environment assets missing; using the procedural scene.")
        return
    try:
        from src.environment import Environment
        renderer.environment = Environment(ENVIRONMENT_DIR, scene)
        print(f"Environment: KayKit Furniture Bits (CC0), "
              f"{len(renderer.environment.objects)} props")
    except Exception as exc:
        print(f"Environment unavailable ({exc}); using the procedural scene.")


def run(argv=None):
    parser = argparse.ArgumentParser(description="Head tracked virtual window")
    parser.add_argument("--mouse", action="store_true", help="Run without webcam or model")
    parser.add_argument("--config", type=Path, default=ROOT / "config.json")
    parser.add_argument("--calibrate", action="store_true",
                        help="Advanced: enter physical measurements manually")
    parser.add_argument("--record", type=Path, help="Write frame measurements to CSV")
    parser.add_argument("--display", type=int, help="Preselect a PyGame display index")
    parser.add_argument("--fullscreen", action="store_true", help="Preselect fullscreen")
    parser.add_argument("--windowed", action="store_true", help="Preselect windowed")
    parser.add_argument("--preview", action=argparse.BooleanOptionalAction, default=None,
                        help="Preselect the face preview panel")
    parser.add_argument("--no-launch", action="store_true",
                        help="Skip the start screen and use config/CLI values")
    args = parser.parse_args(argv)

    data, calibration = load_config(args.config)
    if args.calibrate:
        guide_calibration(calibration, data["display_index"])
        return

    try:
        choice = resolve_launch(args, data)
    except (pygame.error, RuntimeError) as exc:
        print(f"Cannot start the graphical environment: {exc}")
        return
    if choice is None:
        return
    mouse = choice.mouse
    try:
        renderer = Renderer(choice.monitor, fullscreen=choice.fullscreen,
                            window_px=data["window_px"])
    except Exception as exc:
        print(f"Cannot open the virtual window: {exc}")
        return
    pygame.mouse.set_pos((renderer.size[0] // 2, renderer.size[1] // 2))
    attach_environment(renderer)
    tracker = open_tracker(data, mouse)
    if tracker is None:
        mouse = True

    preview_on = choice.preview
    print(f"Monitor: {choice.monitor.label()}")
    print(f"Window: {renderer.size[0]}x{renderer.size[1]} "
          f"({'fullscreen' if choice.fullscreen else 'windowed'}), "
          f"virtual screen {renderer.width_m * 1000:.0f}x"
          f"{renderer.height_m * 1000:.0f} mm")
    print("Controls: M mouse/webcam, V preview, R recalibrate, C recenter, "
          "Up farther / Down closer in mouse mode, Esc quit")

    clock = pygame.time.Clock()
    filtered = EyeFilter()
    last_valid = Eye(0, 0, calibration.nominal_eye_distance_m)
    current_camera_eye = None
    last_detected_at = -math.inf
    mouse_z = calibration.nominal_eye_distance_m
    mouse_origin = None
    started = time.monotonic()
    auto = (AutoCalibrator(started) if (not mouse and data["auto_calibrate"])
            else None)
    calibrated = auto is None
    auto_message = "Keep your face in view"
    if auto is not None:
        toast = ("Auto-calibration ready: hold still for a moment.",
                 time.monotonic() + 3.0)
    else:
        toast = ("Mouse mode: move the pointer to explore.",
                 time.monotonic() + 3.0)
    toast_color = None
    last_index = -1
    last_frame_time = None
    tracker_hz = 0.0
    last_rgb = None
    preview_dirty = True
    trail = deque(maxlen=120)
    recording = None
    writer = None
    last_error_report = 0.0
    try:
        if args.record:
            args.record.parent.mkdir(parents=True, exist_ok=True)
            recording = args.record.open("w", newline="")
            writer = csv.DictWriter(recording, fieldnames=RECORD_FIELDS)
            writer.writeheader()
        while True:
            frame_start = time.monotonic()
            detected = valid = False
            capture_pose_ms = 0.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN
                                                 and event.key == pygame.K_ESCAPE):
                    return
                if renderer.handle_event(event):
                    preview_dirty = True
                    mouse_origin = None
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_v:
                        preview_on = not preview_on
                        preview_dirty = True
                    elif event.key == pygame.K_m and tracker is not None:
                        mouse = not mouse
                        filtered = EyeFilter()
                        last_valid = Eye(0, 0, calibration.nominal_eye_distance_m)
                        mouse_origin = None
                        if not mouse:
                            auto = AutoCalibrator(time.monotonic())
                            auto_message = "Keep your face in view"
                            calibrated = False
                        else:
                            auto = None
                    elif (event.key == pygame.K_c and current_camera_eye is not None
                          and time.monotonic() - last_detected_at < .5):
                        calibration.center_on(current_camera_eye)
                        filtered = EyeFilter()
                        last_valid = calibration.from_camera(current_camera_eye)
                        auto = None
                        calibrated = True
                        toast = ("Recenter complete.", time.monotonic() + 2.0)
                        toast_color = None
                    elif event.key == pygame.K_r and tracker is not None and not mouse:
                        auto = AutoCalibrator(time.monotonic())
                        auto_message = "Keep your face in view"
                        last_valid = Eye(0, 0, calibration.nominal_eye_distance_m)
                        calibrated = False
                    elif event.key in (pygame.K_UP, pygame.K_DOWN):
                        mouse_z = max(.25, min(1.5, mouse_z + (
                            .03 if event.key == pygame.K_UP else -.03)))

            now = time.monotonic()
            if tracker is not None and tracker.error is not None:
                if now - last_error_report > 2:
                    print(f"Webcam tracking stopped ({tracker.error}); using mouse mode.")
                    last_error_report = now
                tracker.close()
                tracker = None
                mouse = True
                auto = None
                calibrated = True

            result = tracker.read() if (tracker is not None and not mouse) else None
            new_frame = result is not None and result.index != last_index
            raw_valid = False
            status = "MOUSE MODE"
            detail = None
            if result is not None:
                capture_pose_ms = result.capture_pose_ms
                detected = (result.pose is not None
                            and now - result.captured_at < .7)
                if new_frame:
                    last_index = result.index
                    if last_frame_time is not None:
                        interval = max(1e-3, result.captured_at - last_frame_time)
                        rate = 1.0 / interval
                        tracker_hz = rate if tracker_hz == 0 else .85 * tracker_hz + .15 * rate
                    last_frame_time = result.captured_at

            if mouse:
                if mouse_origin is None:
                    mouse_origin = pygame.mouse.get_pos()
                pointer = mouse_eye(calibration, renderer.size,
                                    renderer.width_m, renderer.height_m,
                                    mouse_origin)
                eye = Eye(pointer.x, pointer.y, mouse_z)
                status = "MOUSE MODE"
            else:
                eye = last_valid
                if result is not None and new_frame:
                    if result.pose is not None:
                        mapped = calibration.from_camera(result.pose.eye_camera_m)
                        if (all(map(math.isfinite, (mapped.x, mapped.y, mapped.z)))
                                and .2 < mapped.z < 2 and abs(mapped.x) < .7
                                and abs(mapped.y) < .6):
                            raw_valid = True
                            valid = True
                            current_camera_eye = result.pose.eye_camera_m
                            last_detected_at = now
                            if auto is None and not calibrated and data["auto_calibrate"]:
                                auto = AutoCalibrator(now)
                                auto_message = "Keep your face in view"
                            if auto is not None:
                                auto.add(mapped, now)
                            else:
                                last_valid = filtered(mapped, now)
                                eye = last_valid
                    status = "TRACKING" if raw_valid else "FACE LOST"
                    if result.pose is None:
                        status = "FACE LOST"
                elif result is None or now - result.captured_at > 1.0:
                    status = "WAITING FOR CAMERA"
                elif result.pose is None:
                    status = "FACE LOST"
                else:
                    status = "HOLDING LAST VIEW"

                if result is not None and result.pose is not None:
                    detail = (f"yaw {result.pose.yaw_deg:+.1f}  pitch "
                              f"{result.pose.pitch_deg:+.1f}  roll "
                              f"{result.pose.roll_deg:+.1f}  ·  reproj "
                              f"{result.pose.reprojection_error_px:.1f} px  ·  "
                              f"track {tracker_hz:.0f} Hz")

                if auto is not None:
                    auto.tick(now)
                    eye = Eye(0, 0, calibration.nominal_eye_distance_m)
                    if auto.done:
                        if auto.apply(calibration):
                            filtered = EyeFilter()
                            last_valid = Eye(0, 0, calibration.nominal_eye_distance_m)
                            eye = last_valid
                            calibrated = True
                            toast = (f"Calibrated at {calibration.nominal_eye_distance_m:.2f} m.",
                                     now + 2.5)
                            toast_color = None
                        else:
                            toast = ("Auto-calibration paused; will retry when a face is visible.",
                                     now + 3.0)
                            toast_color = launcher.ORANGE
                        auto = None
                    else:
                        samples = len(auto.samples)
                        if samples >= auto.min_samples:
                            auto_message = "Hold still  ·  keeping the view stable"
                        else:
                            auto_message = ("Keep your face in view  ·  "
                                            f"{samples}/{auto.min_samples} samples")

            trail.append(eye)

            if not mouse and result is not None and new_frame:
                lines = []
                if result.pose is not None:
                    lines = [
                        f"eye   {eye.x * 1000:+.0f}  {eye.y * 1000:+.0f}  "
                        f"{eye.z * 1000:.0f} mm",
                        f"yaw {result.pose.yaw_deg:+.1f}  pitch "
                        f"{result.pose.pitch_deg:+.1f}  roll {result.pose.roll_deg:+.1f} deg",
                        f"reproj {result.pose.reprojection_error_px:.1f} px   "
                        f"pose {result.capture_pose_ms:.0f} ms",
                        f"tracker {tracker_hz:.0f} Hz   render {clock.get_fps():.0f} FPS",
                        f"{choice.monitor.name}   {choice.monitor.width_mm:.0f}x"
                        f"{choice.monitor.height_mm:.0f} mm",
                    ]
                else:
                    lines = [f"pose {result.capture_pose_ms:.0f} ms",
                             f"tracker {tracker_hz:.0f} Hz   render "
                             f"{clock.get_fps():.0f} FPS",
                             f"{choice.monitor.name}   {choice.monitor.width_mm:.0f}x"
                             f"{choice.monitor.height_mm:.0f} mm"]
                last_rgb = annotate(result.frame, result.landmarks, result.pose,
                                    lines, status, raw_valid)
                preview_dirty = True

            renderer.draw_scene(eye, calibration.nominal_eye_distance_m)
            renderer.begin_2d()
            if preview_on:
                if not mouse and last_rgb is not None:
                    renderer.draw_preview(last_rgb if preview_dirty else None)
                    preview_dirty = False
                else:
                    renderer.draw_preview_placeholder(
                        "MOUSE MODE",
                        "move pointer  ·  Up farther / Down closer")
            renderer.draw_radar(eye, calibration.nominal_eye_distance_m, trail)
            if auto is not None:
                renderer.draw_calibration(auto.progress(now), auto_message)
            if toast[1] > now:
                renderer.draw_toast(toast[0], toast_color)
            renderer.draw_status("mouse" if mouse else "webcam",
                                 clock.get_fps(), eye, detail)
            if now - started < 8:
                renderer.draw_hint("M mode  ·  V preview  ·  R recalibrate  ·  "
                                   "C recenter  ·  Up farther / Down closer  ·  Esc quit")
            renderer.end_2d()
            renderer.present()

            pygame.display.set_caption(
                f"ParallaxVR | {'mouse' if mouse else 'webcam'} | eye: "
                f"{eye.x:+.2f}, {eye.y:+.2f}, {eye.z:.2f} m | "
                f"{clock.get_fps():.0f} FPS")
            if writer is not None:
                writer.writerow(dict(
                    elapsed_s=round(time.monotonic() - started, 4),
                    mode="mouse" if mouse else "webcam",
                    detected=int(detected), valid=int(valid),
                    eye_x_m=eye.x, eye_y_m=eye.y, eye_z_m=eye.z,
                    capture_pose_ms=round(capture_pose_ms, 3),
                    frame_ms=round((time.monotonic() - frame_start) * 1000, 3)))
            clock.tick(60)
    finally:
        if recording:
            recording.close()
        if tracker is not None:
            tracker.close()
        renderer.close()


if __name__ == "__main__":
    run()
