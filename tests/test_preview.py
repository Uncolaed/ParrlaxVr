import numpy as np

from src.head_pose import Pose
from src.preview import annotate


def test_annotate_draws_landmarks_and_pose():
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    landmarks = [(.5, .5)] * 400
    pose = Pose((0, 0, .6), 1.0, 2.0, 3.0, 4.0, eye_px=(320, 240),
                axes_px=((320, 240), (360, 240), (320, 200), (330, 260)))
    result = annotate(frame, landmarks, pose, ["eye 0 0 600 mm"], "TRACKING", True)
    assert result.shape == frame.shape
    assert result.dtype == np.uint8
    assert result.any()
    assert not frame.any()  # the source frame must not be modified


def test_annotate_handles_missing_face():
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    result = annotate(frame, None, None, ["no pose"], "FACE LOST", False)
    assert result.shape == frame.shape
    assert result.any()
