import io
import json
import logging
import os
import secrets
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from uuid import uuid4

import pandas as pd
import sqlalchemy as sa
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from stocksoon import service
from stocksoon.data.demo import synthetic
from stocksoon.data.eda import summaries
from stocksoon.data.ingest import IDS, read_file
from stocksoon.database import repository as repo
from stocksoon.database import schema as db
from stocksoon.monitoring.checks import monitor, performance
from stocksoon.settings import FULL, KEY, ROOT
from stocksoon.workers.jobs import promote, submit

from .contracts import Forecast, Identity, Job, Order, Policy, Result, Training


@asynccontextmanager
async def lifespan(app):
    if not FULL:
        db.init()
    yield


app = FastAPI(title="StockSoon", version="1.0.1", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:8501").split(","),
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Content-Type", "X-Admin-Key"],
)
limit = int(os.getenv("UPLOAD_MB", "25")) * 1024**2
log = logging.getLogger("uvicorn.error")


def protect(request: Request, x_admin_key: str = Header("")):
    if (
        (FULL or KEY)
        and request.method != "GET"
        and not secrets.compare_digest(KEY.encode(), x_admin_key.encode())
    ):
        raise HTTPException(403, "Admin key required")


api = APIRouter(prefix="/api/v1", dependencies=[Depends(protect)])


@app.middleware("http")
async def trace(request, call_next):
    rid = uuid4().hex
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > limit + 65536:
        response = JSONResponse({"detail": "Request too large"}, 413)
    else:
        try:
            response = await call_next(request)
        except Exception as e:
            log.error(json.dumps(dict(id=rid, error=type(e).__name__)))
            response = JSONResponse({"detail": "Internal error. Check server logs."}, 500)
    response.headers["X-Request-ID"] = rid
    log.info(json.dumps(dict(id=rid, path=request.url.path, status=response.status_code)))
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {"detail": [{"location": v["loc"], "message": v["msg"]} for v in exc.errors()]}, 422
    )


@app.exception_handler(ValueError)
async def bad(request, exc):
    return JSONResponse({"detail": str(exc)[:240]}, 422)


@app.exception_handler(LookupError)
async def missing(request, exc):
    return JSONResponse({"detail": "Resource not found or no active model"}, 404)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
@api.get("/status")
def ready():
    with db.engine.connect() as c:
        c.execute(sa.select(db.datasets.c.id).limit(1))
    return {"status": "ready", "mode": "full" if FULL else "demo"}


def page(limit: int = Query(100, ge=1, le=2000), offset: int = Query(0, ge=0)):
    return dict(limit=limit, offset=offset)


@api.post("/datasets/demo", status_code=201)
def demo() -> Identity:
    return Identity(dataset_id=repo.ingest(synthetic()))


@api.post("/datasets/upload", status_code=201)
def upload(
    file: UploadFile, duplicates: str = "reject", returns: str = "reject", missing: str = "reject"
) -> Identity:
    content = file.file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(413, "File exceeds configured limit")
    path = Path(file.filename or "")
    if path.suffix.lower() == ".parquet":
        from pyarrow import parquet

        try:
            meta = parquet.ParquetFile(io.BytesIO(content)).metadata
        except Exception as exc:
            raise ValueError("Invalid Parquet metadata") from exc
        if (
            meta.num_rows > 1000000
            or sum(meta.row_group(i).total_byte_size for i in range(meta.num_row_groups))
            > limit * 10
        ):
            raise HTTPException(
                413, "Decoded Parquet exceeds local limits. Use partitioned CLI import."
            )
    df = read_file(io.BytesIO(content), path.suffix.lower())
    return Identity(
        dataset_id=repo.ingest(
            df, path.name[:100], "upload", duplicates=duplicates, returns=returns, missing=missing
        )
    )


@api.get("/datasets")
def datasets(p=Depends(page)):
    return db.rows(db.datasets, **p)


@api.get("/datasets/{key}")
def dataset(key: str, p=Depends(page)):
    return {
        **db.get(db.datasets, key),
        "preview": repo.records(repo.load(key).iloc[p["offset"] : p["offset"] + p["limit"]]),
    }


@api.get("/datasets/{key}/quality")
def quality(key: str):
    return db.get(db.datasets, key)["data"]


@api.get("/products")
def products(dataset_id: str, p=Depends(page)):
    db.get(db.datasets, dataset_id)
    return db.rows(db.products, **p, dataset_id=dataset_id)


@api.get("/stores")
def stores(dataset_id: str, p=Depends(page)):
    db.get(db.datasets, dataset_id)
    return db.rows(db.stores, **p, dataset_id=dataset_id)


@api.get("/categories")
def categories(dataset_id: str):
    return sorted(repo.load(dataset_id).category_id.unique())


@api.get("/analytics/overview")
def overview(dataset_id: str):
    return service.overview(dataset_id)


@api.get("/analytics/trends")
@api.get("/analytics/seasonality")
def analysis(
    dataset_id: str,
    product_id: str | None = None,
    store_id: str | None = None,
    category_id: str | None = None,
    start: date | None = None,
    end: date | None = None,
):
    if start and end and start > end:
        raise ValueError("Start date is later than end date")
    df = service.subset(repo.load(dataset_id), product_id, store_id, category_id)
    if start:
        df = df[df.date >= pd.Timestamp(start).as_unit("ns")]
    if end:
        df = df[df.date <= pd.Timestamp(end).as_unit("ns")]
    if df.empty:
        raise ValueError("No observations in range")
    return {k: repo.records(v) for k, v in summaries(df).items()}


@api.post("/training", status_code=202)
@api.post("/monitoring/retrain", status_code=202)
def training(body: Training, request: Request) -> Job:
    return Job(
        job_id=submit(
            body.dataset_id,
            body.model_dump(exclude={"dataset_id"}, exclude_none=True),
            request.url.path.endswith("retrain"),
        )
    )


@api.get("/training")
def jobs(dataset_id: str, p=Depends(page)):
    db.get(db.datasets, dataset_id)
    return db.rows(db.jobs, **p, dataset_id=dataset_id)


@api.get("/training/{key}")
def job(key: str):
    return db.get(db.jobs, key)


@api.get("/models")
def models(dataset_id: str, p=Depends(page)):
    db.get(db.datasets, dataset_id)
    return [
        {
            **{k: v for k, v in m.items() if k != "data"},
            "validation_wape": m["data"]["validation"][0]["wape"],
        }
        for m in db.rows(db.models, **p, dataset_id=dataset_id)
    ]


@api.get("/models/{key}")
def model(key: str):
    return db.get(db.models, key)


@api.get("/models/{key}/metrics")
def metrics(key: str):
    m = model(key)
    test = pd.read_csv(
        ROOT / m["id"] / "test.csv", dtype={k: str for k in IDS}, keep_default_na=False
    )
    return {**m["data"], "observed": repo.records(test)}


@api.get("/models/{key}/importance")
def importance(key: str):
    return json.loads((ROOT / model(key)["id"] / "importance.json").read_text())


@api.post("/models/{key}/promote")
def promotion(key: str, rollback: bool = False):
    return {"status": promote(key, rollback)}


@api.post("/forecasts", status_code=201)
@api.post("/forecasts/batch", status_code=201)
def predict(body: Forecast) -> Result:
    key, d = service.make_forecast(**body.model_dump())
    return Result(run_id=key, values=repo.records(d))


@api.get("/forecasts/{key}")
def run(key: str):
    return {**db.get(db.runs, key), "values": repo.records(repo.read_run(key))}


@api.get("/forecasts/{key}/export")
def export(key: str):
    return Response(
        repo.read_run(key).to_csv(index=False),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=forecast.csv"},
    )


@api.get("/inventory")
def stock(dataset_id: str):
    db.get(db.datasets, dataset_id)
    return repo.stock(dataset_id)


@api.put("/inventory/{key}")
def edit(key: str, body: Policy):
    item = {**db.get(db.inventory, key)["data"], **body.model_dump(exclude_none=True)}
    if item["lead_time"] + item["review_period"] > 28:
        raise ValueError("Protection period exceeds 28 days")
    db.update(db.inventory, key, data=item)
    return item


@api.post("/inventory/recommendations")
def orders(body: Order):
    return service.orders(body.run_id, body.model_dump(exclude={"run_id"}, exclude_none=True))


@api.post("/inventory/simulate")
def simulation(body: Identity):
    return service.simulation(body.dataset_id)


@api.get("/monitoring/drift")
def drift(dataset_id: str, actual_id: str | None = None):
    return monitor(dataset_id, actual_id, persist=False)


@api.get("/monitoring/performance")
def accuracy(dataset_id: str, actual_id: str | None = None):
    return performance(dataset_id, actual_id)


app.include_router(api)
