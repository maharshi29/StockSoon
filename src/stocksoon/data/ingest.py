from pathlib import Path

import numpy as np
import pandas as pd

IDS = ["product_id", "store_id"]
KEYS = [*IDS, "date"]
OPTIONAL = dict(
    category_id="Unknown",
    state_id="Unknown",
    department_id="Unknown",
    sell_price=np.nan,
    promotion=np.nan,
    event_name="",
    is_holiday=np.nan,
)


def read_file(path, extension=None):
    suffix = extension or Path(path).suffix.lower()
    try:
        if suffix == ".csv":
            return pd.read_csv(
                path, dtype={k: "string" for k in IDS}, keep_default_na=False, na_values=[""]
            )
        if suffix == ".parquet":
            return pd.read_parquet(path)
    except Exception as exc:
        raise ValueError("Cannot parse uploaded data. Check encoding and file type.") from exc
    raise ValueError("Expected CSV or Parquet")


def validate(raw: pd.DataFrame, duplicates="reject", returns="reject", missing="reject"):
    """Validate daily panels and preserve original missingness counts."""
    if (
        duplicates not in ("reject", "last")
        or returns not in ("reject", "clip")
        or missing not in ("reject", "zero")
    ):
        raise ValueError("Invalid cleaning policy")
    absent = set([*KEYS, "units_sold"]) - set(raw)
    if absent or raw.empty:
        raise ValueError(f"Empty data or missing columns {sorted(absent)}")
    if not raw.columns.is_unique:
        raise ValueError("Column names must be unique")
    df = raw.copy()
    for k, v in OPTIONAL.items():
        if k not in df:
            df[k] = v
    df = df[[*KEYS, "units_sold", *OPTIONAL]]
    nulls = df.isna().sum().to_dict()
    if pd.api.types.is_numeric_dtype(df.date):
        raise ValueError("Use ISO dates rather than numeric timestamps")
    if (
        not pd.api.types.is_datetime64_any_dtype(df.date)
        and not df.date.astype("string").str.fullmatch(r"\d{4}-\d{2}-\d{2}").fillna(False).all()
    ):
        raise ValueError("Use local dates formatted YYYY-MM-DD")
    df["date"] = pd.to_datetime(df.date, errors="coerce")
    if (
        df.date.isna().any()
        or df.date.dt.tz is not None
        or (df.date.dt.normalize() != df.date).any()
    ):
        raise ValueError("Invalid date. Supply local calendar dates without time")
    for k in [*IDS, "category_id", "state_id", "department_id", "event_name"]:
        s = df[k].astype("string").str.strip()
        if k not in IDS:
            s = s.fillna(OPTIONAL[k])
        if (
            s.isna().any()
            or (k != "event_name" and s.eq("").any())
            or s.str.contains(r"^[=+@-]|[\x00-\x1f]").any()
            or s.str.len().gt(100).any()
        ):
            raise ValueError(f"Missing or invalid {k}")
        df[k] = s.astype(str)
    warnings = []
    for k in ["units_sold", "sell_price", "promotion", "is_holiday"]:
        n = pd.to_numeric(df[k], errors="coerce")
        bad = (n.isna() & df[k].notna()) | np.isinf(n)
        if k == "units_sold":
            bad |= n.isna()
            if returns == "clip" and (n < 0).any():
                n = n.clip(lower=0)
                warnings.append("Returns clipped")
        if k in ["promotion", "is_holiday"]:
            bad |= n.notna() & ~n.isin([0, 1])
        if (bad | (n < 0)).any():
            raise ValueError(f"Invalid or negative {k}")
        df[k] = n.astype(float)
    dup = int(df.duplicated(KEYS).sum())
    if dup and duplicates == "reject":
        raise ValueError(f"{dup} duplicate series dates")
    df = df.drop_duplicates(KEYS, keep="last").sort_values(KEYS)
    grouped = df.groupby(IDS)
    if df.groupby("product_id").category_id.nunique().max() > 1:
        raise ValueError("Each product must map to one category across stores and dates")
    end = df.date.max()
    if (end.date() - df.date.min().date()).days > 100000 or end > pd.Timestamp.max - pd.Timedelta(
        days=28
    ):
        raise ValueError("Date span outside the supported daily panel range")
    gaps = int(((end - grouped.date.min()).dt.days + 1 - grouped.size()).sum())
    if gaps and missing == "reject":
        raise ValueError(f"{gaps} missing dates including trailing days")
    if gaps:
        if gaps > max(10000, len(df)):
            raise ValueError("Too many gaps to expand")
        parts = []
        for _, g in grouped:
            g = g.set_index("date").reindex(pd.date_range(g.date.min(), end, name="date"))
            for k in [*IDS, "category_id", "state_id", "department_id"]:
                g[k] = g[k].ffill()
            g["units_sold"] = g.units_sold.fillna(0)
            g["event_name"] = g.event_name.fillna("")
            parts.append(g.reset_index())
        df = pd.concat(parts)[df.columns]
        warnings.append("Missing dates explicitly filled with zero")
    if grouped.size().min() < 169:
        warnings.append("Short series may require fallback or more history for backtesting")
    warnings.append(
        "No inventory supplied. Simulated inventory used. Sales may be censored by stockouts."
    )
    return df.reset_index(drop=True), dict(
        rows=len(df),
        columns=len(df.columns),
        stores=df.store_id.nunique(),
        products=df.product_id.nunique(),
        start=str(df.date.min().date()),
        end=str(end.date()),
        nulls=nulls,
        duplicates=dup,
        invalid_records=0,
        missing_dates=gaps,
        warnings=warnings,
    )


def m5_calendar(path):
    """Support Kaggle's keyed dates and the organizers' unnumbered calendar."""
    columns = ["date", "d", "wm_yr_wk", "event_name_1", "event_type_1"]
    cal = pd.read_csv(path, usecols=lambda name: name in columns)
    if "d" not in cal:
        expected = pd.date_range("2011-01-29", "2016-06-19")
        if not expected.equals(pd.DatetimeIndex(pd.to_datetime(cal.date))):
            raise ValueError("Unnumbered M5 calendar requires the complete ordered date range")
        cal["d"] = [f"d_{i}" for i in range(1, len(cal) + 1)]
    cal["is_holiday"] = cal.event_type_1.eq("National").astype("int8")
    return cal


def m5(directory, output, size="small", limit=None, chunk=64):
    """Bounded-memory conversion. Each partition contains complete series."""
    root = Path(directory)
    out = Path(output)
    out.mkdir(exist_ok=True, parents=True)
    sales = next(
        (
            p
            for p in [root / f"sales_train_{s}.csv" for s in ("evaluation", "validation")]
            if p.exists()
        ),
        None,
    )
    if not sales:
        raise ValueError("Supply sales_train_evaluation or sales_train_validation CSV")
    cal = m5_calendar(root / "calendar.csv")
    if chunk < 1 or (limit is not None and limit < 1):
        raise ValueError("M5 chunk and limit must be positive")
    count = limit or {"small": 60, "medium": 600, "full": None}[size]
    # Bucket prices once by store, then filter to the items in this sales batch.
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as temp:
        buckets = {}
        part_id = 0
        for prices in pd.read_csv(
            root / "sell_prices.csv", chunksize=250000, dtype={"sell_price": "float32"}
        ):
            for store, g in prices.groupby("store_id"):
                paths = buckets.setdefault(store, [])
                path = Path(temp) / f"{part_id}.parquet"
                g.to_parquet(path, index=False)
                part_id += 1
                paths.append(path)
        for i, wide in enumerate(pd.read_csv(sales, nrows=count, chunksize=chunk)):
            idx = ["item_id", "store_id", "cat_id", "state_id", "dept_id"]
            pieces = []
            for store, g in wide.groupby("store_id"):
                for file in buckets.get(store, []):
                    pieces.append(
                        pd.read_parquet(file, filters=[("item_id", "in", g.item_id.tolist())])
                    )
            pr = (
                pd.concat(pieces)
                if pieces
                else pd.DataFrame(columns=["item_id", "store_id", "wm_yr_wk", "sell_price"])
            )
            long = wide.melt(
                id_vars=idx,
                value_vars=wide.filter(regex=r"^d_\d+$").columns,
                var_name="d",
                value_name="units_sold",
            )
            long = long.merge(cal, on="d", how="left", validate="m:1").merge(
                pr, on=["store_id", "item_id", "wm_yr_wk"], how="left", validate="m:1"
            )
            df, _ = validate(
                long.rename(
                    columns={
                        "item_id": "product_id",
                        "cat_id": "category_id",
                        "dept_id": "department_id",
                        "event_name_1": "event_name",
                    }
                )
            )
            for c in ["units_sold", "sell_price", "promotion", "is_holiday"]:
                df[c] = df[c].astype("float32")
            for c in [*IDS, "category_id", "department_id", "state_id", "event_name"]:
                df[c] = df[c].astype("category")
            path = out / f"part-{i:05}.parquet"
            df.to_parquet(path, index=False)
            yield path
