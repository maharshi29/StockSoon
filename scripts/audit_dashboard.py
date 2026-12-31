"""Exercise Streamlit controls against a disposable, live FastAPI instance."""

import os
import socket
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

import httpx
import pandas as pd
from streamlit.testing.v1 import AppTest


def run():
    with tempfile.TemporaryDirectory() as folder, socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
        probe.close()
        url = f"http://127.0.0.1:{port}"
        os.environ.update(
            API_URL=url,
            API_PORT=str(port),
            DATABASE_URL="sqlite:///" + str(Path(folder) / "audit.db"),
            DEMAND_HOME=folder,
            ADMIN_KEY="",
            DEMAND_MODE="demo",
            MLFLOW_TRACKING_URI="",
        )
        backend = subprocess.Popen(
            [sys.executable, "-m", "stocksoon", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            with httpx.Client(base_url=url + "/api/v1/", trust_env=False, timeout=90) as c:
                for _ in range(120):
                    if backend.poll() is not None:
                        raise RuntimeError("API startup failed")
                    try:
                        if c.get("status").is_success:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(0.5)
                exercise(c)
        finally:
            backend.terminate()
            backend.wait(timeout=30)


def exercise(c):
    from stocksoon.data.demo import synthetic

    def submit(path, **data):
        response = c.post(path, json=data)
        response.raise_for_status()
        return response.json()

    def await_job(key):
        for _ in range(360):
            jobs = c.get("training", params={"dataset_id": key}).json()
            if jobs and jobs[0]["status"] in ("completed", "failed"):
                assert jobs[0]["status"] == "completed", jobs[0]
                return jobs[0]["data"]["model_id"]
            time.sleep(0.5)
        raise TimeoutError("Training timeout")

    def dataset(days):
        d = synthetic(2, 3, days=230)
        d = d[d.date < d.date.min() + pd.Timedelta(days=days)]
        return (
            c.post("datasets/upload", files={"file": (f"input{days}.csv", d.to_csv(index=False))})
            .raise_for_status()
            .json()["dataset_id"]
        )

    later = dataset(230)
    key = dataset(200)
    submit("training", dataset_id=key, models=["naive", "mean"])
    original = await_job(key)
    app = AppTest.from_file(str(Path("dashboard/app.py").resolve()), default_timeout=90)

    def check():
        app.run()
        assert not app.exception, [e.message for e in app.exception]
        assert not app.error, [e.value for e in app.error]

    def widget(kind, label):
        return next(w for w in getattr(app, kind) if w.label.startswith(label))

    def page(i):
        app.radio[0].set_value(app.radio[0].options[i])
        check()
        print("VIEW", app.title[0].value, flush=True)

    def action(label):
        widget("button", label).click()
        check()
        print("ACTION", label, flush=True)

    def choose(kind, label, v):
        widget(kind, label).set_value(v)
        check()
        print("INPUT", label, v, flush=True)

    check()
    assert len(app.metric) == 8
    page(2)
    choose("selectbox", "Product", "P002")
    choose("selectbox", "Store", "S02")
    choose("selectbox", "Category", "Produce")
    choose("date_input", "Period", (date(2023, 2, 1), date(2023, 3, 1)))
    assert len(app.get("plotly_chart")) >= 6
    page(3)
    choose("selectbox", "Product", "P002")
    choose("selectbox", "Store", "S02")
    for h in (7, 14, 28):
        choose("selectbox", "Forecast days", h)
        choose("selectbox", "Estimator", "weekly" if h == 7 else "naive")
        action("Generate forecast")
        assert len(app.dataframe[-1].value) == h
    page(4)
    assert app.expander and len(app.metric) == 4
    page(5)
    choose("checkbox", "Apply a common", True)
    choose("slider", "Lead time", 7)
    choose("slider", "Service target", 0.92)
    choose("number_input", "Stock on hand", 4)
    action("Calculate orders")
    assert app.dataframe[0].value.current_stock.eq(4).all()
    action("Simulate historical policies")
    assert len(app.dataframe[-1].value) == 2
    page(7)
    choose("selectbox", "Product", "P003")
    choose("selectbox", "Store", "S02")
    choose("number_input", "Future price", 15.0)
    choose("checkbox", "Planned promotion", True)
    choose("slider", "Lead time", 6)
    choose("slider", "Service target", 0.90)
    choose("number_input", "Stock on hand", 20)
    action("Compare scenarios")
    assert app.get("plotly_chart")
    page(6)
    choose("selectbox", "Dataset with observed", later)
    assert app.dataframe[1].value.observations.sum() > 0
    choose("selectbox", "Dataset with observed", key)
    action("Train candidate")
    candidate = await_job(key)
    assert candidate != original
    action("Refresh status")
    action("Promote ")
    assert c.get(f"models/{candidate}").json()["status"] == "champion"
    action("Roll back")
    assert c.get(f"models/{original}").json()["status"] == "champion"
    page(1)
    choose("selectbox", "Dataset", later)
    action("Train models")
    assert await_job(later)
    action("Generate demo data")
    assert app.metric[0].value == "43,800"
    choose("selectbox", "Dataset", key)
    page(0)
    assert len(app.metric) == 8
    print("DASHBOARD PASS")


if __name__ == "__main__":
    run()
