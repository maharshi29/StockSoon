# Run and deploy

## Install the local demo

Use an extracted checkout and start in the directory containing `pyproject.toml`. Python 3.12 is the tested version. The project declares 3.11 through 3.13. Installation needs access to package downloads. The local demo uses simulated data and SQLite. Swagger UI may need a browser connection to load its assets.

The steps below create an isolated tool environment for uv and a separate project environment in `.venv`. If uv 0.13.15 is already available, the two commands in the [quick start](../README.md#quick-start) are sufficient.

## Windows

Install Python 3.12 with the Python launcher. In PowerShell, use the executable paths directly so no activation policy change is required.

```powershell
py -3.12 -m venv .venv-tools
.\.venv-tools\Scripts\python.exe -m pip install uv==0.13.15
.\.venv-tools\Scripts\uv.exe sync --frozen --python 3.12 --extra explain
.\.venv\Scripts\python.exe -m stocksoon demo
```

## macOS

Use a native Python 3.12 build for your Mac. If the tree libraries report a missing OpenMP runtime, install it with `brew install libomp` using Homebrew for the same processor architecture.

```bash
python3.12 -m venv .venv-tools
.venv-tools/bin/python -m pip install uv==0.13.15
.venv-tools/bin/uv sync --frozen --python 3.12 --extra explain
.venv/bin/python -m stocksoon demo
```

## Linux

Use Python 3.12 with venv support. On Debian or Ubuntu, install the matching Python venv package if unavailable, and `libgomp1` if the tree libraries report a missing OpenMP runtime.

```bash
python3.12 -m venv .venv-tools
.venv-tools/bin/python -m pip install uv==0.13.15
.venv-tools/bin/uv sync --frozen --python 3.12 --extra explain
.venv/bin/python -m stocksoon demo
```

## After launch

Open the [dashboard](http://127.0.0.1:8501) and check [API readiness](http://127.0.0.1:8000/ready). Leave the terminal open. Stop both services with Ctrl+C. On the next visit, repeat only the last command for your platform. Linux x86-64 was exercised. Windows and macOS commands are provided for local verification.

For commands elsewhere in the documentation, use the project interpreter or activate `.venv`. Replace `uv` with the tool path above if needed. To install without uv in an existing isolated environment, use `python -m pip install -e ".[explain,dev]"`. That approach resolves dependency ranges afresh.

A fresh DEMAND_HOME isolates storage, for example `export DEMAND_HOME=runtime_second` or `$env:DEMAND_HOME="runtime_second"`. Full mode is selected by DEMAND_MODE=full and requires an ADMIN_KEY of 20 or more characters. Use the secret generator for local Compose. The optional dev, lab, explain and full extras can be combined. Start separate services with `python -m stocksoon serve` and `python -m streamlit run dashboard/app.py --server.address 127.0.0.1` after `python -m stocksoon bootstrap`.

## Full application

```bash
python scripts/setup_env.py
docker compose config --quiet
docker compose up --build
```

The first command creates a new private .env with random hex keys and refuses to overwrite one. If you already have a private file, supply POSTGRES_PASSWORD using URL-safe hex and ADMIN_KEY. Do not expose these values in screenshots or logs. Docker uses one common application image, installs the full and explain extras and runs the application as an unprivileged user. PostgreSQL and Redis have internal-only ports. Volumes persist the database, queue, tracking and shared model files. Backend startup waits on dependencies, runs migrations and bootstraps sales and a champion. The worker and dashboard wait for readiness. First startup can take several minutes.

Open [Streamlit](http://127.0.0.1:8501), [Swagger](http://127.0.0.1:8000/docs) and [MLflow](http://127.0.0.1:5000). On the tracking page choose StockSoon, open a run, compare metrics and inspect the artifacts. Runtime reports include feature names, tuning results and fitted parameters. If Git is available during local training the run also has a commit tag. Failures during tracking leave a local artifact and warning. Compose requires a healthy tracking service on initial startup.

Use `docker compose ps`, `docker compose logs backend worker` and `docker compose down`. Keep named volumes for reuse. Never expose the admin-enabled Streamlit process, Redis, MLflow or the database to untrusted clients. Use authentication, transport security, audit controls, resource limits and private backups before external deployment. The individual service integrations were exercised locally. The Docker image and Compose startup still require a Docker host.

## Local tracking without containers

With the full extra installed set MLFLOW_TRACKING_URI to `sqlite:///runtime/mlflow.db` and launch a new training job. Run `mlflow ui --backend-store-uri sqlite:///runtime/mlflow.db --host 127.0.0.1 --port 5000` from the same directory. Track only data you are authorized to store. Generated artifacts can include observed sales.
