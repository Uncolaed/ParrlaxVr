from scripts.summarize_results import summarize


def test_summary_uses_only_valid_eyes_for_jitter():
    rows = [
        dict(valid="1", frame_ms="10", capture_pose_ms="8", eye_x_m="0", eye_y_m="0", eye_z_m=".6"),
        dict(valid="0", frame_ms="20", capture_pose_ms="9", eye_x_m="9", eye_y_m="9", eye_z_m="9"),
    ]
    result = summarize(rows)
    assert result["valid_percent"] == 50
    assert result["eye_x_jitter_mm"] == 0
    assert result["frame_median_ms"] == 15
