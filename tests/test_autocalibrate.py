import pytest

from src.autocalibrate import AutoCalibrator, robust_median
from src.calibration import Calibration
from src.projection import Eye


def test_robust_median_drops_outlier():
    result = robust_median([Eye(0, 0, .6), Eye(.01, 0, .6), Eye(4, 4, 4)])
    assert (result.x, result.y, result.z) == pytest.approx((.005, 0, .6))


def test_auto_calibration_waits_for_stable_samples():
    calibration = Calibration(0, .11, 0, .34, .22, .6)
    stable = calibration.from_camera((.1, -.05, .5))
    auto = AutoCalibrator(0.0, window_s=1.0, min_samples=3, max_wait_s=3.0)
    for index in range(6):
        auto.add(stable, 1.0 + index * .01)
    assert auto.done
    assert auto.apply(calibration)
    mapped = calibration.from_camera((.1, -.05, .5))
    assert (mapped.x, mapped.y, mapped.z) == pytest.approx((0, 0, .5))


def test_unstable_calibration_keeps_collecting_until_timeout():
    calibration = Calibration(0, .11, 0, .34, .22, .6)
    auto = AutoCalibrator(0.0, window_s=.5, min_samples=2, max_wait_s=2.0)
    auto.add(calibration.from_camera((.1, -.05, .5)), .5)
    auto.add(calibration.from_camera((.1, -.05, .8)), .6)
    assert not auto.done
    auto.tick(2.1)
    assert auto.done and not auto.failed
    assert auto.result is not None
