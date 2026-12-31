"""Use the same forecast and stock services from HTTP and CLI."""

import pandas as pd

from stocksoon.data.ingest import IDS
from stocksoon.database import repository as repo
from stocksoon.database import schema as db
from stocksoon.forecasting.pipeline import forecast
from stocksoon.inventory.policy import recommendations, simulate
from stocksoon.settings import ROOT


def champion(dataset):
    found = db.rows(db.models, 1, dataset_id=dataset, status="champion")
    if not found:
        raise LookupError("Train or promote a model for this dataset first")
    return found[0]


def subset(df, product_id=None, store_id=None, category_id=None):
    for key, value in [
        ("product_id", product_id),
        ("store_id", store_id),
        ("category_id", category_id),
    ]:
        if value is not None:
            df = df[df[key] == value]
    if df.empty:
        raise ValueError("No matching series")
    return df


def make_forecast(
    dataset,
    horizon=28,
    model_id=None,
    name=None,
    product_id=None,
    store_id=None,
    price=None,
    promotion=None,
    save=True,
):
    model = db.get(db.models, model_id) if model_id else champion(dataset)
    if model["dataset_id"] != dataset:
        raise ValueError("Model belongs to another dataset")
    df = repo.load(dataset)
    plan = {}
    if price is not None or promotion is not None:
        keys = df[IDS].drop_duplicates().sort_values(IDS).reset_index(drop=True)
        selected = subset(keys, product_id, store_id).index
        offers = {}
        if price is not None:
            prices = df.groupby(IDS).sell_price.last().fillna(0).to_numpy()
            prices[selected] = price
            offers["price"] = prices
        if promotion is not None:
            import numpy as np

            offers["promotion"] = np.where(keys.index.isin(selected), int(promotion), 0)
        plan = dict.fromkeys(range(horizon), offers)
    frame = forecast(df, ROOT / model["id"], model["data"], horizon, name, plan)
    frame = subset(frame, product_id, store_id)
    options = dict(
        name=name or model["winner"],
        price=price,
        promotion=promotion,
        product_id=product_id,
        store_id=store_id,
    )
    key = repo.save_run(model, frame, options) if save else None
    return key, frame


def residuals(model, name=None):
    return pd.read_parquet(
        ROOT / model["id"] / "validation.parquet",
        filters=[("model", "==", name or model["winner"])],
    )


def orders(run_id, overrides=None, persist=True):
    run = db.get(db.runs, run_id)
    model = db.get(db.models, run["model_id"])
    items = [{**x, **(overrides or {})} for x in repo.stock(run["dataset_id"])]
    rec = recommendations(items, repo.read_run(run_id), residuals(model, run["data"]["name"]))
    if persist:
        db.insert(db.orders, run_id=run_id, data=rec)
    return rec


def simulation(dataset):
    m = champion(dataset)
    test = pd.read_csv(
        ROOT / m["id"] / "test.csv", dtype={k: str for k in IDS}, keep_default_na=False
    )
    return simulate(repo.load(dataset), test, repo.stock(dataset), residuals(m))


def overview(dataset):
    m = champion(dataset)
    f = pd.read_csv(
        ROOT / m["id"] / "future.csv", dtype={k: str for k in IDS}, keep_default_na=False
    )
    df = repo.load(dataset)
    rec = pd.DataFrame(recommendations(repo.stock(dataset), f, residuals(m)))
    return dict(
        units=float(df.units_sold.sum()),
        future=float(f.prediction.sum()),
        products=df.product_id.nunique(),
        stores=df.store_id.nunique(),
        wape=m["data"]["test"]["wape"],
        risk=rec[rec.status.isin(["Critical", "Low stock"])].product_id.nunique(),
        overstock=rec[rec.status == "Overstock"].product_id.nunique(),
        order=int(rec.order.sum()),
        history=repo.records(df.groupby("date", as_index=False).units_sold.sum().tail(90)),
        forecast=repo.records(f.groupby("date", as_index=False).prediction.sum()),
        mix={
            k: df.groupby(k).units_sold.sum().nlargest(10).to_dict()
            for k in ["product_id", "category_id", "store_id"]
        },
    )
