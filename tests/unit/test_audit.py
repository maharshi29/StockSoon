"""Regression checks from the independent StockSoon review."""

import io
from math import sqrt
from statistics import NormalDist

import numpy as np
import pandas as pd
import pytest

from stocksoon.data.demo import synthetic
from stocksoon.data.ingest import read_file, validate
from stocksoon.features.panel import Panel
from stocksoon.forecasting.backtest import evaluate, origins
from stocksoon.forecasting.metrics import bounds, calibration
from stocksoon.forecasting.pipeline import train
from stocksoon.inventory.policy import recommend, simulate
from stocksoon.models.estimators import Model


def test_roster_at_origin_and_row_budget():
    d = synthetic(1, 1, days=180).assign(units_sold=10)
    added = d.tail(10).assign(product_id="future", units_sold=0)

    class Group:
        def predict(self, x, i):
            return x.store_id_mean.to_numpy()

    p = Panel(pd.concat([d, added]))
    assert np.allclose(p.future(Group(), 152, 28)[:, 0], 10)
    assert p.training(152, 20)[0].equals(Panel(d).training(152, 20)[0])
    result, _, _ = evaluate(p, 152, p.training(152), "weekly", {}, 1)
    assert len(result) == 28 and set(result.product_id) == {"P001"}


def test_features_by_hand():
    d = synthetic(2, 2, days=120)
    d["units_sold"] = np.arange(len(d))
    d["sell_price"] = 1 + np.arange(len(d)) / 10
    p = Panel(d.sample(frac=1, random_state=1))
    x, y = p.training(90)
    for i, (product, store, cat) in p.keys.iterrows():
        hist = d[d.date < p.dates[89]]
        g = hist[(hist.product_id == product) & (hist.store_id == store)]
        r = x.iloc[-4 + i]
        assert y.iloc[-4 + i] == i * 120 + 89
        for lag in [1, 7, 14, 21, 28, 56]:
            assert r[f"lag_{lag}"] == g.units_sold.iloc[-lag]
        for w in [7, 14, 28, 56]:
            v = g.units_sold.tail(w)
            for name, expected in dict(
                mean=v.mean(),
                std=v.std(ddof=0),
                min=v.min(),
                max=v.max(),
                median=v.median(),
                zero=v.eq(0).mean(),
            ).items():
                assert r[f"{name}_{w}"] == pytest.approx(expected)
        for name, value in [("product_id", product), ("store_id", store), ("category_id", cat)]:
            last = hist[(hist.date >= p.dates[61]) & (hist[name] == value)]
            assert r[name + "_mean"] == pytest.approx(last.units_sold.mean())
        assert r.trend == 7
        assert r.growth == pytest.approx(7 / (g.units_sold.iloc[-14:-7].mean() + 1))
        assert r.price_change == pytest.approx(0.1)
        assert r.relative_price == pytest.approx(
            (g.sell_price.iloc[-1] + 0.1) / g.sell_price.tail(28).mean()
        )
        assert r.ewma == pytest.approx(
            np.average(g.units_sold.tail(56), weights=[0.85**j for j in reversed(range(56))])
        )
        assert r.week_sin**2 + r.week_cos**2 == pytest.approx(1)
    with pytest.raises(ValueError):
        Panel(d.drop(index=12))


def test_holdout_perturbation(tmp_path):
    d = synthetic(1, 2, days=180)
    assert origins(180) == [68, 96, 124]
    a = train(d, tmp_path / "a", models=["linear", "lightgbm"], shap_sample=0)
    d.loc[
        d.date > d.date.max() - pd.Timedelta(days=28),
        ["units_sold", "sell_price", "promotion", "is_holiday"],
    ] = [1200, 999, 1, 1]
    b = train(d, tmp_path / "b", models=["linear", "lightgbm"], shap_sample=0)
    assert a["winner"] == b["winner"] and a["radii"] == b["radii"]
    assert a["test"]["mae"] != b["test"]["mae"]
    for filename, cols in [
        ("test.csv", ["prediction", "lower", "upper"]),
        ("comparison.csv", ["mae", "wape", "rmse", "bias"]),
    ]:
        pd.testing.assert_frame_equal(
            *[pd.read_csv(tmp_path / k / filename)[cols] for k in ("a", "b")]
        )


def test_residuals_repeated_index_and_bounds():
    d = pd.DataFrame(dict(horizon=[1, 2], actual=[2, 9], prediction=[1, 0]))
    assert calibration(pd.concat([d] * 30)) == {"1": 1, "2": 9}
    assert calibration(d) == {"1": 9, "2": 9}
    for radius in [-1, np.inf, np.nan]:
        with pytest.raises(ValueError):
            bounds(d, {"1": radius, "2": 3}, 0.9)
    with pytest.raises(ValueError):
        calibration(d, 1)


def test_inventory_worked_example():
    item = dict(
        lead_time=4, review_period=3, current_stock=20, on_order=8, backorders=2, service_level=0.95
    )
    f = pd.DataFrame(dict(horizon=range(1, 8), date=range(7), prediction=6))
    e = pd.DataFrame(dict(horizon=[1, 2, 3], origin="v", prediction=6, actual=[4, 6, 8]))
    result = recommend(item, f, e)
    z = NormalDist().inv_cdf(0.95)
    assert result["position"] == 26 and result["order"] == 25
    assert result["safety_stock"] == pytest.approx(z * 4)
    assert result["target"] == pytest.approx(42 + z * 2 * sqrt(7))
    assert result["reorder_point"] == pytest.approx(24 + z * 4)
    for invalid in [
        f.assign(horizon=range(2, 9)),
        f.assign(prediction=-2),
        f.assign(prediction=np.nan),
    ]:
        with pytest.raises(ValueError):
            recommend(item, invalid, e)
    with pytest.raises(ValueError):
        recommend(item, f, pd.concat([e, e]))


def test_csv_identifiers_dates_and_catalog():
    frame = synthetic(2, 1, days=2).assign(product_id="NA", store_id=["01", "01", "02", "02"])
    d, _ = validate(read_file(io.BytesIO(frame.to_csv(index=False).encode()), ".csv"))
    assert set(d.product_id) == {"NA"} and set(d.store_id) == {"01", "02"}
    for invalid in [
        frame.assign(date=0),
        frame.assign(date="01-02-2024"),
        frame.assign(category_id=["a", "a", "b", "b"]),
    ]:
        with pytest.raises(ValueError):
            validate(invalid)
    with pytest.raises(ValueError):
        synthetic(stores=0)


def test_simulation_uses_historical_residuals_only():
    d = synthetic(1, 1, days=100)
    p = Panel(d)
    test, _, _ = evaluate(p, 72, p.training(72), "weekly", {}, 1)
    with pytest.raises(ValueError):
        simulate(d, test, [], test)
    with pytest.raises(ValueError):
        simulate(d, test, [], test.assign(origin="2022-01-01"))
    baseline = Model("mean").fit(*p.training(72), p.y[:72])
    with pytest.raises(ValueError):
        p.future(baseline, 55, 7)
