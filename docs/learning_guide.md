# Learn StockSoon from the source

Read this with the project open. Use an activated environment in the repository root. Run the demo once, then follow one product through training, forecasting, ordering and monitoring. A useful habit is to write down which observations exist at every decision time.

## 1. From a terminal to two services

**Files** · `pyproject.toml`, `src/stocksoon/__main__.py`, `src/stocksoon/bootstrap.py` and `src/stocksoon/settings.py`

Python resolves `python -m stocksoon` to the installed package's __main__ module. Setuptools discovers packages inside src. The editable install links those packages to the working tree. The lock fixes dependency versions. The module reads environment settings and the training defaults, then argparse chooses a command.

Run `python -m stocksoon bootstrap`. It initializes tables, searches for the default synthetic panel and submits training synchronously only if a champion is missing. The output is a dataset ID. `demo()` adds an API subprocess, waits for its readiness query, then runs Streamlit. If an address is occupied, change its port. If configuration is missing, check the working directory.

**Interview checkpoint.** Explain why readiness can fail while liveness succeeds. Liveness says the process responds. Readiness checks a dependency the application needs.

## 2. From rows to a reliable calendar

**Files** · `src/stocksoon/data/demo.py`, `src/stocksoon/data/ingest.py` and `src/stocksoon/data/eda.py`

`synthetic` combines weekly and annual seasonality, price sensitivity, trend and promotions, then samples integer units with a seeded generator. It injects intermittent zeros. `simulate_inventory` produces a separate planning record. `read_file` parses CSV or Parquet. `validate` checks keys, quantities and dates and returns a normalized frame and quality report.

```python
from stocksoon.data.demo import synthetic
from stocksoon.data.ingest import validate
from stocksoon.data.eda import summaries

df, quality = validate(synthetic())
print(quality["rows"], quality["missing_dates"])
print(summaries(df)["volatility"].head())
```

For M5, wide columns such as d_1 are day identifiers. `m5` first limits the item-store rows, melts the daily columns, aligns dates using the calendar and joins prices by week, product and store. A missing quote stays missing in storage. Large chunks consume memory, especially when the wide rows become long.

**Exercise.** Remove one day inside a series and validate again. The default rejection prevents yesterday's row from becoming the value for two days ago. Decide whether a gap represents store closure, reporting failure or a true zero before choosing a policy.

## 3. Convert history into supervised examples

**File** · `src/stocksoon/features/panel.py`

`Panel` turns sales into a matrix. Row t is a date and column j is a specific item in a store. For a label on day t, `step` receives only sales rows before t. One example has many predictors and one scalar label. `training` stacks these examples across dates and series.

```python
from stocksoon.features.panel import Panel
from stocksoon.forecasting.backtest import origins

panel = Panel(df)
end = origins(len(panel.dates))[0]
X, y = panel.training(end)
print(X.iloc[0][["lag_1", "lag_7", "mean_7", "ewma"]])
print(y.iloc[0], panel.y[56, 0])
assert X.lag_7.iloc[0] == panel.y[49, 0]
```

The first possible label has index 56. Its weekly lag is index 49. The 7-day mean uses indices 49 through 55 inclusive. A rolling statistic computed on a column containing the label would leak it. The panel's slice enforces the shift. Product, store and category averages also stop strictly before the target. Periodic sine and cosine features give nearby positions to Sunday and Monday. The [feature dictionary](feature_engineering.md) covers every column.

Historical offers are available for constructing fitting examples. A future offer is only available if provided. Backtests deliberately withhold the held-out price and promotion rows. Spikes on unannounced promotions can cause negative bias. Examine tests/unit/test_features.py and test_edges.py. They mutate future observations and compare earlier results. A forward fill is safe only within an ordered series. Backward fill can expose future quotes.

## 4. Learn the competitors

**File** · `src/stocksoon/models/estimators.py`

Call `Model(name).fit(X, y, history)` to get an estimator with a fixed column contract. Start with weekly naive. It reads lag_7 directly. Linear regression learns additive effects. The scaler learns means and variances from X inside the training boundary. Equalities among calendar columns and overlapping lags can make individual coefficients unstable.

A regression tree asks questions such as whether the recent median is below a threshold, then predicts a number at each leaf. Random forests average many partially decorrelated trees. Gradient boosting fits successive trees that correct current errors. Smaller learning rates usually require more trees. Deep trees and small leaves can fit noise.

LightGBM bins values and typically expands the leaf with the largest gain. The project caps depth and makes the number of leaves tunable. XGBoost's histogram implementation evaluates split candidates using gradient statistics with regularization. Its depth and minimum child weight constrain complexity. Neither model automatically understands date order. The feature panel and split procedure provide that structure. ETS instead maintains a local level and additive seasonal pattern.

```python
from stocksoon.models.estimators import Model

weekly = Model("weekly").fit(X, y, panel.y[:end])
path = panel.future(weekly, end, 14)
assert path.shape == (14, 60)
assert (path[:7] == path[7:]).all()
```

**Common failure.** A model trained on one feature order can produce plausible wrong numbers after columns are rearranged. Prediction checks the saved column list. Load only artifacts from your own trusted run directory because joblib can execute code.

## 5. Backtesting, optimization and persistence

**Files** · `src/stocksoon/forecasting/backtest.py`, `metrics.py` and `pipeline.py` in the same directory

`origins` yields exclusive training boundaries. `evaluate` fits using a training matrix, asks for 28 days and only then attaches actuals. Recursive prediction updates every series after a day's vector is complete. Updating a single product first and immediately recalculating group means would introduce an order dependency. Errors can accumulate because estimates feed later features.

Run `python -m stocksoon train --models linear lightgbm xgboost --trials 2` after preparing a dataset. `tune` gives Optuna an objective equal to validation WAPE pooled across the three windows. Optuna suggests parameters such as depth, learning rate and regularization. Trial limits and timeouts bound compute. The test set plays no part in this search. The best validation score can still be optimistic because many configurations were compared.

`train` ranks the candidates, builds residual radii, refits the selected configuration on all pre-test observations and scores once. It persists the evaluation artifact before fitting a new deployment copy on all dates. The latter includes the former holdout and cannot honestly be evaluated on that same holdout. `forecast` reloads an allowed estimator and uses the selected horizon's bounds.

**Exercise.** Read reports/demo/folds.csv. Compare WAPE between the highest and lowest folds for LightGBM. Then compare low-volume items using validation_groups.csv. The overall score weights large items heavily. An apparently excellent aggregate can hide poor performance on intermittent items.

## 6. Measure error and explain a forecast

**Files** · `src/stocksoon/forecasting/metrics.py` and `src/stocksoon/models/estimators.py`

Suppose two actuals are 10 and 30, while predictions are 8 and 36. Errors are −2 and +6. MAE is 4, bias is +2 and WAPE is 8/40 = 20%. RMSE is √20. The sign matters when stockouts are costly. A zero denominator has no meaningful percentage. The code returns null where necessary.

`calibration` groups absolute validation errors by lead day. A point forecast of 12 and a radius of 15 yield bounds of 0 and 27. The lower end cannot go below zero. Wide intervals can have high coverage with low practical value, so measure both. The 90% demo target fell short by about 3.51 percentage points.

`Model.importance` reads global importance from a fitted model. With the explain extra installed, TreeSHAP decomposes a tree prediction into a baseline and signed feature contributions. Averaging absolute magnitudes summarizes importance but removes direction. Inspect `reports/demo/importance.json` for features and first_series. Raw tree output can differ from the clipped prediction. Correlated lags share signal and their attributions can shift. A positive contribution for a promotion does not establish a causal effect.

## 7. Make an order decision

**Files** · `src/stocksoon/inventory/policy.py` and `src/stocksoon/service.py`

`service.orders` finds the stored path, current inventory and the matching validation errors. `buffer` estimates a safety allowance. `recommend` adds expected protection demand and subtracts inventory position. Rounding occurs at order time. Run `python -m stocksoon inventory` and inspect the CSV in runtime. Compare position, target and order on one row.

`simulate` freezes both forecasts at the test origin, receives arriving orders, reviews inventory on a schedule, then consumes the actual demand for that day. The simulation uses identical initial conditions. Knowing a future stockout when ordering would leak information even with a valid model. Read [the historical comparison](inventory_optimization.md) and explain why improving forecast error alone does not guarantee a better fill rate.

## 8. Follow a web request and database transaction

**Files** · `src/stocksoon/api/app.py`, `api/contracts.py`, `api/client.py`, `database/schema.py`, `database/repository.py` and `dashboard/app.py`

Streamlit reruns the view script on widget changes. A button triggers an HTTP request. The reusable client sends JSON to FastAPI, and the router uses Pydantic constraints such as Literal[7, 14, 28]. FastAPI dependencies implement shared pagination and authorization. Enter 9 as a horizon using an HTTP client to see a 422. The server should reject the body before expensive prediction.

SQLAlchemy Core represents tables as Python objects. The engine manages database connections. An insert uses bound parameters and an explicit transaction. A failure in the value rows rolls back the forecast header too. The repository uses convenient JSON fields for reports and normalized keys for traceability. `read_run` reconstructs the frame in date and series order. `GET /api/v1/forecasts/{id}/export` serializes that saved frame.

**Exercise.** Run `pytest -q tests/end_to_end`. Follow test_flow through upload, status polling, prediction, CSV download and promotion. Compare the JSON returned by the API with the screenshot without editing any UI calculations.

## 9. Run jobs and maintain models

**Files** · `src/stocksoon/workers/jobs.py`, `workers/tasks.py`, `monitoring/checks.py`, `docker-compose.yml` and `.github/workflows/ci.yml`

`submit` writes a pending job. In local mode a thread handles it. In full mode Redis transports the ID and Celery executes the training task in a separate worker. Only the small ID travels through the broker. `execute` changes the job state, reads the shared snapshot, writes artifacts and registers results. `track` sends parameters, metrics and files to MLflow. A tracking outage leaves a warning and local artifacts. A worker crash is a different failure and may require manual recovery.

`monitor` compares recent distributions with a reference. PSI compares binned proportions and KS compares empirical cumulative distributions. Neither alone proves that forecast quality declined. `performance` joins realized outcomes only. `promote` gates the candidate by validation and archives the old version for rollback. A stale model and fresh errors are reasons to investigate before retraining.

Compose defines backend, dashboard, database, queue, worker and tracking services. Inside containers service names resolve to other containers, while localhost means the current container. Persistent volumes preserve state. CI uses a clean Python setup, frozen dependencies, Ruff, pytest, coverage, a small synthetic pipeline and configuration validation. The main-branch workflow also requests a Docker build. Read [deployment](deployment.md) for setup and [verification](verification.md) for checks actually run.

Continue with the [30-day roadmap](roadmap.md) and [interview questions](interview_questions.md).
