from datetime import UTC, datetime

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

from stocksoon.database import repository as repo
from stocksoon.database import schema as db
from stocksoon.forecasting.metrics import score
from stocksoon.service import champion
from stocksoon.settings import CONFIG, ROOT


def drift(old, new):
    a = pd.Series(old).dropna().to_numpy()
    b = pd.Series(new).dropna().to_numpy()
    if not len(a) or not len(b):
        return None
    edges = np.unique(np.quantile(a, np.linspace(0, 1, 11)))
    cuts = np.r_[
        -np.inf,
        edges[0],
        (edges[:-1] + edges[1:]) / 2,
        np.nextafter(float(edges[-1]), np.inf),
        np.inf,
    ]

    def proportions(x):
        h = np.histogram(x, cuts)[0] + 0.5
        return h / h.sum()

    p, q = proportions(a), proportions(b)
    ks = ks_2samp(a, b, method="asymp")
    return {"psi": float(((p - q) * np.log(p / q)).sum()), "ks": float(ks.statistic), "n": len(b)}


def performance(dataset, actual_id=None):
    db.get(db.datasets, dataset)
    actual = repo.load(actual_id or dataset)
    actual["date"] = actual.date.dt.strftime("%Y-%m-%d")
    result = []
    for run in db.rows(db.runs, 100, dataset_id=dataset):
        if run["data"].get("price") is not None or run["data"].get("promotion") is not None:
            continue  # hypothetical plans are not production forecasts
        f = repo.read_run(run["id"])
        f = f[(f.origin == run["origin"]) & (f.date > run["origin"])]
        matched = f.merge(
            actual[["product_id", "store_id", "date", "units_sold"]],
            on=["date", "product_id", "store_id"],
            validate="1:1",
        )
        if matched.empty:
            continue
        matched["actual"] = matched.units_sold
        result.append(
            dict(
                run_id=run["id"],
                model_id=run["model_id"],
                estimator=run["data"]["name"],
                horizon=run["horizon"],
                portfolio=not (run["data"].get("product_id") or run["data"].get("store_id")),
                complete=len(matched) == len(f),
                origin=run["origin"],
                observations=len(matched),
                through=matched.date.max(),
                **score(matched),
            )
        )
    return result


def monitor(dataset, actual_id=None, persist=True):
    cfg = CONFIG["monitoring"]
    m = champion(dataset)
    base = repo.load(dataset)
    current = repo.load(actual_id) if actual_id else base
    t = base.date.max()
    old = base[(base.date > t - pd.Timedelta(days=112)) & (base.date <= t - pd.Timedelta(days=28))]
    recent = current[current.date > current.date.max() - pd.Timedelta(days=28)]
    drift_scores = {c: drift(old[c], recent[c]) for c in ["units_sold", "sell_price", "promotion"]}
    drift_scores["prediction"] = drift(
        pd.read_csv(ROOT / m["id"] / "test.csv").prediction,
        pd.read_csv(ROOT / m["id"] / "future.csv").prediction,
    )
    history = performance(dataset, actual_id)
    days = (datetime.now(UTC) - datetime.fromisoformat(m["created_at"])).days
    triggers = []
    if days >= cfg["age_days"]:
        triggers.append("Stale model")
    if current.loc[current.date > t, "date"].nunique() >= cfg["new_days"]:
        triggers.append("New observations")
    if any(d and d["psi"] > cfg["psi"] for d in drift_scores.values()):
        triggers.append("Distribution shift")
    # A comparison forecast or one SKU is not a portfolio champion score.
    by_origin = {}
    for v in history:
        if (
            v["model_id"] == m["id"]
            and v["estimator"] == m["winner"]
            and v["portfolio"]
            and v["horizon"] == 28
            and v["complete"]
            and v["wape"] is not None
        ):
            by_origin.setdefault(v["origin"], v["wape"])
    recent_scores = list(by_origin.values())
    expected = m["data"]["validation"][0]["wape"]
    if (
        recent_scores
        and expected is not None
        and np.mean(recent_scores[:5]) > expected + cfg["degradation"]
    ):
        triggers.append("Forecast error increased")
    result = dict(
        age_days=days,
        drift=drift_scores,
        triggers=triggers,
        unknown_categories=sorted(set(current.category_id) - set(base.category_id)),
        missing=current.isna().sum().to_dict(),
        history=history,
        thresholds=cfg,
    )
    if persist:
        db.insert(db.monitors, dataset_id=actual_id or dataset, model_id=m["id"], data=result)
    return result
