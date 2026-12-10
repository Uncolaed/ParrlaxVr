import pytest

from src.display_geometry import (
    Monitor,
    default_window_size,
    parse_edid,
    parse_modes,
    refine_size,
    screen_geometry,
)

EDID_HEADER = bytes.fromhex("00ffffffffffff00")


def make_edid(name="Test Panel", width_cm=34, height_cm=22):
    raw = bytearray(128)
    raw[:8] = EDID_HEADER
    raw[21] = width_cm
    raw[22] = height_cm
    descriptor = bytearray(18)
    descriptor[3] = 0xFC
    encoded = name.encode()[:13]
    descriptor[5:5 + len(encoded)] = encoded
    raw[54:72] = descriptor
    return bytes(raw)


def test_parse_edid_reads_name_and_size():
    info = parse_edid(make_edid("NE160QDM-NZC", 34, 22))
    assert info is not None
    assert info.name == "NE160QDM-NZC"
    assert (info.width_mm, info.height_mm) == (340, 220)


def test_parse_edid_rejects_invalid_header():
    assert parse_edid(bytes(128)) is None


def test_parse_modes_ignores_garbage():
    assert parse_modes("1920x1080\n2560x1600\nnonsense\n") == {
        (1920, 1080), (2560, 1600)}


def test_refine_size_uses_pixel_aspect():
    width, height = refine_size(340, 220, (2560, 1600))
    assert width == pytest.approx(343.4, abs=.1)
    assert height == pytest.approx(214.6, abs=.1)
    assert width / height == pytest.approx(1.6)


def test_fullscreen_geometry_with_hidpi_scale_is_physical_panel():
    monitor = Monitor(0, "Panel", 343.4, 214.6, (2560, 1600), scale=1.6,
                      logical_size=(1600, 1000))
    geometry = screen_geometry(monitor, (1600, 1000))
    assert (geometry.width_m, geometry.height_m) == pytest.approx((.3434, .2146))


def test_windowed_geometry_scales_with_compositor_scale():
    monitor = Monitor(0, "Panel", 343.4, 214.6, (2560, 1600), scale=1.6,
                      logical_size=(1600, 1000))
    geometry = screen_geometry(monitor, (800, 1000))
    assert geometry.width_m == pytest.approx(.3434 * 800 * 1.6 / 2560)
    assert geometry.height_m == pytest.approx(.2146)


def test_default_window_uses_logical_size():
    monitor = Monitor(0, "Panel", 343.4, 214.6, (2560, 1600), scale=1.6,
                      logical_size=(1600, 1000))
    assert default_window_size(monitor) == (1120, 700)
