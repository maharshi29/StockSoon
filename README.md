# StockSoon · Retail demand forecasting

![Python 3.12](docs/badges/python.svg) ![LightGBM 4.7.0](docs/badges/lightgbm.svg) ![XGBoost 3.5.0](docs/badges/xgboost.svg) ![FastAPI 0.170.8](docs/badges/fastapi.svg) ![Streamlit 1.69.0](docs/badges/streamlit.svg) [![MIT license](docs/badges/license.svg)](LICENSE)

StockSoon forecasts daily sales by product and store, estimates uncertainty and recommends order quantities. On Walmart’s **M5 Forecasting – Accuracy** dataset, StockSoon trained one LightGBM model per store and reduced total absolute forecast error by **12.68%** compared with repeating the previous week’s sales.

[M5 results](#walmart-m5-evaluation) · [Quick start](#quick-start) · [Dashboard](docs/dashboard.md) · [Synthetic demo](#model-comparison) · [Source code](src/stocksoon)

## Walmart M5 evaluation

StockSoon processed **59,181,090 daily sales records** covering 3,049 products at 10 stores over 1,941 days. It forecast all 30,490 product-store pairs for May 23 through June 19, 2016, then compared the **853,720 forecasts** with the released sales figures.

| Method | WAPE ↓ | MAE in units ↓ | RMSE in units ↓ |
|---|---:|---:|---:|
| **LightGBM per store** | **79.98%** | **1.1514** | **2.4153** |
| Repeat the last seven days four times | 91.59% | 1.3187 | 2.9311 |

**Training window.** Each of the ten models used the final 88 days through May 22. The first 56 days supplied lag and rolling features. The remaining 32 days supplied 97,568 training examples per store, within the 100,000-row limit. Each model used its earlier predictions to forecast later days.

**Reading the scores.** Weighted absolute percentage error (WAPE) divides total absolute error by total observed sales. Lower is better. These scores measure individual product-store pairs. The official M5 leaderboard used a different metric, WRMSSE, across multiple levels of aggregation.

[Methodology and data sources](docs/m5.md) · [Aggregate results](docs/m5_results.json) · [Training and evaluation script](scripts/m5_evaluation.py)

## Quick start

Install Python 3.12 and uv. Open a terminal in the folder containing `pyproject.toml` and set up the environment.

```bash
uv sync --frozen --python 3.12 --extra explain
```

### Reproduce the M5 evaluation

Follow the [M5 download instructions](docs/m5.md#reproduce-the-run) to place `calendar.csv`, `sell_prices.csv`, `sales_train_evaluation.csv` and `sales_test_evaluation.csv` in `data/raw/m5/`. Git tracks only the empty folder placeholders. The data files and trained models stay local.

```bash
uv run --frozen --extra explain python scripts/m5_evaluation.py prepare
uv run --frozen --extra explain python scripts/m5_evaluation.py forecast
```

`prepare` joins the sales, calendar and weekly prices. `forecast` trains the ten models, saves their predictions and scores them against the held-out sales. Compare `data/processed/m5/evaluation.json` with the [published scores](docs/m5_results.json).

### Explore M5 in the dashboard

After `prepare`, run these commands and select **M5 Walmart - 7 products x 10 stores** in the sidebar.

```bash
uv run --frozen --extra explain python scripts/m5_evaluation.py dashboard
uv run --frozen --extra explain python -m stocksoon demo
```

The dashboard uses **135,870 real sales records** for one product from each of seven departments across all ten stores. It compares eight models on those 70 series. In the recorded run, exponential smoothing won validation and scored **108.35% WAPE** on April 25 through May 22, 2016. The smaller sample and earlier test period make this score unsuitable for direct comparison with the full M5 evaluation. Inventory and supplier assumptions are simulated.

### Run without downloading M5

For a self-contained example, run just the following command after environment setup. On a fresh checkout it generates synthetic sales, fits the models and starts both services. Subsequent runs reuse the saved model.

```bash
uv run --frozen --extra explain python -m stocksoon demo
```

For either dashboard option, keep the terminal open and visit the [dashboard](http://127.0.0.1:8501) or [interactive API](http://127.0.0.1:8000/docs). Press Ctrl+C to stop.

**Keep the demo local.** It allows writes without a key by default. Keep private files under `runtime/` and review [deployment precautions](docs/deployment.md#full-application) before sharing access.

If port 8501 is unavailable, the demo tries [port 8601](http://127.0.0.1:8601). The terminal prints the selected dashboard URL. Set `UI_PORT` to choose a specific port.

[Windows setup](docs/deployment.md#windows) · [macOS setup](docs/deployment.md#macos) · [Linux setup](docs/deployment.md#linux) · [Troubleshooting](docs/troubleshooting.md)

## Model comparison

The **synthetic demo** compares eight methods on 43,800 generated sales records covering 20 products across three stores over 730 days. Each model made 5,040 validation forecasts across three successive 28-day windows.

![Synthetic demo with daily sales through December 2024 and a dashed 28-day forecast](docs/images/overview.png)

**Try one decision.** Select the synthetic demo dataset. In **Demand forecasting**, select `P002` and `S01`, choose 28 days and generate the forecast. In **Inventory optimization**, calculate orders with the default policy. The [saved example](reports/demo/inventory.csv) has 69 units on hand, 63 on order and three backordered. Its position is 129 units. The nine-day target is 192.66 units, so the recommendation rounds up to **64 units**.

| Model | Validation WAPE | MAE, units | RMSE, units |
|---|---:|---:|---:|
| **LightGBM** | **25.12%** | **6.422** | **9.752** |
| XGBoost | 25.22% | 6.448 | 9.823 |
| Random forest | 26.36% | 6.740 | 10.109 |
| Linear regression | 26.95% | 6.891 | 10.249 |
| Exponential smoothing | 28.19% | 7.206 | 10.635 |
| Seven-day moving mean | 31.75% | 8.117 | 11.623 |
| Weekly seasonal naive | 33.49% | 8.561 | 12.935 |
| Last observation | 35.07% | 8.965 | 13.076 |

LightGBM reduced validation WAPE by **24.98% relative to weekly naive**, calculated from unrounded scores. XGBoost won the first window and LightGBM won the other two. The pooled gap between them was only 0.10 percentage points.

[Comparison CSV](reports/demo/comparison.csv) · [Individual folds](reports/demo/folds.csv) · [Model card and SHAP](docs/model_card.md) · [Metric definitions](docs/evaluation.md)

## Results and limitations

**Synthetic holdout.** Only the selected configuration was scored on December 3–30, 2024. Its [holdout results](reports/demo/test.json) show 26.96% WAPE, 7.09 units MAE and 10.80 units RMSE. Predictions averaged 1.51 units below actual sales per product-store day. Empirical 90% intervals covered **86.49%** of observations. This undercoverage matters for planning safety stock.

**Inventory decision.** The simulation gave both policies the same starting inventory, supplier terms and demand. The forecast policy carried less inventory while missing more sales. A buyer who prioritizes availability should test a larger buffer before switching.

| Policy | Mean end-of-day inventory per series | Fill rate | Unmet units |
|---|---:|---:|---:|
| Trailing 28-day mean | 120.84 | 95.88% | 1,821 |
| Forecast | 111.04 | 95.75% | 1,877 |

The [simulation](reports/demo/simulation.json) covers one synthetic period. Real demand can be hidden by stockouts. No retailer savings, official M5 ranking or production performance have been established. See the [stock policy and assumptions](docs/inventory_optimization.md).

## Machine learning workflow

The diagram shows how the synthetic demo selects a model. The [full M5 evaluation](docs/m5.md) fits LightGBM separately for each store.

```mermaid
flowchart TD
    A["Validate daily sales by product and store"] --> B["Reserve the final 28 days"]
    B --> C["Build features at three earlier cutoffs"]
    C --> D["Forecast 28 days with each candidate"]
    D --> E["Rank by pooled validation WAPE"]
    D --> F["Estimate error bounds by model and lead day"]
    E --> G["Refit the winner through December 2"]
    G --> H["Score the untouched holdout"]
    F --> H
    H --> I["Refit on all observed dates"]
    I --> J["Forecast and calculate orders"]
```

A product that launches next week must not influence today's store average. [The panel builder](src/stocksoon/features/panel.py) keeps one column per product-store pair and uses only the roster known at each cutoff. For recursive models, all series advance together using earlier predictions. Future prices carry forward unless supplied. Unknown promotion, event and holiday flags default to zero.

[Feature dictionary](docs/feature_engineering.md) · [Validation dates](docs/forecasting_methodology.md) · [Leakage regression tests](tests/unit/test_audit.py)

## Architecture

```mermaid
flowchart TD
    UI["Streamlit dashboard"] -->|HTTP| API["FastAPI"]
    API --> S["Forecast and inventory services"]
    CLI["Python CLI"] --> S
    API --> Q{"Training request"}
    Q -->|Demo| T["Local worker thread"]
    Q -->|Full mode| R["Redis and Celery"]
    T --> P["Training pipeline"]
    R --> P
    CLI -->|Synchronous fit| P
    P --> DB[("SQLite or PostgreSQL")]
    P --> A["Snapshots, models and reports"]
    S --> DB
    S --> A
    P -.-> M["Optional MLflow tracking"]
```

The demo runs locally on CPU with SQLite. Full mode adds PostgreSQL, queued training and tracking. [System design](docs/architecture.md) explains requests and transactions. The [database diagrams](docs/database.md) trace all 13 tables, including the path from dataset to model version, forecast and order.

## API example

With a fresh default demo running, open a second terminal in the repository. Run this example with the project's Python interpreter. It saves a forecast and requests a recommendation for the same run.

```python
import httpx

with httpx.Client(base_url="http://127.0.0.1:8000/api/v1/", timeout=60, trust_env=False) as api:
    datasets = api.get("datasets").raise_for_status().json()
    demo = next(d for d in datasets if d["source"] == "synthetic" and d["data"]["rows"] == 43800)
    request = dict(dataset=demo["id"], product_id="P002", store_id="S01", horizon=28)
    run = api.post("forecasts", json=request).raise_for_status().json()
    orders = api.post("inventory/recommendations", json={"run_id": run["run_id"]})
    print(run["values"][0]["prediction"], orders.raise_for_status().json()[0]["order"])
```

Expected first-day prediction is approximately 14.75 units and the suggested order is 64 with the initial simulated inventory. For authenticated writes, CSV export and request fields see the [API guide](docs/api.md) and [OpenAPI schema](docs/openapi.json).

## Reproducibility

Stop the demo before changing the environment. The badges show the tested Linux configuration and the repository license. [The lockfile](uv.lock) pins dependencies and [the training configuration](configs/defaults.toml) sets three folds, 90% nominal coverage and zero tuning trials by default. The generator uses seed 42.

```bash
uv lock --check
uv sync --frozen --python 3.12 --extra dev --extra explain
uv run --frozen --extra dev --extra explain pytest -q --cov=stocksoon --cov-report=term-missing
uv run --frozen --extra dev --extra explain python scripts/audit_dashboard.py
```

[Rebuild the benchmark](docs/reproduce.md) to check 235 metrics, 28 interval radii and 3,360 reloaded predictions. [Recorded test coverage](reports/demo/coverage.txt) measures the Python package only. See [verification scope](docs/verification.md) for untested environments and container limitations.

## Explore the repository

| Task | Start here |
|---|---|
| Run Walmart M5 | [Data and commands](docs/m5.md) · [Evaluation code](scripts/m5_evaluation.py) · [Results](docs/m5_results.json) |
| Import daily sales | [Synthetic sample CSV](data/sample/example.csv) · [Data contract](docs/dataset.md) |
| Follow the experiment | [Notebooks](notebooks) · [Estimators](src/stocksoon/models) · [Backtesting](src/stocksoon/forecasting) · [Run evidence](reports/demo) |
| Trace a decision | [Dashboard](dashboard/app.py) · [API](src/stocksoon/api) · [Orders](src/stocksoon/inventory) · [Monitoring](docs/monitoring.md) |
| Maintain the project | [Tests](tests) · [Migrations](migrations) · [Contributing](CONTRIBUTING.md) · [Release checklist](.github/PRE_PUBLICATION.md) |
| Study the implementation | [Walkthrough](docs/learning_guide.md) · [30-day plan](docs/roadmap.md) · [Technical Q&A](docs/interview_questions.md) |

**Maharshi Patel** · [GitHub](https://github.com/maharshi29) · [LinkedIn](https://www.linkedin.com/in/maharshi-patel-8250662a7/)

[MIT license](LICENSE) for the original code and documentation. External datasets and dependencies retain their own terms.
