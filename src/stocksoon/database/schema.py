"""Relational contract shared by SQLite and PostgreSQL."""

from datetime import UTC, datetime
from uuid import uuid4

import sqlalchemy as sa

from stocksoon.settings import URL


def now():
    return datetime.now(UTC).isoformat()


def uid():
    return uuid4().hex


engine = sa.create_engine(URL, pool_pre_ping=True)
if engine.dialect.name == "sqlite":

    @sa.event.listens_for(engine, "connect")
    def setup(db, _record):
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=30000")


meta = sa.MetaData()


def col(name, kind=sa.String, **kw):
    return sa.Column(name, kind, nullable=False, **kw)


def ref(table, key=None, **kw):
    return sa.Column(
        key or table.rstrip("s") + "_id",
        sa.String,
        sa.ForeignKey(table + ".id"),
        index=True,
        nullable=False,
        **kw,
    )


def table(name, *fields):
    return sa.Table(
        name,
        meta,
        col("id", primary_key=True, default=uid),
        *fields,
        col("created_at", default=now),
        col("updated_at", default=now, onupdate=now),
    )


def payload():
    return col("data", sa.JSON)


datasets = table("datasets", col("name"), col("fingerprint", index=True), col("source"), payload())
products = table(
    "products",
    ref("datasets"),
    col("code"),
    col("category"),
    sa.UniqueConstraint("dataset_id", "code"),
)
stores = table("stores", ref("datasets"), col("code"), sa.UniqueConstraint("dataset_id", "code"))


def series():
    return [ref("datasets"), ref("products"), ref("stores")]


sales = table(
    "sales",
    *series(),
    col("date", index=True),
    col("units_sold", sa.Float),
    payload(),
    sa.UniqueConstraint("dataset_id", "product_id", "store_id", "date"),
)
inventory = table(
    "inventory", *series(), payload(), sa.UniqueConstraint("dataset_id", "product_id", "store_id")
)
jobs = table("training_jobs", ref("datasets"), col("status"), payload())
retraining = table(
    "retraining_jobs", ref("training_jobs", "job_id", unique=True), ref("datasets"), payload()
)
models = table(
    "model_versions",
    ref("datasets"),
    ref("training_jobs", "job_id"),
    col("status", index=True),
    col("winner"),
    payload(),
)
metrics = table("model_metrics", ref("model_versions", "model_id"), col("split"), payload())
runs = table(
    "forecast_runs",
    ref("datasets"),
    ref("model_versions", "model_id"),
    col("origin"),
    col("horizon", sa.Integer),
    payload(),
)
values = table(
    "forecast_values",
    ref("forecast_runs", "run_id"),
    col("product_id"),
    col("store_id"),
    col("date", index=True),
    col("prediction", sa.Float),
    payload(),
    sa.UniqueConstraint("run_id", "product_id", "store_id", "date"),
)
orders = table("inventory_recommendations", ref("forecast_runs", "run_id"), payload())
monitors = table(
    "monitoring_results", ref("model_versions", "model_id"), ref("datasets"), payload()
)


def init():
    meta.create_all(engine)


def get(table, key):
    with engine.connect() as c:
        row = c.execute(sa.select(table).where(table.c.id == key)).mappings().first()
    if not row:
        raise LookupError("Record not found")
    return dict(row)


def rows(table, limit=100, offset=0, **filters):
    query = (
        sa.select(table)
        .filter_by(**filters)
        .order_by(table.c.created_at.desc(), table.c.id)
        .limit(limit)
        .offset(offset)
    )
    with engine.connect() as c:
        return [dict(r) for r in c.execute(query).mappings()]


def insert(table, **fields):
    with engine.begin() as c:
        return c.execute(table.insert().values(**fields)).inserted_primary_key[0]


def update(table, key, **fields):
    with engine.begin() as c:
        if not c.execute(table.update().where(table.c.id == key).values(**fields)).rowcount:
            raise LookupError("Record not found")
