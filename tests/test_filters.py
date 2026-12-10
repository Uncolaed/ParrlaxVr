import pytest

from src.filters import OneEuro


def test_filter_starts_at_first_sample_and_smooths_step():
    filt = OneEuro(min_cutoff=1, beta=0)
    assert filt(0, 0) == 0
    value = filt(1, .01)
    assert 0 < value < 1
    assert filt(1, .02) > value
    assert filt(2, .02) == filt.previous


def test_filter_rejects_bad_timestamp():
    with pytest.raises(ValueError):
        OneEuro()(1, float('nan'))
