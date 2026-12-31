"""Persist job states before dispatch. Failed candidates cannot replace a champion."""

import json
import logging
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

import sqlalchemy as sa

from stocksoon.database import repository as repo
from stocksoon.database import schema as db
from stocksoon.forecasting.pipeline import train
from stocksoon.settings import FULL, ROOT

pool = ThreadPoolExecutor(max_workers=1)
log = logging.getLogger("stocksoon")


def track(key, dataset, report):
    if not os.getenv("MLFLOW_TRACKING_URI"):
        return None
    import mlflow

    mlflow.set_experiment("StockSoon")
    with mlflow.start_run(run_name=report["winner"]) as run:
        mlflow.log_params(
            {
                k: report[k]
                for k in ["winner", "start", "origin", "validation_origins", "test_origin"]
            }
        )
        mlflow.log_params(
            {
                "version": key,
                "dataset": dataset,
                "fingerprint": db.get(db.datasets, dataset)["fingerprint"],
            }
        )
        mlflow.log_params({f"model.{k}": str(v) for k, v in report["model_params"].items()})
        try:
            commit = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True
            ).strip()
            mlflow.set_tag("commit", commit)
        except (OSError, subprocess.CalledProcessError):
            pass
        mlflow.log_metrics(
            {
                "duration": report["seconds"],
                **{"test_" + k: v for k, v in report["test"].items() if v is not None},
            }
        )
        for row in report["validation"]:
            mlflow.log_metrics(
                {
                    row["model"] + "_" + k: v
                    for k, v in row.items()
                    if k != "model" and v is not None
                }
            )
        mlflow.log_artifacts(str(ROOT / key))
        return run.info.run_id


def execute(job):
    # A broker redelivery must not train twice, even if two workers race.
    with db.engine.begin() as conn:
        claimed = conn.execute(
            db.jobs.update()
            .where(db.jobs.c.id == job, db.jobs.c.status == "pending")
            .values(status="running")
        )
    j = db.get(db.jobs, job)
    if claimed.rowcount != 1:
        return j["data"].get("model_id")
    dataset = j["dataset_id"]
    key = db.uid()
    try:
        options = j["data"]["options"]
        train(repo.load(dataset), ROOT / key, **options)
        report = json.loads((ROOT / key / "report.json").read_text())
        try:
            report["mlflow_id"] = track(key, dataset, report)
        except Exception:
            report["tracking_warning"] = "Tracking unavailable. Local artifacts retained."
            log.warning("MLflow unavailable for %s", key)
        with db.engine.begin() as c:
            c.execute(sa.select(db.datasets).where(db.datasets.c.id == dataset).with_for_update())
            existing = c.execute(
                sa.select(db.models).filter_by(dataset_id=dataset, status="champion")
            ).first()
            status = "candidate" if existing or j["data"]["retrain"] else "champion"
            c.execute(
                db.models.insert(),
                dict(
                    id=key,
                    dataset_id=dataset,
                    status=status,
                    job_id=job,
                    winner=report["winner"],
                    data=report,
                ),
            )
            for split in ["validation", "test", "folds"]:
                c.execute(db.metrics.insert(), dict(model_id=key, split=split, data=report[split]))
            c.execute(
                db.jobs.update()
                .where(db.jobs.c.id == job)
                .values(status="completed", data={**j["data"], "model_id": key})
            )
        return key
    except Exception as exc:
        error = (
            str(exc)
            if isinstance(exc, ValueError) and str(exc).startswith("Need ")
            else "Training failed. Check history, training options and server logs."
        )
        db.update(db.jobs, job, status="failed", data={**j["data"], "error": error})
        log.error("Job %s failed (%s)", job, type(exc).__name__)
        raise


def submit(dataset, options=None, retrain=False, sync=False):
    db.get(db.datasets, dataset)
    job = db.insert(
        db.jobs,
        dataset_id=dataset,
        status="pending",
        data={"options": options or {}, "retrain": retrain},
    )
    if retrain:
        db.insert(db.retraining, dataset_id=dataset, job_id=job, data={"trigger": "requested"})
    if sync:
        execute(job)
    elif FULL:
        try:
            from .tasks import run

            run.delay(job)
        except Exception:
            db.update(db.jobs, job, status="failed", data={"error": "Queue unavailable"})
    else:
        pool.submit(execute, job)
    return job


def promote(key, rollback=False):
    row = db.get(db.models, key)
    with db.engine.begin() as c:
        dataset = row["dataset_id"]
        c.execute(sa.select(db.datasets).where(db.datasets.c.id == dataset).with_for_update())
        models = c.execute(sa.select(db.models).filter_by(dataset_id=dataset)).mappings().all()
        old = next((r for r in models if r["status"] == "champion"), None)
        candidate = next(r for r in models if r["id"] == key)
        if rollback:
            if candidate["status"] != "archived":
                raise ValueError("Rollback requires an archived model")
        else:
            result = row["data"]["validation"]
            score = result[0]["wape"]
            if (
                candidate["status"] != "candidate"
                or score is None
                or score > next(v["wape"] for v in result if v["model"] == "weekly")
            ):
                raise ValueError(
                    "Candidate must have valid validation WAPE at least as good as weekly"
                )
            if old and (
                old["data"]["validation_origins"] != row["data"]["validation_origins"]
                or (
                    old["data"]["validation"][0]["wape"] is not None
                    and score > old["data"]["validation"][0]["wape"]
                )
            ):
                raise ValueError("Require matching windows and no validation regression")
        if old:
            c.execute(
                db.models.update().where(db.models.c.id == old["id"]).values(status="archived")
            )
        c.execute(db.models.update().where(db.models.c.id == key).values(status="champion"))
    return db.get(db.models, key)["status"]
