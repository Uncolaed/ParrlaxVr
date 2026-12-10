import pytest

from src.projection import Eye, frustum, swapped_depth_eye


def test_centered_frustum_is_symmetric():
    left, right, bottom, top, near, far = frustum(Eye(0, 0, .6), .6, .4)
    assert left == pytest.approx(-right)
    assert bottom == pytest.approx(-top)
    assert near == .1 and far == 100


def test_eye_motion_shifts_frustum_opposite_direction():
    center = frustum(Eye(0, 0, .6), .6, .4)
    right = frustum(Eye(.1, 0, .6), .6, .4)
    assert right[0] < center[0] and right[1] < center[1]
    assert right[1] - right[0] == pytest.approx(center[1] - center[0])


def test_depth_changes_apparent_screen_span():
    near_eye = frustum(Eye(0, 0, .4), .6, .4)
    far_eye = frustum(Eye(0, 0, .8), .6, .4)
    assert near_eye[1] - near_eye[0] == pytest.approx(2 * (far_eye[1] - far_eye[0]))


def test_invalid_eye_distance_is_rejected():
    with pytest.raises(ValueError):
        frustum(Eye(0, 0, .05), .6, .4)
    with pytest.raises(ValueError):
        frustum(Eye(float("nan"), 0, .6), .6, .4)


def test_deeper_object_moves_more_across_screen_for_same_eye_shift():
    def screen_x(eye, depth):
        left, right, _, _, near, _ = frustum(eye, .6, .4)
        camera_x = -eye.x
        camera_z = -depth - eye.z
        ndc_x = (2 * near * camera_x / (right - left) +
                 (right + left) * camera_z / (right - left)) / -camera_z
        return .3 * ndc_x

    near_shift = screen_x(Eye(.1, 0, .6), .52) - screen_x(Eye(-.1, 0, .6), .52)
    far_shift = screen_x(Eye(.1, 0, .6), 2.4) - screen_x(Eye(-.1, 0, .6), 2.4)
    assert screen_x(Eye(.1, 0, .6), 0) == pytest.approx(0)
    assert near_shift == pytest.approx(.09285714)
    assert far_shift == pytest.approx(.16)


def test_depth_response_is_mirrored_around_nominal():
    nominal = .6
    near = swapped_depth_eye(Eye(.1, -.02, .4), nominal)
    far = swapped_depth_eye(Eye(.1, -.02, .8), nominal)
    assert (near.x, near.y, near.z) == pytest.approx((.1, -.02, .8))
    assert (far.x, far.y, far.z) == pytest.approx((.1, -.02, .4))
    assert swapped_depth_eye(Eye(0, 0, nominal), nominal).z == pytest.approx(nominal)
    assert swapped_depth_eye(Eye(0, 0, 2.0), nominal).z == pytest.approx(.4)


def test_depth_swap_makes_closer_viewer_see_a_larger_scene():
    nominal = .6
    close = swapped_depth_eye(Eye(0, 0, .45), nominal).z
    far = swapped_depth_eye(Eye(0, 0, .75), nominal).z
    depth = 2.0
    assert close / (close + depth) > far / (far + depth)
