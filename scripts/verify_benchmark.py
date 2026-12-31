"""Recompute seeded benchmark metrics from raw observations, independent of the scorer."""

import argparse
import json
from math import ceil, fsum, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

KEYS = ["product_id", "store_id"]


def independent(d, history):
    # Independently rebuild weekly scales for each series at each forecast origin.
    scales = {}
    for origin in d.origin.unique():
        rows = history[history.date <= origin].sort_values("date")
        for k, group in rows.groupby(KEYS):
            v = group.units_sold.tolist()
            changes = [v[i] - v[i - 7] for i in range(7, len(v))]
            scales[origin, *k] = (
                fsum(map(abs, changes)) / len(changes),
                fsum(c * c for c in changes) / len(changes),
            )
    e = []
    scaled = []
    sqscaled = []
    smape = []
    for row in d.itertuples():
        delta = row.prediction - row.actual
        s, t = scales[row.origin, row.product_id, row.store_id]
        e.append(delta)
        if s:
            scaled.append(abs(delta) / s)
        if t:
            sqscaled.append(delta**2 / t)
        if row.prediction + row.actual:
            smape.append(2 * abs(delta) / (row.prediction + row.actual))

    def mean(z):
        return fsum(z) / len(z)

    scores = dict(
        mae=mean(list(map(abs, e))),
        rmse=sqrt(mean([v * v for v in e])),
        wape=fsum(map(abs, e)) / fsum(d.actual),
        bias=mean(e),
        mase=mean(scaled),
        rmsse=sqrt(mean(sqscaled)),
        smape=mean(smape),
    )
    if "lower" in d:
        scores["coverage"] = mean([x.lower <= x.actual <= x.upper for x in d.itertuples()])
        scores["width"] = mean((d.upper - d.lower).tolist())
        for side, q in [("lower", 0.05), ("upper", 0.95)]:
            scores["pinball_" + side] = mean(
                [q * z if z >= 0 else (q - 1) * z for z in d.actual - d[side]]
            )
    return scores


def verify(root, report):
    history = pd.read_parquet(root)
    history["date"] = history.date.dt.strftime("%Y-%m-%d")
    assert len(history) == 43800 and len(history[KEYS].drop_duplicates()) == 60
    validation = pd.read_parquet(report / "validation.parquet")
    test = pd.read_csv(report / "test.csv")
    meta = json.loads((report / "report.json").read_text())
    assert len(validation) == 40320 and len(test) == 1680
    assert set(validation.origin) == {"2024-09-09", "2024-10-07", "2024-11-04"}
    assert set(test.origin) == {"2024-12-02"} and validation.date.max() < test.date.min()
    for d in (validation, test):
        assert not d.duplicated(["model", "origin", *KEYS, "date"]).any()
        assert ((pd.to_datetime(d.date) - pd.to_datetime(d.origin)).dt.days == d.horizon).all()
        check = d.merge(history, on=[*KEYS, "date"], validate="m:1")
        assert len(check) == len(d) and (check.actual == check.units_sold).all()
    errors = []

    def compare(d, expected):
        calc = independent(d, history)
        for k, v in calc.items():
            errors.append(abs(v - expected[k]))
            np.testing.assert_allclose(v, expected[k], atol=1e-10, rtol=0)
        return calc["wape"]

    scores = {}
    for r in meta["validation"]:
        d = validation[validation.model == r["model"]]
        assert len(d) == 5040
        scores[r["model"]] = compare(d, r)
    assert len(scores) == 8
    for r in meta["folds"]:
        d = validation[(validation.model == r["model"]) & (validation.fold == r["fold"])]
        assert len(d) == 1680
        compare(d, r)
    winner = min(scores, key=scores.get)
    assert meta["winner"] == winner and set(test.model) == {winner}
    final = compare(test, meta["test"])
    for h, g in validation[validation.model == winner].groupby("horizon"):
        values = sorted(abs(g.prediction - g.actual))
        assert len(values) == 180
        radius = values[ceil(0.90 * (len(values) - 1))]
        rows = test[test.horizon == h]
        np.testing.assert_allclose(
            rows.lower, np.maximum(0, rows.prediction - radius), rtol=0, atol=1e-10
        )
        np.testing.assert_allclose(rows.upper, rows.prediction + radius, rtol=0, atol=1e-10)
    from stocksoon.features.panel import Panel
    from stocksoon.models.estimators import Model

    history["date"] = pd.to_datetime(history.date)
    p = Panel(history)
    for artifact, cutoff, rows in [
        ("evaluation", 702, test),
        (winner, 730, pd.read_csv(report / "future.csv")),
    ]:
        reloaded = Model.load(report / f"{artifact}.joblib")
        path = p.future(reloaded, cutoff, 28)
        np.testing.assert_allclose(path.ravel(), rows.prediction, rtol=0, atol=1e-9)
        assert np.isfinite(path).all() and path.min() >= 0
    print(
        json.dumps(
            dict(
                validation=scores,
                holdout=final,
                comparisons=len(errors),
                max_abs_error=max(errors),
                relative_gain=1 - scores[winner] / scores["weekly"],
                radii_checked=28,
                reloaded_forecasts=3360,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check only trusted, default synthetic runs")
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    verify(args.snapshot, args.run_dir)
