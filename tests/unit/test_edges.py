import json

import numpy as np
import pandas as pd
import pytest

from stocksoon.data.demo import synthetic
from stocksoon.data.ingest import validate
from stocksoon.features.panel import Panel
from stocksoon.models.estimators import Model
from stocksoon.monitoring.checks import drift


def test_short_series():
    d = synthetic(1, 2, days=100)
    d = d[(d.product_id == "P001") | (d.date >= d.date.max() - pd.Timedelta(days=3))]
    p = Panel(validate(d)[0])
    m = Model("weekly").fit(*p.training(100), p.y)
    assert p.future(m, 100, 7)[0, 1] == p.y[-4:, 1].mean()
    with pytest.raises(ValueError):
        p.training(56)
    with pytest.raises(ValueError):
        m.predict(p.training(100)[0].iloc[:, :-1])
    assert drift([0] * 45, [1] * 45)["psi"] > 0
    assert drift([], []) is None


def test_optional_fields():
    d = synthetic(1, 1, days=80)[["product_id", "store_id", "date", "units_sold"]]
    x, _ = Panel(validate(d)[0]).training(80)
    assert np.isfinite(x).all().all()
    assert x.price.eq(0).all() and x.promotion.eq(0).all()


def test_no_leakage_in_fitted_model():
    d = synthetic(2, 2, days=170)

    def fit_predict(d):
        panel = Panel(d)
        model = Model("lightgbm").fit(*panel.training(140), panel.y[:140])
        return panel.future(model, 140, 28)

    result = fit_predict(d)
    d.loc[d.date >= sorted(d.date.unique())[140], ["units_sold", "sell_price"]] = 123456
    assert np.allclose(result, fit_predict(d))
    assert json.dumps(Model("naive").get_params())
