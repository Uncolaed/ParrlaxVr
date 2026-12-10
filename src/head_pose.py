"""Approximate eye position and 6DoF head pose from MediaPipe landmarks."""

from dataclasses import dataclass

import cv2
import numpy as np

# Nominal face geometry in meters, x right, y down, z into face.
# shortcut: generic facial dimensions make absolute depth approximate; calibrate the camera for precise scale.
LANDMARK_IDS = (1, 152, 33, 263, 61, 291)
FACE_POINTS = np.array([(0, 0, 0), (0, .063, .005),
                        (-.043, -.032, .018), (.043, -.032, .018),
                        (-.031, .030, .012), (.031, .030, .012)], dtype=np.float64)
EYE_MIDPOINT = np.array([[0.0], [-.032], [.018]], dtype=np.float64)


@dataclass(frozen=True)
class Pose:
    eye_camera_m: tuple[float, float, float]
    yaw_deg: float
    pitch_deg: float
    roll_deg: float
    reprojection_error_px: float
    eye_px: tuple[float, float] = (0.0, 0.0)
    axes_px: tuple[tuple[float, float], ...] = ()


def estimate_pose(landmarks, width: int, height: int, focal_px: float | None = None) -> Pose | None:
    if width <= 0 or height <= 0:
        raise ValueError("Invalid camera image size")
    if focal_px is not None and (not np.isfinite(focal_px) or focal_px <= 0):
        raise ValueError("camera_focal_px must be positive and finite")
    if len(landmarks) <= max(LANDMARK_IDS):
        return None
    points = np.array([(landmarks[i].x * width, landmarks[i].y * height)
                       for i in LANDMARK_IDS], dtype=np.float64)
    if not np.isfinite(points).all():
        return None
    focal = float(width) if focal_px is None else focal_px  # Approximate until camera is calibrated.
    camera = np.array([[focal, 0, width / 2], [0, focal, height / 2], [0, 0, 1]],
                      dtype=np.float64)
    best = None
    best_error = np.inf
    flags = [getattr(cv2, "SOLVEPNP_SQPNP", None), cv2.SOLVEPNP_EPNP,
             cv2.SOLVEPNP_ITERATIVE]
    for flag in flags:
        if flag is None:
            continue
        try:
            success, rvec, tvec = cv2.solvePnP(FACE_POINTS, points, camera, None,
                                               flags=flag)
        except cv2.error:
            continue
        if not success or not np.isfinite(tvec).all():
            continue
        candidates = [(rvec, tvec)]
        try:
            refined, refined_rvec, refined_tvec = cv2.solvePnP(
                FACE_POINTS, points, camera, None, rvec, tvec,
                useExtrinsicGuess=True, flags=cv2.SOLVEPNP_ITERATIVE)
            if refined and np.isfinite(refined_tvec).all():
                candidates.append((refined_rvec, refined_tvec))
        except cv2.error:
            pass
        for candidate_rvec, candidate_tvec in candidates:
            try:
                projected, _ = cv2.projectPoints(FACE_POINTS, candidate_rvec,
                                                 candidate_tvec, camera, None)
                error = float(np.mean(np.linalg.norm(
                    projected.reshape(-1, 2) - points, axis=1)))
            except cv2.error:
                continue
            if np.isfinite(error) and error < best_error:
                best = (candidate_rvec, candidate_tvec, error)
                best_error = error
    if best is None:
        return None
    rvec, tvec, error = best
    if tvec[2, 0] <= .15 or error > 25:
        return None
    rotation, _ = cv2.Rodrigues(rvec)
    eye = rotation @ EYE_MIDPOINT + tvec
    if not np.isfinite(eye).all() or eye[2, 0] <= 0:
        return None
    eye_px = (float(focal * eye[0, 0] / eye[2, 0] + width / 2),
              float(focal * eye[1, 0] / eye[2, 0] + height / 2))
    axes = np.array([(0, 0, 0), (.05, 0, 0), (0, .05, 0), (0, 0, .05)],
                    dtype=np.float64)
    try:
        projected_axes, _ = cv2.projectPoints(axes, rvec, tvec, camera, None)
        axes_px = tuple(tuple(float(value) for value in point)
                        for point in projected_axes.reshape(-1, 2))
    except cv2.error:
        axes_px = ()
    # Euler angles for diagnostics; perspective uses the eye translation only.
    yaw = np.degrees(np.arctan2(rotation[0, 2], rotation[2, 2]))
    pitch = np.degrees(np.arctan2(-rotation[1, 2], np.hypot(rotation[0, 2], rotation[2, 2])))
    roll = np.degrees(np.arctan2(rotation[1, 0], rotation[0, 0]))
    return Pose(tuple(float(v) for v in eye[:, 0]), float(yaw), float(pitch),
                float(roll), error, eye_px, axes_px)
