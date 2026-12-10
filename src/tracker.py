"""OpenCV webcam and MediaPipe Tasks Face Landmarker in VIDEO mode."""

import threading
import time
from dataclasses import dataclass

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from .head_pose import Pose, estimate_pose


@dataclass(frozen=True)
class TrackResult:
    pose: Pose | None
    frame: np.ndarray | None
    landmarks: tuple[tuple[float, float], ...] | None
    capture_pose_ms: float
    index: int
    captured_at: float


class FaceTracker:
    """Synchronous capture -> landmark -> pose pipeline."""

    def __init__(self, model_path: str, camera_index: int | None = None, focal_px=None):
        self.capture = None
        for index in range(4) if camera_index is None else (camera_index,):
            candidate = cv2.VideoCapture(index)
            if candidate.isOpened() and candidate.read()[0]:
                self.capture = candidate
                self.camera_index = index
                break
            candidate.release()
        if self.capture is None:
            raise RuntimeError("Cannot open a working webcam")
        options = vision.FaceLandmarkerOptions(
            base_options=python.BaseOptions(model_asset_path=model_path),
            running_mode=vision.RunningMode.VIDEO, num_faces=1)
        try:
            self.landmarker = vision.FaceLandmarker.create_from_options(options)
        except Exception:
            self.capture.release()
            raise
        self.focal_px = focal_px
        self.last_timestamp_ms = -1
        self.frame_index = 0

    def read(self) -> TrackResult | None:
        started = time.monotonic()
        ok, frame = self.capture.read()
        if not ok:
            return None
        height, width = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        timestamp = max(int(time.monotonic() * 1000), self.last_timestamp_ms + 1)
        self.last_timestamp_ms = timestamp
        result = self.landmarker.detect_for_video(image, timestamp)
        self.frame_index += 1
        elapsed_ms = (time.monotonic() - started) * 1000
        captured_at = time.monotonic()
        if not result.face_landmarks:
            return TrackResult(None, frame, None, elapsed_ms, self.frame_index,
                               captured_at)
        face = result.face_landmarks[0]
        landmarks = tuple((float(point.x), float(point.y)) for point in face)
        pose = estimate_pose(face, width, height, self.focal_px)
        return TrackResult(pose, frame, landmarks, elapsed_ms, self.frame_index,
                           captured_at)

    def close(self):
        self.landmarker.close()
        self.capture.release()


class ThreadedFaceTracker:
    """Run capture and inference off the render thread, publishing the latest pose."""

    def __init__(self, *args, **kwargs):
        self._args = args
        self._kwargs = kwargs
        self._inner: FaceTracker | None = None
        self._latest: TrackResult | None = None
        self._error: Exception | None = None
        self._lock = threading.Lock()
        self._ready = threading.Event()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=self._args,
                                        kwargs=self._kwargs, daemon=True,
                                        name="parallax-tracker")

    def start(self) -> "ThreadedFaceTracker":
        self._thread.start()
        return self

    def wait_ready(self, timeout: float = 8.0) -> None:
        if not self._ready.wait(timeout):
            raise RuntimeError("Webcam/model did not start in time")
        if self._error is not None:
            raise RuntimeError(str(self._error)) from self._error

    @property
    def error(self) -> Exception | None:
        return self._error

    @property
    def camera_index(self):
        return self._inner.camera_index if self._inner is not None else None

    def read(self) -> TrackResult | None:
        with self._lock:
            return self._latest

    def _run(self, *args, **kwargs):
        try:
            self._inner = FaceTracker(*args, **kwargs)
        except Exception as exc:
            self._error = exc
            self._ready.set()
            return
        self._ready.set()
        try:
            while not self._stop.is_set():
                result = self._inner.read()
                if result is None:
                    time.sleep(.05)
                    continue
                with self._lock:
                    self._latest = result
        except Exception as exc:
            self._error = exc
        finally:
            self._inner.close()

    def close(self):
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=3.0)
