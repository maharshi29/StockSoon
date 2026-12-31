# StockSoon · Retail demand forecasting

![Python 3.12](docs/badges/python.svg) ![LightGBM 4.7.0](docs/badges/lightgbm.svg) ![XGBoost 3.5.0](docs/badges/xgboost.svg) ![FastAPI 0.170.8](docs/badges/fastapi.svg) ![Streamlit 1.69.0](docs/badges/streamlit.svg) [![MIT license](docs/badges/license.svg)](LICENSE)

**How much should each store order before its next delivery?** StockSoon forecasts daily sales for each product and store, estimates uncertainty and recommends order quantities. The local demo compares eight methods on 43,800 synthetic observations and lets you test how price, promotions and supplier lead time affect the plan.

[Run the demo](#quick-start) · [Compare models](#model-comparison) · [Explore the dashboard](docs/dashboard.md) · [Read the audit](AUDIT_REPORT.md) · [Browse the code](src/stocksoon)

**[Walmart M5 results and reproduction guide](docs/m5.md)** · On the 28-day evaluation period across all 30,490 item-store series, LightGBM achieved **79.98% WAPE** versus **91.59%** for weekly naive. This measures error at the item-store level. The offline demo below uses synthetic sales and a separate test period.

### Synthetic demo results

| Validation WAPE | Unseen 28-day WAPE | Simulated inventory |
|---|---|---|
| **25.12%** with LightGBM vs 33.49% with weekly naive | **26.96%** across 1,680 forecasts | **9.80 fewer units** per series-day on average, with **56 more units** of unmet demand |

![StockSoon executive overview with daily recorded sales through December 2024 and a dashed 28-day forecast](docs/images/overview.png)

## Quick start

Open a terminal in the folder containing `pyproject.toml`. With Python 3.12 and uv installed, run the following from a clean checkout.

```bash
uv sync --frozen --python 3.12 --extra explain
uv run --frozen --extra explain python -m stocksoon demo
```

The first run generates the data, fits the models and starts both local services. Subsequent runs reuse the saved model. Keep the terminal open and visit the [dashboard](http://127.0.0.1:8501) or [interactive API](http://127.0.0.1:8000/docs). Press Ctrl+C to stop.

**Keep the demo local.** It allows writes without a key by default. Use synthetic data, keep private files under `runtime/` and review [deployment precautions](docs/deployment.md#full-application) before sharing access.

If port 8501 is unavailable, the demo tries [port 8601](http://127.0.0.1:8601). The terminal prints the selected dashboard URL. Set `UI_PORT` to choose a specific port.

[Windows setup](docs/deployment.md#windows) · [macOS setup](docs/deployment.md#macos) · [Linux setup](docs/deployment.md#linux) · [Troubleshooting](docs/troubleshooting.md)

**Try one decision.** In **Demand forecasting**, select `P002` and `S01`, choose 28 days and generate the forecast. In **Inventory optimization**, calculate orders with the default policy. The [saved example](reports/demo/inventory.csv) has 69 units on hand, 63 on order and three backordered. Its position is 129 units. The nine-day target is 192.66 units, so the recommendation rounds up to **64 units**.

## Model comparison

The seeded panel contains 20 products across three stores over 730 days. Each model made 5,040 validation forecasts across three successive 28-day windows. Weighted absolute percentage error (WAPE) divides total absolute error by total observed sales. Lower is better.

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

**Final evaluation.** Only the selected configuration was scored on December 3–30, 2024. Its [holdout results](reports/demo/test.json) show 26.96% WAPE, 7.09 units MAE and 10.80 units RMSE. Predictions averaged 1.51 units below actual sales per product-store day. Empirical 90% intervals covered **86.49%** of observations. This undercoverage matters for planning safety stock.

**Inventory decision.** The simulation gave both policies the same starting inventory, supplier terms and demand. The forecast policy carried less inventory while missing more sales. A buyer who prioritizes availability should test a larger buffer before switching.

| Policy | Mean end-of-day inventory per series | Fill rate | Unmet units |
|---|---:|---:|---:|
| Trailing 28-day mean | 120.84 | 95.88% | 1,821 |
| Forecast | 111.04 | 95.75% | 1,877 |

The [simulation](reports/demo/simulation.json) covers one synthetic period. Real demand can be hidden by stockouts. No retailer savings, official M5 ranking or production performance have been established. See the [stock policy and assumptions](docs/inventory_optimization.md).

## Machine learning workflow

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
| Import daily sales | [Sample CSV](data/sample/example.csv) · [Data contract and M5](docs/dataset.md) |
| Follow the experiment | [Notebooks](notebooks) · [Estimators](src/stocksoon/models) · [Backtesting](src/stocksoon/forecasting) · [Run evidence](reports/demo) |
| Trace a decision | [Dashboard](dashboard/app.py) · [API](src/stocksoon/api) · [Orders](src/stocksoon/inventory) · [Monitoring](docs/monitoring.md) |
| Maintain the project | [Tests](tests) · [Migrations](migrations) · [Contributing](CONTRIBUTING.md) · [Release checklist](.github/PRE_PUBLICATION.md) |
| Study the implementation | [Walkthrough](docs/learning_guide.md) · [30-day plan](docs/roadmap.md) · [Technical Q&A](docs/interview_questions.md) |

**Maharshi Patel** · [GitHub](https://github.com/maharshi29) · [LinkedIn](https://www.linkedin.com/in/maharshi-patel-8250662a7/)

[MIT license](LICENSE) for the original code and documentation. External datasets and dependencies retain their own terms.
