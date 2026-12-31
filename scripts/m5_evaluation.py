"""Prepare M5 locally, register a dashboard sample or score all item-store forecasts."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from stocksoon.data.ingest import m5_calendar, validate

RAW = Path("data/raw/m5")
OUT = Path("data/processed/m5")
IDS = ["item_id", "store_id"]
DAYS = 1941


def calendar():
    cal = m5_calendar(RAW / "calendar.csv")
    cal["date"] = pd.to_datetime(cal.date)
    expected = pd.date_range("2011-01-29", "2016-06-19")
    if not expected.equals(pd.DatetimeIndex(cal.date)):
        raise ValueError("Unexpected M5 calendar")
    codes = [f"d_{i}" for i in range(1, len(cal) + 1)]
    if cal.d.tolist() != codes:
        raise ValueError("Calendar day labels disagree with dates")
    return cal


def require(condition, message):
    if not condition:
        raise ValueError(message)


def repeat_column(wide, field):
    return pd.Categorical(np.repeat(wide[field].to_numpy(), DAYS))


def prepare():
    """Write complete daily series in small batches to keep working memory bounded."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    train = OUT / "train"
    train.mkdir(parents=True, exist_ok=True)
    cal = calendar().iloc[:DAYS]
    prices = pd.read_csv(
        RAW / "sell_prices.csv",
        dtype={
            "item_id": "category",
            "store_id": "category",
            "sell_price": "float32",
            "wm_yr_wk": "int32",
        },
    )
    require(len(prices) == 6841121 and prices.sell_price.gt(0).all(), "Check M5 price file")
    weeks, unique = pd.factorize(cal.wm_yr_wk)
    fields = ["item_id", "dept_id", "cat_id", "store_id", "state_id"]
    sales = RAW / "sales_train_evaluation.csv"
    roster = pd.read_csv(sales, usecols=fields)
    require(len(roster) == 30490 and not roster.duplicated(IDS).any(), "Expected 30,490 series")
    require(
        roster.item_id.nunique() == 3049
        and roster.store_id.nunique() == 10
        and roster.dept_id.nunique() == 7,
        "Incomplete product or store roster",
    )
    # Pick one item per department by ID before considering any sales.
    selected = roster.groupby("dept_id").item_id.min().tolist()
    sample = []
    count = total = missing = 0
    cached_stores = set()
    for part, wide in enumerate(pd.read_csv(sales, chunksize=256)):
        require(
            wide.filter(regex=r"^d_\d+$").columns.tolist() == cal.d.tolist(), "Check sales dates"
        )
        units = wide[cal.d.tolist()].to_numpy(dtype="float32").ravel()
        require(np.isfinite(units).all() and units.min() >= 0, "Invalid sales")
        n = len(wide)
        stores = set(wide.store_id)
        if not stores.issubset(cached_stores):
            cached_stores = stores
            table = prices.loc[prices.store_id.isin(cached_stores)].pivot(
                index=IDS, columns="wm_yr_wk", values="sell_price"
            )
        weekly = table.reindex(index=pd.MultiIndex.from_frame(wide[IDS]), columns=unique)
        quotes = weekly.to_numpy()[:, weeks].ravel()
        require(not np.any((units > 0) & np.isnan(quotes)), "Missing price for recorded sales")
        frame = pd.DataFrame(
            {
                "product_id": repeat_column(wide, "item_id"),
                "store_id": repeat_column(wide, "store_id"),
                "date": np.tile(cal.date.to_numpy(), n),
                "units_sold": units,
                "category_id": repeat_column(wide, "cat_id"),
                "state_id": repeat_column(wide, "state_id"),
                "department_id": repeat_column(wide, "dept_id"),
                "sell_price": quotes,
                "promotion": np.full(n * DAYS, np.nan, dtype="float32"),
                "event_name": pd.Categorical(np.tile(cal.event_name_1.fillna("").to_numpy(), n)),
                "is_holiday": np.tile(cal.event_type_1.eq("National").to_numpy("float32"), n),
            }
        )
        dst = train / f"part-{part:03}.parquet"
        pq.write_table(pa.Table.from_pandas(frame, preserve_index=False), dst, compression="zstd")
        count += pq.ParquetFile(dst).metadata.num_rows
        total += int(units.sum(dtype="float64"))
        missing += int(np.isnan(quotes).sum())
        small = frame.loc[frame.product_id.isin(selected)].copy()
        if len(small):
            for col in small.select_dtypes("category"):
                small[col] = small[col].astype(str)
            sample.append(small)
        if part % 20 == 0:
            print("Prepared rows", count, flush=True)
    demo = pd.concat(sample, ignore_index=True)
    require(count == DAYS * 30490 and len(demo) == 70 * DAYS, "Incomplete conversion")
    demo.to_parquet(OUT / "dashboard.parquet", index=False)
    demo.groupby(["product_id", "store_id"]).tail(7).to_csv(OUT / "preview.csv", index=False)
    summary = dict(
        rows=count,
        series=30490,
        days=DAYS,
        units=total,
        missing_prices=missing,
        dashboard_items=selected,
        dashboard_rows=len(demo),
    )
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(summary)


def dashboard():
    from stocksoon import service
    from stocksoon.database import repository as repo
    from stocksoon.database import schema as db
    from stocksoon.workers.jobs import submit

    db.init()
    name = "M5 Walmart - 7 products x 10 stores"
    frame = pd.read_parquet(OUT / "dashboard.parquet")
    found = db.rows(db.datasets, 1, name=name, source="m5")
    if found:
        key = found[0]["id"]
        pd.testing.assert_frame_equal(repo.load(key), validate(frame)[0])
    else:
        key = repo.ingest(frame, name, "m5")
    print("Dashboard ID", key, flush=True)
    if not db.rows(db.models, 1, dataset_id=key, status="champion"):
        submit(key, sync=True)
    champ = service.champion(key)
    _, forecast = service.make_forecast(key, 28, save=False)
    require(
        len(forecast) == 1960 and forecast.prediction.ge(0).all(), "Invalid dashboard forecasts"
    )
    forecast.to_csv(OUT / "dashboard_forecast.csv", index=False)
    print("Dashboard", champ["winner"], champ["data"]["test"])


def forecast_all():
    """Fit one StockSoon LightGBM per store under its 100k training-row cap."""
    from stocksoon.features.panel import Panel
    from stocksoon.forecasting.backtest import as_rows
    from stocksoon.forecasting.metrics import score
    from stocksoon.models.estimators import Model

    result = []
    dates = calendar().date
    for store in sorted(
        pd.read_csv(RAW / "sales_train_evaluation.csv", usecols=["store_id"]).store_id.unique()
    ):
        # Each fit uses 32 days of targets plus the required 56 lag days.
        df = pd.read_parquet(
            OUT / "train",
            filters=[("store_id", "==", store), ("date", ">=", dates.iloc[DAYS - 88])],
        )
        require(
            df.shape[0] == 88 * 3049 and df.date.max() == dates.iloc[DAYS - 1],
            "Check store history",
        )
        for col in df.select_dtypes("category"):
            df[col] = df[col].astype(str)
        panel = Panel(df)
        x, y = panel.training(88, 100000)
        require(len(y) == 3049 * 32, "Incomplete training window")
        model = Model("lightgbm").fit(x, y, panel.y)
        predictions = panel.future(model, 88, 28)
        f = as_rows(panel, 88, predictions)
        f["weekly"] = np.tile(panel.y[-7:].ravel(), 4)
        result.append(f)
        print(store, len(f), flush=True)
    forecasts = pd.concat(result, ignore_index=True)
    forecasts.to_parquet(OUT / "forecasts.parquet", index=False)
    # Read the held-out labels only after all forecasts are saved.
    actual = (
        pd.read_csv(RAW / "sales_test_evaluation.csv")
        .melt(
            id_vars=IDS,
            value_vars=[f"d_{i}" for i in range(1942, 1970)],
            var_name="d",
            value_name="actual",
        )
        .rename(columns={"item_id": "product_id"})
    )
    actual["date"] = actual.d.map(calendar().set_index("d").date).dt.strftime("%Y-%m-%d")
    compared = forecasts.merge(actual, on=["store_id", "product_id", "date"], validate="1:1")
    require(
        len(compared) == len(forecasts) == len(actual) == 30490 * 28
        and compared.actual.ge(0).all(),
        "Missing or unexpected evaluation rows",
    )
    compared.to_parquet(OUT / "evaluation.parquet", index=False)
    scores = dict(
        rows=len(compared),
        start=compared.date.min(),
        end=compared.date.max(),
        lightgbm=score(compared),
        weekly=score(compared.assign(prediction=compared.weekly)),
    )
    (OUT / "evaluation.json").write_text(json.dumps(scores, indent=2))
    print(scores)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["prepare", "dashboard", "forecast"])
    stage = parser.parse_args().stage
    if stage == "prepare":
        prepare()
    elif stage == "dashboard":
        dashboard()
    else:
        forecast_all()
