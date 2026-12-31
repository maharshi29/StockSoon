import json
from hashlib import sha256

import pandas as pd
import sqlalchemy as sa

from stocksoon.data.demo import simulate_inventory
from stocksoon.data.ingest import validate
from stocksoon.settings import ROOT

from . import schema as db


def records(df):
    return json.loads(df.to_json(orient="records", date_format="iso", double_precision=12))


def dataset_path(key):
    return ROOT / f"{key}.parquet"


def load(key):
    row = db.get(db.datasets, key)
    return pd.read_parquet(dataset_path(row["id"]))


def ingest(raw, name="Demo", source="synthetic", **policies):
    df, q = validate(raw, **policies)
    key = db.uid()
    fingerprint = sha256(pd.util.hash_pandas_object(df, index=False).values.tobytes()).hexdigest()
    df.to_parquet(dataset_path(key), index=False)
    products = {p: db.uid() for p in df.product_id.unique()}
    stores = {s: db.uid() for s in df.store_id.unique()}
    cats = df.groupby("product_id").category_id.first()
    try:
        with db.engine.begin() as c:
            c.execute(
                db.datasets.insert(),
                dict(id=key, name=name, source=source, fingerprint=fingerprint, data=q),
            )
            c.execute(
                db.products.insert(),
                [dict(dataset_id=key, id=v, code=k, category=cats[k]) for k, v in products.items()],
            )
            c.execute(
                db.stores.insert(), [dict(dataset_id=key, id=v, code=k) for k, v in stores.items()]
            )
            c.execute(
                db.inventory.insert(),
                [
                    dict(
                        dataset_id=key,
                        product_id=products[r["product_id"]],
                        store_id=stores[r["store_id"]],
                        data=r,
                    )
                    for r in simulate_inventory(df)
                ],
            )
            for i in range(0, len(df), 4000):
                data = records(df.iloc[i : i + 4000])
                c.execute(
                    db.sales.insert(),
                    [
                        dict(
                            dataset_id=key,
                            product_id=products[r.pop("product_id")],
                            store_id=stores[r.pop("store_id")],
                            date=r.pop("date")[:10],
                            units_sold=r.pop("units_sold"),
                            data=r,
                        )
                        for r in data
                    ],
                )
    except Exception:
        dataset_path(key).unlink(missing_ok=True)
        raise
    return key


def stock(key):
    return [
        dict(**r["data"], id=r["id"]) for r in db.rows(db.inventory, limit=None, dataset_id=key)
    ]


def save_run(model, frame, options):
    key = db.uid()
    with db.engine.begin() as c:
        c.execute(
            db.runs.insert(),
            dict(
                id=key,
                dataset_id=model["dataset_id"],
                model_id=model["id"],
                origin=frame.origin.iloc[0],
                horizon=int(frame.horizon.max()),
                data=options,
            ),
        )
        c.execute(
            db.values.insert(),
            [
                dict(
                    run_id=key,
                    product_id=r["product_id"],
                    store_id=r["store_id"],
                    date=r["date"],
                    prediction=r["prediction"],
                    data=r,
                )
                for r in records(frame)
            ],
        )
    return key


def read_run(key):
    db.get(db.runs, key)
    with db.engine.connect() as c:
        query = sa.select(db.values.c.data).filter_by(run_id=key)
        return pd.DataFrame(c.scalars(query).all()).sort_values(["date", "product_id", "store_id"])
