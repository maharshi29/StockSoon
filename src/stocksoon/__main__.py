"""Command line entry points. Run from the repository root."""

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

from stocksoon import service
from stocksoon.bootstrap import bootstrap
from stocksoon.data.demo import synthetic
from stocksoon.data.ingest import m5, read_file
from stocksoon.database import repository as repo
from stocksoon.database import schema as db
from stocksoon.models.estimators import NAMES
from stocksoon.monitoring.checks import monitor
from stocksoon.settings import ROOT
from stocksoon.workers.jobs import submit


def serve():
    import uvicorn

    uvicorn.run("stocksoon.api.app:app", host="127.0.0.1", port=int(os.getenv("API_PORT", "8000")))


def dashboard_port():
    if port := os.getenv("UI_PORT"):
        return port
    # Windows can reserve a whole range of ports around Streamlit's default.
    for port in (8501, 8601):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return str(port)
    raise RuntimeError("Dashboard ports 8501 and 8601 unavailable. Set UI_PORT.")


def demo():
    bootstrap()
    port = os.getenv("API_PORT", "8000")
    url = f"http://127.0.0.1:{port}"
    try:
        httpx.get(url + "/health", timeout=1, trust_env=False)
        raise RuntimeError("API port occupied. Change API_PORT.")
    except httpx.TransportError:
        pass
    server = subprocess.Popen([sys.executable, "-m", "stocksoon", "serve"])
    try:
        for _ in range(120):
            if server.poll() is not None:
                raise RuntimeError("Could not start API")
            try:
                if httpx.get(url + "/ready", timeout=1, trust_env=False).is_success:
                    break
            except httpx.TransportError:
                pass
            time.sleep(0.5)
        else:
            raise RuntimeError("API not ready")
        print("Swagger", url + "/docs", flush=True)
        ui_port = dashboard_port()
        print(f"Dashboard http://127.0.0.1:{ui_port}", flush=True)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "dashboard/app.py",
                "--server.address=127.0.0.1",
                "--server.port=" + ui_port,
                "--server.headless=true",
            ],
            env={**os.environ, "API_URL": url},
            check=True,
        )
    finally:
        server.terminate()
        server.wait()


def main():
    parser = argparse.ArgumentParser(description="StockSoon retail planning")
    parser.add_argument(
        "command",
        choices=[
            "demo",
            "bootstrap",
            "generate-data",
            "prepare-data",
            "train",
            "evaluate",
            "forecast",
            "inventory",
            "monitor",
            "serve",
        ],
    )
    parser.add_argument("--dataset")
    parser.add_argument("--actual-id")
    parser.add_argument("--input", type=Path)
    parser.add_argument("--m5", type=Path)
    parser.add_argument("--size", choices=["small", "medium", "full"], default="small")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--chunk", type=int, default=64)
    parser.add_argument("--horizon", type=int, choices=(7, 14, 28), default=28)
    parser.add_argument("--trials", type=int)
    parser.add_argument("--models", nargs="+", choices=NAMES)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--days", type=int, default=730)
    parser.add_argument("--stores", type=int, default=3)
    parser.add_argument("--products", type=int, default=20)
    a = parser.parse_args()
    if (
        min(a.stores, a.products, a.days, a.chunk) < 1
        or a.seed < 0
        or (a.limit is not None and a.limit < 1)
    ):
        parser.error("Expected positive counts and a non-negative seed")
    if a.trials is not None and not 0 <= a.trials <= 50:
        parser.error("Choose between 0 and 50 trials")
    cmd = a.command
    if cmd == "serve":
        return serve()
    if cmd == "demo":
        return demo()
    if cmd == "bootstrap":
        print(bootstrap())
        return
    db.init()
    if cmd == "generate-data":
        df = synthetic(a.stores, a.products, days=a.days, seed=a.seed)
        df.to_csv(ROOT / "sample.csv", index=False)
        print(repo.ingest(df))
        return
    if cmd == "prepare-data":
        if a.m5:
            for path in m5(a.m5, ROOT / "m5", a.size, a.limit, a.chunk):
                print(path, repo.ingest(read_file(path), path.name, "m5"), flush=True)
        else:
            path = a.input or ROOT / "sample.csv"
            if not path.exists():
                if a.input:
                    parser.error("File missing")
                synthetic().to_csv(path, index=False)
            print(repo.ingest(read_file(path), path.name, "csv/parquet"))
        return
    data = db.rows(db.datasets, 1)
    if not a.dataset and not data:
        parser.error("Run generate-data or prepare-data first")
    key = a.dataset or data[0]["id"]
    if cmd == "train":
        job = submit(
            key,
            {k: v for k, v in vars(a).items() if k in ["models", "trials"] and v is not None},
            sync=True,
        )
        print(db.get(db.jobs, job))
    if cmd == "evaluate":
        report = service.champion(key)["data"]
        print(json.dumps({k: report[k] for k in ["validation", "test"]}, indent=2))
    if cmd in ("forecast", "inventory"):
        run, f = service.make_forecast(key, 28 if cmd == "inventory" else a.horizon)
        out = ROOT / f"{cmd}-{run}.csv"
        if cmd == "inventory":
            import pandas as pd

            f = pd.DataFrame(service.orders(run))
        f.to_csv(out, index=False)
        print(out)
    if cmd == "monitor":
        print(json.dumps(monitor(key, a.actual_id), indent=2))


if __name__ == "__main__":
    main()
