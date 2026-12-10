import cv2
import numpy as np
import pytest

from src.head_pose import FACE_POINTS, LANDMARK_IDS, estimate_pose


def test_synthetic_landmarks_recover_approximate_eye_position():
    width, height = 640, 480
    camera = np.array([[640, 0, 320], [0, 640, 240], [0, 0, 1]], dtype=float)
    rvec = np.zeros((3, 1))
    tvec = np.array([[.02], [.01], [.6]])
    pixels, _ = cv2.projectPoints(FACE_POINTS, rvec, tvec, camera, None)
    landmarks = [None] * (max(LANDMARK_IDS) + 1)
    for index, (x, y) in zip(LANDMARK_IDS, pixels.reshape(-1, 2)):
        landmarks[index] = type('Point', (), {'x': x / width, 'y': y / height})()
    pose = estimate_pose(landmarks, width, height, 640)
    assert pose is not None
    assert pose.eye_camera_m == pytest.approx((.02, -.022, .618), abs=.002)
    assert pose.reprojection_error_px < .01


def test_invalid_focal_length_is_rejected():
    with pytest.raises(ValueError):
        estimate_pose([], 640, 480, -1)


def test_realistic_six_point_layout_does_not_collapse():
    """Regression: iterative PnP returned a degenerate pose for this layout."""
    width, height = 640, 480
    pixels = [(399, 329), (402, 415), (335, 272), (454, 268), (370, 363),
              (430, 360)]
    landmarks = [None] * (max(LANDMARK_IDS) + 1)
    for index, (x, y) in zip(LANDMARK_IDS, pixels):
        landmarks[index] = type('Point', (), {'x': x / width, 'y': y / height})()
    pose = estimate_pose(landmarks, width, height, 640)
    assert pose is not None
    assert pose.reprojection_error_px < 25
    assert .2 < pose.eye_camera_m[2] < 1.2
