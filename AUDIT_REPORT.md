# StockSoon engineering audit

**31 December 2026 · Version 1.0.1 · Linux x86-64 · Python 3.12.16**

**Verdict — ready for a supervised portfolio demo.** The default synthetic benchmark reproduced independently. Two high-severity defects affected staggered product launches and duplicate training deliveries. Both have regression tests. The main statistical concerns are underprediction, lower-than-target interval coverage and a short evaluation period.

The review covered the supplied source tree, original tests, generated evidence, notebooks, automation and installation instructions. The original tree had no commit to identify the snapshot. File comparisons use a preserved copy of the starting source. Nothing was pushed to a remote.

## Results at a glance

| Check | Observed result |
|---|---|
| Original installation | Frozen lock in a new environment, 22 tests passed with a TestClient deprecation warning. Separate probes still reproduced defects. |
| Release installation | Fresh source copy, no inherited PYTHONPATH, frozen dev environment, 86 packages checked. Separate environment with optional extras passed dependency checks and imported all 30 discoverable StockSoon submodules. |
| Release tests | 37 passed in 69.91 s. 1,246 of 1,410 statements covered, **88.37%**. A second run with optional packages passed in 57.72 s. No existing assertions were relaxed. |
| Statistical verification | 235 metric comparisons per default run, maximum absolute difference 3.56 × 10⁻¹⁵ rounded upward. All 28 lead-specific radii and 3,360 predictions from two reloaded models matched. |
| Interfaces | All 33 documented HTTP operations on 32 paths had a successful request. Eight dashboard pages exercised in Chromium and application controls checked with Streamlit AppTest. |
| Infrastructure | SQLite and PostgreSQL migration cycles passed. A Redis-backed Celery worker trained a model with PostgreSQL persistence and local MLflow tracking. Docker unavailable. |

The coverage denominator is the Python package under `src/stocksoon`. The dashboard, migration scripts, notebooks, workflow and containers are outside it. See [per-module coverage](reports/demo/coverage.txt) and [independent results](reports/demo/independent_check.json).

## Findings, causes and corrections

Severity reflects the potential to change a forecasting decision, corrupt persisted state or mislead a reviewer. All rows describe changes in this release.

| Severity | Evidence and root cause | Correction and regression evidence |
|---|---|---|
| **High** | The full dataset supplied the product roster to historical forecasts. Products first observed after the forecast origin contributed zeros during recursion, changed training row budgets and entered backtest scoring. | In `features/panel.py` and `forecasting/backtest.py`, compute active membership at each cutoff, keep unknown outcomes missing, count valid observations and score eligible series only. A future-only launch previously changed day seven from 10 to 8.08961 and increased scored rows from 28 to 38. Both variants now give 10 and 28 rows. |
| **High** | Replaying one training job created two model versions. The worker began training without atomically claiming pending work. | `workers/jobs.py` conditionally transitions pending jobs to running and returns the existing result on completed replay. The same probe now yields one version. A worker crash can still leave a running job requiring recovery. |
| Medium | Partial evaluation windows, comparison estimators, individual products and repeated runs could distort monitoring. Elapsed time overstated new observations. | `monitoring/checks.py` counts observed dates and compares complete 28-day portfolio forecasts from the selected estimator once per origin. Tests cover comparison runs, incomplete matches and sparse dates. |
| Medium | Numeric date zero became 1970-01-01. CSV parsing discarded a legitimate NA identifier. One product could have conflicting categories across stores. | `data/ingest.py` and `service.py` preserve identifier text, enforce unambiguous dates and product categories, validate inputs and keep normalized codes on reload. Tests include leading zeros and missing identifiers. |
| Medium | A forecast starting on day two generated a 13-unit order. Duplicate errors and observations beyond the simulation cutoff could enter risk estimates. | `inventory/policy.py` requires consecutive leads starting at one and finite nonnegative demand, checks residual uniqueness and rejects future evidence in simulation. Added a hand-calculated example and invalid paths. |
| Medium | Concatenated residuals with repeated row labels failed during calibration. Invalid radii could produce nonsensical bounds. | `forecasting/metrics.py` aligns rows by position and validates levels and finite nonnegative radii. Repeated indices now give the same result as a fresh index. |
| Medium | Some request filters, unknown datasets and oversized decoded inputs lacked consistent checks. CLI parameters could reach training before failing. | `api/app.py`, `data/demo.py` and `__main__.py` validate dates, ranges, dataset references, Parquet metadata, generator sizes, models and trial counts. Updated OpenAPI and added negative HTTP tests. |
| Medium | Repeated array stacking copied the full growing history on each forecast day. Training retained unnecessary fold objects. | `features/panel.py` preallocates 56 days plus the horizon. `forecasting/pipeline.py` releases fold references. Vectorized zero counts, reduced database reads and moved repeated simulation work outside the loop. See timing below. |
| Medium | SHAP could describe a fitted model for a series actually forecast with the short-history fallback. Category filters could conflict and candidate selection lacked context. | Exclude fallback rows from tree explanations, identify the explained series, preserve evaluation profile data, and display coverage targets, candidate WAPE, dataset and empty-state information in `dashboard/app.py`. |
| Low | Generated configuration relied on default file permissions. Worker import depended on broker settings. | `scripts/setup_env.py` creates private files exclusively, mode 0600 on POSIX. An existing file survives a repeat invocation. The worker can import with local broker defaults. |
| Low | The test client warned about the HTTP transport. A redundant direct notebook dependency, stale documentation and gaps in CI reduced reproducibility. | Added the supported dev transport, removed direct nbconvert while retaining notebook tooling, refreshed the lock, added workflow checks, regenerated evidence and updated the guides. |

## Forecast validity

### Feature and chronology checks

The seed-42 generator produced 43,800 records across 20 products, three stores and 730 consecutive days. There were 56 input features. A shuffled four-series test uses distinct arithmetic sequences so that reading another product or store changes the expected value. For target day t, lag k equals the same series at t−k. Windows end at t−1.

- Recomputed lags 1, 7, 14, 21, 28 and 56, and the mean, population standard deviation, extremes, median and zero share for windows of 7, 14, 28 and 56 days. Tested 28-day group means, trend, normalized growth, price changes and relative price.
- Independently weighted the most recent 56 outcomes by 0.85 raised to their age, newest age zero. Checked the weekly sine and cosine identity. Missing post-launch dates are rejected at the panel boundary.
- At inference the next step reads earlier predictions. Unknown price stays at the prior value. Unspecified future promotion, holiday and event indicators default to zero. A supplied scenario plan must genuinely be known at the origin. Training uses observed historical covariates, so unexpected price changes can still hurt accuracy.
- Perturbed all final-window sales, prices, promotions and holiday flags in a separate two-model experiment. Validation scores, winner, interval radii, holdout forecasts and bounds stayed fixed. Holdout MAE changed as expected. The deployment model may use these outcomes only after evaluation.

| Last training date | Scored dates, inclusive | Use |
|---|---|---|
| 9 Sep 2024 | 10 Sep – 7 Oct | Validation 1 |
| 7 Oct 2024 | 8 Oct – 4 Nov | Validation 2 |
| 4 Nov 2024 | 5 Nov – 2 Dec | Validation 3 |
| 2 Dec 2024 | 3–30 Dec | Final evaluation of the selected configuration |
| 30 Dec 2024 | 31 Dec – 27 Jan 2025 | Deployment forecast with no measured outcomes |

Every validation model produced 5,040 predictions across the three expanding windows. Selection used pooled validation WAPE. The final test was excluded from selection, tuning and error-radius estimation. The default comparison used no hyperparameter search. Small tuning tests exercise the optional booster paths.

### Independent arithmetic and persistence

[The benchmark checker](scripts/verify_benchmark.py) reads the source snapshot and joins predictions to actuals by date, product and store. It reconstructs scaling denominators from earlier observations and recomputes the reported errors with independent arithmetic. The 235 checks cover seven metrics for eight pooled rows and 24 fold rows plus eleven holdout statistics. The same checker passed on both the original and repaired balanced panel. The launch defect required a staggered fixture to expose it.

| Method | Validation WAPE |
|---|---:|
| LightGBM | 25.12% |
| XGBoost | 25.22% |
| Random forest | 26.36% |
| Linear regression | 26.95% |
| Exponential smoothing | 28.19% |
| Seven-day moving mean | 31.75% |
| Weekly seasonal naive | 33.49% |
| Last observation | 35.07% |

WAPE is the sum of absolute errors divided by total actual sales on this positive-volume panel. LightGBM reduced validation WAPE by **24.98% relative** to weekly naive. Its 0.10 percentage point lead over XGBoost is too small to establish consistent superiority from three windows.

**Separate holdout** — 1,680 observations, WAPE 26.96%, MAE 7.092 units, RMSE 10.799 units and mean forecast minus actual −1.507 units. Reloading the pre-test and deployment models reproduced 1,680 predictions each within absolute tolerance 10⁻⁹. Use only trusted local model artifacts.

For each lead, the checker sorted 180 validation absolute errors and used zero-based index ceil(0.90 × 179) = 162. Lower bounds are clipped at zero. Mean interval width was 26.52 units and **86.49%** of holdout sales fell inside the nominal 90% bounds. The 3.51 percentage point shortfall remains visible. More rolling origins and calibration by demand volume are sensible next experiments. Retain fresh unseen data for evaluation after any changes.

### Inventory sanity check

With 20 on hand, eight on order and two backorders, position is 26. Forecast demand is six units daily. Lead time is four days and reviews occur every three days. Errors of −2, 0 and 2 have sample standard deviation two. At a 95% service target, z ≈ 1.64485.

| Quantity | Independent calculation |
|---|---|
| Lead-time buffer | 1.64485 × 2 × √4 = 6.58 |
| Reorder point | 4 × 6 + 6.58 = 30.58 |
| Order-up-to target | 7 × 6 + 1.64485 × 2 × √7 = 50.70 |
| Suggested order | Position is below the reorder point. Round 50.70 − 26 up to **25 units**. |

All 60 demo recommendations reproduced. The simulated forecast policy held 111.04 units on average versus 120.84 for the moving mean. Fill rate fell from 95.88% to 95.75%, and unmet units increased from 1,821 to 1,877. The square-root buffer assumes sufficiently independent daily errors. Neither the service target nor cost savings are guaranteed.

## Interfaces and operational checks

| Surface | Exercise and result |
|---|---|
| FastAPI | The HTTP test records successful method and route pairs against the live OpenAPI definition. Exercised data ingestion, exploration, inventory update, model lifecycle, single and batch forecasts, export, simulations, monitoring, promotion and rollback. Error checks include authorization, unsupported formats, missing IDs, bad dates, negative price, invalid models and insufficient history. The published schema matches the app. |
| Streamlit | Chromium loaded Executive overview, Exploratory analysis, Demand forecasting, Model performance, Inventory optimization, Model monitoring, What-if analysis and Data management. Expanded details and submitted forecasts, orders, scenarios, simulations and invalid and valid uploads. |
| Controls | AppTest used a separate live API and disposable store. Changed dataset, product, category, store, period, estimator, 7/14/28-day horizons, common policy, lead time, service target, on-hand stock, future price and promotion. Ran train, generate demo, select actuals, retrain, refresh, promote and roll back. Coverage is by application workflow. Arbitrary combinations, built-in chart toolbar actions and every browser/device remain unverified. |
| CSV and Parquet | Browser downloads contained 400 sample rows, 28 forecast rows and 60 inventory rows. The API export matched the returned frame. Valid Parquet round-tripped identifiers. Malformed, empty and missing-field inputs were rejected. |
| Database | On disposable SQLite and PostgreSQL 16.2 databases the upgrade, schema comparison, downgrade and re-upgrade succeeded. Nine integration and end-to-end tests passed on the PostgreSQL run. The later release checks use their own isolated resources. |
| Worker | Redis 6.2.14 and a Celery solo worker completed a two-estimator training request. Verified PostgreSQL completion, stored version and local SQLite-backed MLflow run `d441b2e661274eb999dbca03efe2cb1d`. Tested replay and failure paths separately. |
| Documentation | Rehearsed frozen installation, CLI flow and README launcher. Executed both notebooks' Python cells sequentially. The interactive Jupyter kernel and rendering remain unverified. |
| CI and Docker | Checked workflow syntax with action-validator, reviewed triggers, read-only permissions and local Python commands. Checked six Compose services, dependencies, health checks and loopback port bindings structurally. Added lock, Alembic and dashboard checks. Docker CLI and daemon were unavailable. Image build, Compose configuration through Docker, network startup and hosted GitHub Actions remain unverified. |

## Performance, dependencies and repository hygiene

On 60 series with 730 historical days, the weekly estimator forecast 28 days in **44.25 ms** median after the change versus **56.46 ms** before. One warm-up preceded seven timed calls per version. A separate tracemalloc call measured peak tracked allocation of 252,786 versus 1,181,268 bytes, down 78.6%. This measures the recursive forecast path only. It does not estimate total process memory, training cost or concurrent throughput. Full panel reshaping and tree fits remain potential bottlenecks at retail scale.

Ruff lint and formatting, frozen dependency checks and the lock check passed. Vulture at 85% confidence identified an unused callback argument, now marked intentionally unused. Deptry output was reconciled with package/import name differences, the dashboard, database drivers, CLI and optional dependencies. The dev environment is needed for tests. The full extra is needed for distributed workers. Static scans cannot prove all paths are reachable.

The secrets scan returned one high-entropy string. Inspection identified the Alembic revision in `migrations/versions/97ee230a91d5_initial.py`. No hardcoded live credential was found in the reviewed release files. Independent reruns reproduced the headline results, holdout predictions and simulated policy comparison. Host timings and generated IDs are expected to vary. Source figures use generated data. The archive excludes local configuration, databases, environments, Git metadata and executable model artifacts.

## Commands and reproduction

These are the principal commands executed, consolidated for a fresh extracted copy. Use a new shell with no inherited database settings and an empty runtime directory. The release suite also ran in a separate dev-only environment. Python 3.12 and uv 0.13.15 were used.

```bash
uv lock --check
uv sync --frozen --python 3.12 --extra dev --extra explain --extra full --extra lab
source .venv/bin/activate
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MPLBACKEND=Agg
uv pip check
python - <<'PY'
import stocksoon, importlib, pkgutil
modules = list(pkgutil.walk_packages(stocksoon.__path__, "stocksoon."))
for mod in modules:
    importlib.import_module(mod.name)
print(len(modules))
PY
ruff check .
ruff format --check .
python -m pytest -q --cov=stocksoon --cov-report=term-missing --cov-report=xml --cov-fail-under=80
alembic upgrade head
alembic check
python -m stocksoon generate-data
python -m stocksoon train
python -m stocksoon evaluate
for h in 7 14 28
do
    python -m stocksoon forecast --horizon "$h"
done
python -m stocksoon inventory
python -m stocksoon monitor
python scripts/verify_benchmark.py runtime/*.parquet "$(dirname runtime/*/report.json)"
python scripts/check_notebooks.py
python scripts/audit_dashboard.py
```

The wildcard check assumes exactly one default dataset and one trained version. In a populated runtime, pass the matching Parquet file and model directory explicitly. The service checks used separate environments. The README browser run used `uv sync --frozen --extra explain` followed by `uv run --frozen --extra explain python -m stocksoon demo`. The smaller CI smoke run used `python -m stocksoon generate-data --stores 1 --products 3 --days 200` and `python -m stocksoon train --models weekly linear lightgbm`.

Additional checks used `alembic downgrade base` **only on disposable databases**, followed by `alembic upgrade head` and `alembic check`. PostgreSQL testing set DATABASE_URL and TEST_DATABASE_URL to a local empty database and ran `python -m pytest -q tests/integration tests/end_to_end`. With the full-mode service variables configured, `celery -A stocksoon.workers.tasks:app worker --pool=solo --loglevel=info` processed a submitted job. Review tools included `action-validator .github/workflows/ci.yml`, `vulture src dashboard --min-confidence 85`, `deptry src` and `detect-secrets scan --all-files`. These external audit tools are separate from runtime requirements.

## Hiring review and remaining limits

| Fresher role | Interview evidence | Best next improvement |
|---|---|---|
| ML Engineering | Strongest fit. Explain why a product first seen next week changed today's forecast, then demonstrate the regression test, time split and model reload check. | Measure runtime, accuracy and calibration over more origins on real data. Add alerting for stale worker claims. |
| Data Science | A credible comparison with simple baselines, explicit signed bias, uncertainty and service trade-offs. | Segment errors by sales volume and intermittency. Estimate variability across time windows before ranking the two leading trees. |
| Python Backend | API contracts, migrations, validation, persisted jobs, promotion and rollback show practical engineering. | Demonstrate concurrent worker recovery and a tested container deployment before claiming operational readiness. |

**Suggested résumé line** — Evaluated eight forecasting methods on 43,800 synthetic retail observations using three expanding windows. Achieved 25.12% validation WAPE versus 33.49% for weekly naive and 26.96% WAPE on a separate 28-day holdout.

The original audit tested M5 conversion with a small fixture. See the [subsequent M5 evaluation](docs/m5.md) for results on the competition data. The original audit did not cover production traffic, unexpected worker termination, multi-tenant access, hosted services, Windows, macOS or other Python versions. The local demo provides no evidence of real customer savings or competition performance.

## Files modified or added

The following paths differ from the starting source copy, including regenerated evidence. Identical regenerated files are omitted.

- `.github/workflows/ci.yml`
- `AUDIT_REPORT.md`
- `CHANGELOG.md`
- `StockSoon_Start_Here.md`
- `PROJECT_STATUS.md`
- `README.md`
- `dashboard/app.py`
- `docs/api.md`
- `docs/architecture.md`
- `docs/dataset.md`
- `docs/feature_engineering.md`
- `docs/forecasting_methodology.md`
- `docs/monitoring.md`
- `docs/openapi.json`
- `docs/resume_points.md`
- `pyproject.toml`
- `reports/demo/comparison.csv`
- `reports/demo/coverage.txt`
- `reports/demo/folds.csv`
- `reports/demo/importance.json`
- `reports/demo/independent_check.json`
- `reports/demo/report.json`
- `scripts/audit_dashboard.py`
- `scripts/setup_env.py`
- `scripts/verify_benchmark.py`
- `src/stocksoon/__main__.py`
- `src/stocksoon/api/app.py`
- `src/stocksoon/data/demo.py`
- `src/stocksoon/data/eda.py`
- `src/stocksoon/data/ingest.py`
- `src/stocksoon/database/repository.py`
- `src/stocksoon/database/schema.py`
- `src/stocksoon/features/panel.py`
- `src/stocksoon/forecasting/backtest.py`
- `src/stocksoon/forecasting/metrics.py`
- `src/stocksoon/forecasting/pipeline.py`
- `src/stocksoon/inventory/policy.py`
- `src/stocksoon/monitoring/checks.py`
- `src/stocksoon/service.py`
- `src/stocksoon/workers/jobs.py`
- `src/stocksoon/workers/tasks.py`
- `tests/end_to_end/test_api.py`
- `tests/integration/test_regressions.py`
- `tests/integration/test_release.py`
- `tests/unit/test_audit.py`
- `uv.lock`
