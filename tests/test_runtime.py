import json

import pytest

import main


def test_guided_calibration_saves_local_measurements(tmp_path, monkeypatch):
    target = tmp_path / "config.local.json"
    monkeypatch.setattr(main, "LOCAL_CONFIG", target)
    monkeypatch.setattr("builtins.input", lambda _: "")
    monkeypatch.setattr(main.pygame.display, "init", lambda: None)
    monkeypatch.setattr(main.pygame.display, "quit", lambda: None)
    monkeypatch.setattr(main.pygame.display, "get_desktop_sizes", lambda: [(1920, 1080)])
    _, calibration = main.load_config(main.ROOT / "config.json")
    main.guide_calibration(calibration, 0)
    assert json.loads(target.read_text())["calibration"]["screen_width_m"] == .53


def test_bad_window_size_rejected(tmp_path):
    data = json.loads((main.ROOT / "config.json").read_text())
    data["window_px"] = [0, 600]
    config = tmp_path / "config.json"
    config.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        main.load_config(config)


def test_existing_config_without_display_index_uses_primary_display(tmp_path):
    data = json.loads((main.ROOT / "config.json").read_text())
    del data["display_index"]
    config = tmp_path / "config.json"
    config.write_text(json.dumps(data))
    loaded, _ = main.load_config(config)
    assert loaded["display_index"] == 0


def test_invalid_camera_focal_length_rejected(tmp_path):
    data = json.loads((main.ROOT / "config.json").read_text())
    data["camera_focal_px"] = -10
    config = tmp_path / "config.json"
    config.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        main.load_config(config)
