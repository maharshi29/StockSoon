from math import ceil, sqrt
from statistics import NormalDist

import numpy as np
import pandas as pd

from stocksoon.data.ingest import IDS


def buffer(errors, days, service):
    """Prefer independent origin-level sums when at least ten are available."""
    if not 0.5 <= service < 1 or days < 1:
        raise ValueError("Check service level and lead time")
    x = errors.assign(error=errors.actual - errors.prediction)
    if (
        x.duplicated(["origin", "horizon"]).any()
        or (x.horizon < 1).any()
        or not np.isfinite(x.error).all()
    ):
        raise ValueError("Provide one finite residual for each origin and lead day")
    sums = x[x.horizon <= days].groupby("origin").error.agg(["sum", "size"])
    totals = sums.loc[sums["size"] == days, "sum"]
    if len(totals) >= 10:
        return max(0.0, float(totals.quantile(service, interpolation="higher")))
    return NormalDist().inv_cdf(service) * float(x.error.std(ddof=1)) * sqrt(days)


def recommend(item, forecast, errors):
    lead = item["lead_time"]
    period = lead + item["review_period"]
    if (
        lead < 1
        or item["review_period"] < 1
        or any(item[k] < 0 for k in ("current_stock", "backorders", "on_order"))
    ):
        raise ValueError("Invalid stock, lead time or review period")
    if len(forecast) < period:
        raise ValueError("Protection period exceeds forecast horizon")
    if len(errors) < 2:
        return {**item, "status": "Insufficient information", "order": None}
    path = forecast.sort_values("horizon")
    y = path.prediction.to_numpy()
    if (
        not np.array_equal(path.horizon, np.arange(1, len(path) + 1))
        or (y < 0).any()
        or not np.isfinite(y).all()
    ):
        raise ValueError("Need a complete non-negative path starting at lead day one")
    safety = buffer(errors, lead, item["service_level"])
    position = item["current_stock"] + item["on_order"] - item["backorders"]
    ltd = float(y[:lead].sum())
    rop = ltd + safety
    target = float(y[:period].sum()) + buffer(errors, period, item["service_level"])
    hit = np.flatnonzero(y.cumsum() > max(0, item["current_stock"] - item["backorders"]))
    days = int(hit[0]) if len(hit) else None
    status = (
        "Critical"
        if (days is not None and days < lead) or item["backorders"] > item["current_stock"]
        else (
            "Low stock"
            if position <= rop and target > 0
            else ("Overstock" if position > 1.5 * target else "Healthy")
        )
    )
    return {
        **item,
        "position": position,
        "lead_demand": ltd,
        "safety_stock": safety,
        "reorder_point": rop,
        "target": target,
        "order": ceil(max(0, target - position)),
        "days_remaining": days,
        "stockout_date": str(path.date.iloc[days]) if days is not None else None,
        "status": status,
        "slow_moving": bool(y.mean() < 1),
    }


def recommendations(items, forecast, errors):
    forecasts = dict(tuple(forecast.groupby(IDS)))
    residuals = dict(tuple(errors.groupby(IDS)))
    result = []
    for item in items:
        key = tuple(item[k] for k in IDS)
        if key not in forecasts:
            continue
        result.append(recommend(item, forecasts[key], residuals.get(key, errors.iloc[:0])))
    return result


def simulate(history, test, items, errors):
    """Lost-sales simulation. Both paths are fixed at the test origin."""
    if test.empty:
        return []
    pre = history[history.date <= pd.Timestamp(test.origin.iloc[0])].sort_values("date")
    if test.origin.nunique() != 1 or (errors.origin >= test.origin.iloc[0]).any():
        raise ValueError("Use one test origin and only preceding calibration windows")
    if "date" in errors and (pd.to_datetime(errors.date) > pd.Timestamp(test.origin.iloc[0])).any():
        raise ValueError("Calibration outcomes must be available at the test origin")
    levels = pre.groupby(IDS).units_sold.apply(lambda x: x.tail(28).mean()).to_dict()
    policies = {tuple(x[k] for k in IDS): x for x in items}
    groups = dict(tuple(errors.groupby(IDS)))
    records = []
    for key, g in test.sort_values("horizon").groupby(IDS):
        if key not in levels or key not in groups or len(groups[key]) < 2 or len(g) != 28:
            continue
        item = policies[key]
        lead = item["lead_time"]
        review = item["review_period"]
        safety = buffer(groups[key], lead + review, item["service_level"])
        for label, pred in [
            ("Trailing mean", np.full(len(g), levels[key])),
            ("Forecast", g.prediction.to_numpy()),
        ]:
            stock = ceil(levels[key] * (lead + review))
            incoming = {}
            protection = np.resize(pred, len(g) + lead + review)
            for t, actual in enumerate(g.actual):
                stock += incoming.pop(t, 0)
                if t % review == 0 and t + lead < len(g):
                    target = sum(protection[t : t + lead + review]) + safety
                    incoming[t + lead] = ceil(max(0, target - stock - sum(incoming.values())))
                lost = max(0, actual - stock)
                stock = max(0, stock - actual)
                records.append(
                    dict(
                        policy=label,
                        stockout_days=int(lost > 0),
                        unmet=lost,
                        demand=actual,
                        inventory=stock,
                        holding_cost=stock * item["holding_cost"],
                        stockout_cost=lost * item["penalty"],
                    )
                )
    if not records:
        return []
    out = (
        pd.DataFrame(records)
        .groupby("policy")
        .agg(
            dict(
                stockout_days="sum",
                unmet="sum",
                demand="sum",
                inventory="mean",
                holding_cost="sum",
                stockout_cost="sum",
            )
        )
        .reset_index()
    )
    out["fill_rate"] = 1 - out.unmet / out.demand.replace(0, np.nan)
    return out.replace({np.nan: None}).to_dict("records")
