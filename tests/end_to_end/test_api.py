import io
import re
import time

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from stocksoon.api.app import app
from stocksoon.api.client import Client
from stocksoon.data.demo import synthetic
from stocksoon.monitoring.checks import monitor
from stocksoon.workers.jobs import execute


def wait(c, job):
    for _ in range(600):
        state = c.get("training/" + job["job_id"])
        if state["status"] in ("failed", "completed"):
            return state
        time.sleep(0.1)
    pytest.fail("Timeout")


def test_flow():
    with TestClient(app) as http:
        c = Client(http)
        operations = {
            (method.upper(), route)
            for route, methods in app.openapi()["paths"].items()
            for method in methods
        }
        observed = set()

        def record(response):
            if response.is_success:
                for method, route in operations:
                    if method == response.request.method and re.fullmatch(
                        re.sub(r"\{[^}]+\}", "[^/]+", route), response.request.url.path
                    ):
                        observed.add((method, route))

        http.event_hooks["response"].append(record)
        demo = c.post("datasets/demo")
        assert c.get(f"datasets/{demo['dataset_id']}/quality")["rows"] == 43800
        for path in ["/health", "/ready", "/docs", "/openapi.json"]:
            assert http.get(path).status_code == 200
        assert c.get("status")["status"] == "ready"

        def upload(days):
            d = synthetic(2, 2, days=190)
            d = d[d.date <= d.date.min() + pd.Timedelta(days=days - 1)]
            return c.call(
                "POST", "datasets/upload", files={"file": ("demo.csv", d.to_csv(index=False))}
            )["dataset_id"]

        key = upload(175)
        assert c.get("datasets/" + key)["data"]["rows"] == 700
        assert c.get("datasets/" + key + "/quality")["products"] == 2
        assert c.get("datasets", limit=1)[0]["id"] == key
        args = dict(dataset_id=key)
        for url in [
            "products",
            "stores",
            "categories",
            "analytics/trends",
            "analytics/seasonality",
        ]:
            assert c.get(url, **args)
        train = dict(**args, models=["mean", "linear", "naive"])
        job = wait(c, c.post("training", **train))
        assert job["status"] == "completed", job
        model = job["data"]["model_id"]
        assert execute(job["id"]) == model
        assert len(c.get("models", **args)) == 1
        assert c.get("models", **args)[0]["id"] == model
        assert c.get(f"models/{model}/metrics")["test"]["coverage"] >= 0
        assert "importance" in c.get(f"models/{model}/importance")
        assert c.get("analytics/overview", **args)["stores"] == 2
        f = c.post("forecasts/batch", dataset=key)
        assert len(f["values"]) == 112
        path = "forecasts/" + f["run_id"]
        assert len(c.get(path)["values"]) == 112
        assert "prediction" in http.get("/api/v1/" + path + "/export").text
        assert (
            len(
                c.post(
                    "forecasts",
                    dataset=key,
                    product_id="P001",
                    store_id="S01",
                    price=3,
                    promotion=True,
                    horizon=7,
                )["values"]
            )
            == 7
        )
        item = c.get("inventory", **args)[0]
        assert (
            c.call("PUT", "inventory/" + item["id"], json={"current_stock": 0})["current_stock"]
            == 0
        )
        assert len(c.post("inventory/recommendations", run_id=f["run_id"])) == 4
        assert len(c.post("inventory/simulate", **args)) == 2
        assert not c.get("monitoring/performance", **args)
        later = upload(190)
        assert c.get("monitoring/drift", **args, actual_id=later)["history"]
        history = c.get("monitoring/performance", **args, actual_id=later)
        assert len(history) == 1 and history[0]["observations"] == 60 and not history[0]["complete"]
        assert history[0]["run_id"] == f["run_id"]
        exported = pd.read_csv(io.StringIO(http.get("/api/v1/" + path + "/export").text))
        pd.testing.assert_frame_equal(
            pd.DataFrame(f["values"]), exported, check_dtype=False, atol=1e-10
        )
        assert "New observations" in monitor(key, later)["triggers"]
        candidate = wait(c, c.post("monitoring/retrain", **train))["data"]["model_id"]
        assert c.get("models/" + candidate)["status"] == "candidate"
        assert c.post(f"models/{candidate}/promote")["status"] == "champion"
        assert c.post(f"models/{model}/promote?rollback=true")["status"] == "champion"
        assert len(c.get("training", **args)) == 2
        failed = wait(c, c.post("training", dataset_id=upload(30)))
        assert failed["status"] == "failed"
        with pytest.raises(ValueError):
            c.post("forecasts", dataset=key, horizon=4)
        with pytest.raises(ValueError):
            c.get("models/absent")
        with pytest.raises(ValueError):
            c.call("POST", "datasets/upload", files={"file": ("bad.py", "")})
        assert observed == operations, operations - observed
