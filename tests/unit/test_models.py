import json

import numpy as np
import pytest

from stocksoon.data.demo import synthetic
from stocksoon.features.panel import Panel
from stocksoon.forecasting.backtest import evaluate, origins
from stocksoon.models.estimators import NAMES, Model


@pytest.mark.parametrize("name", NAMES)
def test_models(name, tmp_path):
    p = Panel(synthetic(2, 2, days=180))
    assert origins(180) == [68, 96, 124]
    xy = p.training(68)
    frame, m, stats = evaluate(p, 68, xy, name, {}, 1)
    json.dumps(m.get_params(), allow_nan=False)
    assert "importance" in m.importance(xy[0], sample=0)
    m.save(tmp_path / "model")
    assert stats["wape"] >= 0
    assert np.allclose(frame.prediction, p.future(Model.load(tmp_path / "model"), 68, 28).ravel())
    assert (frame.prediction >= 0).all()
    if name == "linear":
        assert np.allclose(m.est[0].mean_, xy[0].mean(), atol=0.001)
