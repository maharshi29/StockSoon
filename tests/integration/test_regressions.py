import io
import sys

import pytest
from fastapi.testclient import TestClient

from stocksoon.__main__ import main
from stocksoon.api.app import app
from stocksoon.data.demo import synthetic
from stocksoon.database import repository as repo
from stocksoon.database import schema as db
from stocksoon.monitoring.checks import monitor
from stocksoon.service import make_forecast
from stocksoon.workers.jobs import submit


def test_input_errors_and_parquet():
    with TestClient(app) as c:
        prefix = "/api/v1"
        d = synthetic(1, 1, days=180).assign(product_id="NA", store_id="007")
        buffer = io.BytesIO()
        d.to_parquet(buffer, index=False)
        res = c.post(
            prefix + "/datasets/upload", files={"file": ("demo.parquet", buffer.getvalue())}
        )
        assert res.status_code == 201, res.text
        key = res.json()["dataset_id"]
        for invalid in ["not-a-date", "2024-01-02T00:00:00+05:30", "9999-12-01"]:
            r = c.get(prefix + "/analytics/trends", params={"dataset_id": key, "start": invalid})
            assert r.status_code == 422, r.text
        for path in ["models", "stores", "products", "inventory", "training"]:
            assert c.get(prefix + "/" + path, params={"dataset_id": "absent"}).status_code == 404
        for filename, body in [
            ("wrong.parquet", b"bad"),
            ("empty.csv", b""),
            ("date.csv", b"date,product_id,store_id,units_sold\n0,X,Y,1"),
        ]:
            assert (
                c.post(prefix + "/datasets/upload", files={"file": (filename, body)}).status_code
                == 422
            )
        assert (
            c.post(prefix + "/training", json={"dataset_id": key, "models": ["other"]}).status_code
            == 422
        )
        assert c.post(prefix + "/forecasts", json={"dataset": key, "price": -1}).status_code == 422
        submit(key, {"models": ["naive"]}, sync=True)
        assert (
            c.get(prefix + "/analytics/overview", params={"dataset_id": key}).json()["products"]
            == 1
        )
        run = c.post(prefix + "/forecasts", json={"dataset": key, "horizon": 7})
        assert run.json()["values"][0]["product_id"] == "NA"
        assert (
            c.post(
                prefix + "/inventory/recommendations",
                json={"run_id": run.json()["run_id"], "lead_time": 7},
            ).status_code
            == 422
        )


@pytest.mark.parametrize("args", [["--models", "bad"], ["--days", "0"], ["--trials", "-2"]])
def test_cli_error(monkeypatch, args):
    monkeypatch.setattr(sys, "argv", ["stocksoon", "train", *args])
    with pytest.raises(SystemExit) as err:
        main()
    assert err.value.code == 2


def test_baseline_runs_do_not_trigger_champion_alert():
    db.init()
    df = synthetic(1, 1, days=208)
    df["units_sold"] = df.date.dt.dayofweek * 20 + 1
    key = repo.ingest(df.iloc[:180])
    later = repo.ingest(df)
    submit(key, {"models": ["naive"]}, sync=True)
    make_forecast(key, 28, name="naive")
    result = monitor(key, later)
    assert result["history"][0]["wape"] > 0.1
    assert "Forecast error increased" not in result["triggers"]
    assert "New observations" in result["triggers"]
    sparse = repo.ingest(df.tail(1))
    assert "New observations" not in monitor(key, sparse)["triggers"]
