"""One row per series per step. Time is always axis zero."""

import numpy as np
import pandas as pd

from stocksoon.data.ingest import IDS

WINDOWS = (7, 14, 28, 56)


class Panel:
    def __init__(self, df: pd.DataFrame):
        self.keys = (
            df[[*IDS, "category_id"]].drop_duplicates().sort_values(IDS).reset_index(drop=True)
        )
        ix = pd.MultiIndex.from_frame(self.keys[IDS])
        self.dates = pd.date_range(df.date.min(), df.date.max())

        def matrix(name):
            return df.pivot(index="date", columns=IDS, values=name).reindex(
                index=self.dates, columns=ix
            )

        self.y = matrix("units_sold").to_numpy(float)
        if (
            np.isinf(self.y).any()
            or (self.y < 0).any()
            or (np.maximum.accumulate(np.isfinite(self.y), axis=0) & ~np.isfinite(self.y)).any()
        ):
            raise ValueError("Series must have finite daily sales after launch")
        self.price = matrix("sell_price").ffill().fillna(0).to_numpy(float)
        self.plan = {k: matrix(k).fillna(0).to_numpy(float) for k in ["promotion", "is_holiday"]}
        self.plan["event"] = matrix("event_name").fillna("").ne("").to_numpy(float)
        self.codes = {k: pd.factorize(self.keys[k])[0] for k in [*IDS, "category_id"]}

    def step(self, y, prices, date, price, plan):
        """Only prior outcomes are passed. Unknown future offers default to zero."""
        n = y.shape[1]
        attrs = dict(
            day=date.day,
            month=date.month,
            year=date.year,
            dow=date.dayofweek,
            week=date.isocalendar().week,
            quarter=date.quarter,
            weekend=date.dayofweek >= 5,
            month_start=date.is_month_start,
            month_end=date.is_month_end,
        )
        for period, angle in [("week", date.dayofweek / 7), ("year", date.dayofyear / 365.25)]:
            attrs[period + "_sin"] = np.sin(2 * np.pi * angle)
            attrs[period + "_cos"] = np.cos(2 * np.pi * angle)
        f = {k: np.full(n, v) for k, v in attrs.items()}
        for k in ["promotion", "is_holiday", "event"]:
            f[k] = np.broadcast_to(plan.get(k, 0), (n,))
        valid = np.isfinite(y[-56:])
        h = np.nan_to_num(y[-56:])
        for lag in (1, 7, 14, 21, 28, 56):
            f[f"lag_{lag}"] = h[-lag]
        for w in WINDOWS:
            x = h[-w:]
            f[f"mean_{w}"] = x.mean(0)
            f[f"std_{w}"] = x.std(0)
            f[f"min_{w}"] = x.min(0)
            f[f"max_{w}"] = x.max(0)
            f[f"median_{w}"] = np.median(x, axis=0)
            f[f"zero_{w}"] = (x == 0).mean(0)
        weights = 0.85 ** np.arange(55, -1, -1)
        f["ewma"] = np.average(h, axis=0, weights=weights)
        prev = h[-14:-7].mean(0)
        f["trend"] = f["mean_7"] - prev
        f["growth"] = f["trend"] / (prev + 1)
        f["price"] = price
        f["price_change"] = price - prices[-1]
        f["historical_price"] = prices[-28:].mean(0)
        f["relative_price"] = price / np.maximum(0.01, f["historical_price"])
        for k, c in self.codes.items():
            total = np.bincount(c, weights=h[-28:].sum(0))
            count = np.bincount(c, weights=valid[-28:].sum(0))
            f[k + "_mean"] = (total / np.maximum(count, 1))[c]
        return pd.DataFrame(f, dtype=np.float32)

    def training(self, end: int, max_rows=100000):
        if not 57 <= end <= len(self.dates) or max_rows < 1:
            raise ValueError("Need at least 57 training dates and a positive row limit")
        active = int(np.isfinite(self.y[end - 1]).sum())
        start = max(56, end - max(1, max_rows // max(1, active)))
        frames = []
        for t in range(start, end):
            x = self.step(
                self.y[:t],
                self.price[:t],
                self.dates[t],
                self.price[t],
                {k: v[t] for k, v in self.plan.items()},
            )
            x["target"] = self.y[t]
            frames.append(x[np.isfinite(self.y[t - 56]) & np.isfinite(self.y[t])])
        if not frames or not any(len(f) for f in frames):
            raise ValueError("Need at least one series with 57 days before validation")
        frame = pd.concat(frames, ignore_index=True)
        return frame.drop(columns="target"), frame.target

    def future(self, model, end, horizon, plan=None, explain=False):
        """Advance only the roster known at the origin, using a fixed lookback buffer."""
        if not 56 <= end <= len(self.dates) or not 1 <= horizon <= 28:
            raise ValueError("Need a valid origin, 56 prior dates and a horizon of 1 to 28 days")
        size = len(self.keys)
        y = np.empty((56 + horizon, size), dtype=float)
        prices = np.empty_like(y)
        y[:56] = self.y[end - 56 : end]
        prices[:56] = self.price[end - 56 : end]
        live = np.isfinite(y[55])
        cold = live & ~np.isfinite(y[0])
        first = None
        for i in range(horizon):
            t = 56 + i
            offers = (plan or {}).get(i, {})
            prices[t] = offers.get("price", prices[t - 1])
            x = self.step(
                y[i:t],
                prices[i:t],
                self.dates[end - 1] + pd.Timedelta(days=i + 1),
                prices[t],
                offers,
            )
            if first is None:
                first = x
            pred = np.maximum(0, model.predict(x, i)).astype(float)
            if cold.any():
                recent = y[t - 7 : t, cold]
                pred[cold] = np.nansum(recent, 0) / np.maximum(1, np.isfinite(recent).sum(0))
            if not np.isfinite(pred[live]).all():
                raise ValueError("Non-finite model output")
            # A missing series must not contribute a synthetic zero to tomorrow's means.
            y[t] = np.where(live, pred, np.nan)
        result = y[56:].copy()
        return (result, first) if explain else result
