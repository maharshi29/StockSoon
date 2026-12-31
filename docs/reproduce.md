# Reproduce the synthetic benchmark

Use a clean checkout from [the platform guide](deployment.md) with the launcher stopped. Start in the repository root. Keep `DATABASE_URL`, `TEST_DATABASE_URL`, `MLFLOW_TRACKING_URI` and `DEMAND_MODE` unset and use a new `DEMAND_HOME`. A local `.env` may supply these variables. Keep existing data separate. No private model files ship with the project.

## Prepare the environment

```bash
uv lock --check
uv sync --frozen --python 3.12 --extra dev --extra explain
```

On Linux or macOS, activate the environment and select an unused directory.

```bash
source .venv/bin/activate
export DEMAND_HOME=runtime_rebuild
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MPLBACKEND=Agg
```

In Windows PowerShell, use the equivalent settings. If activation is disabled, run `.\.venv\Scripts\python.exe` in place of `python` and use the executables in that same folder.

```powershell
.\.venv\Scripts\Activate.ps1
$env:DEMAND_HOME = "runtime_rebuild"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "2"
$env:MPLBACKEND = "Agg"
```

## Fit and score

The commands below assume that the new folder contains no earlier dataset or training job. The defaults in [the configuration](../configs/defaults.toml) include the eight competitors. The [generator](../src/stocksoon/data/demo.py) uses seed 42. Training performs the chronological evaluation. The evaluate command displays the registered champion's results.

```bash
uv pip check
alembic upgrade head
alembic check
python -m stocksoon generate-data
python -m stocksoon train
python -m stocksoon evaluate
python -m stocksoon forecast --horizon 28
python -m stocksoon inventory
python -m stocksoon monitor
```

For a different experiment, select a fresh directory or pass `--dataset ID` explicitly. The CLI otherwise selects the most recent snapshot. Further training on an existing champion's snapshot creates a candidate. For custom sales see [input requirements](dataset.md).

## Independently verify the outputs

Use the following Python in the same environment. It requires exactly one snapshot and model version. The checker loads joblib objects and must only run against trusted local files.

```python
from pathlib import Path
import os
import subprocess
import sys

root = Path(os.environ["DEMAND_HOME"])
(snapshot,) = root.glob("*.parquet")
(report,) = root.glob("*/report.json")
subprocess.run(
    [sys.executable, "scripts/verify_benchmark.py", str(snapshot), str(report.parent)],
    check=True,
)
```

Compare with the [saved checker output](../reports/demo/independent_check.json). The checker joins observations to prediction rows, rebuilds weekly scaling denominators from each training window and recomputes 235 metric values. It compares 28 lead-specific error radii and predictions from the pre-test and final fits. Forecast replay shares the application's feature builder. The [feature tests](../tests/unit/test_audit.py) independently check the arithmetic and perturb holdout data.

To regenerate the policy comparison, use the same project interpreter from the root after training. The [reference output](../reports/demo/simulation.json) uses the original simulated stock policy.

```python
import json
from stocksoon.database import schema as db
from stocksoon.service import simulation

dataset = db.rows(db.datasets, 1)[0]["id"]
print(json.dumps(simulation(dataset), indent=2))
```

Compare rows by product, store and date. Snapshot IDs, model IDs, wall time and memory depend on the run. Threading and numeric libraries can change floating-point values. Keep the checked-in evidence unchanged when running experiments.

## Quality checks

Use a disposable database for tests. The release suite contains database setup and teardown.

```bash
python scripts/check_docs.py
ruff check .
ruff format --check .
python -m pytest -q --cov=stocksoon --cov-report=term-missing --cov-fail-under=80
python scripts/audit_dashboard.py
python scripts/check_notebooks.py
```

For interactive notebooks, install the lab extra with `uv run --frozen --extra lab jupyter lab`. The headless check runs trusted Python cells in order. It does not test rendering in a Jupyter kernel.
