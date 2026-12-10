import pytest

from src.calibration import Calibration


def test_camera_axes_and_centering():
    c = Calibration(0, .15, 0, .53, .30, .6)
    eye = c.from_camera((.1, .05, .7))
    assert (eye.x, eye.y, eye.z) == pytest.approx((.1, .2, .7))
    c.center_on((.1, .05, .7))
    eye = c.from_camera((.1, .05, .7))
    assert (eye.x, eye.y, eye.z) == pytest.approx((0, 0, .6))


def test_center_on_mapped_centers_camera_y_and_sets_nominal():
    c = Calibration(0, .11, 0, .34, .22, .6)
    sample = c.from_camera((.1, -.05, .5))
    c.center_on_mapped(sample)
    mapped = c.from_camera((.1, -.05, .5))
    assert (mapped.x, mapped.y, mapped.z) == pytest.approx((0, 0, .5))
    moved = c.from_camera((.12, -.04, .55))
    assert (moved.x, moved.y, moved.z) == pytest.approx((.02, .01, .55))
