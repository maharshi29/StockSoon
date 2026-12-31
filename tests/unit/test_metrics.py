import pandas as pd
import pytest

from stocksoon.forecasting.metrics import bounds, calibration, score


def test_metrics():
    d = pd.DataFrame(
        dict(actual=[0, 0], prediction=[0, 0], scale=[0, 0], scale2=[0, 0], horizon=[1, 2])
    )
    m = score(d)
    assert m["mae"] == 0 and all(m[k] is None for k in ["smape", "wape", "mase", "rmsse"])
    d["actual"] = [2, 4]
    assert score(d)["wape"] == 1 and score(d)["bias"] == -3
    b = bounds(d, calibration(d), 0.9)
    assert score(b)["coverage"] == 1 and b.lower.min() == 0 and b.upper.min() == 4
    with pytest.raises(ValueError):
        bounds(d, {}, 0.9)
