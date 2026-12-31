# Verification scope

The [engineering audit](../AUDIT_REPORT.md) records the original 1.0.1 review. Its file manifest uses paths from that revision. The portfolio edition consolidates setup in the [platform guide](deployment.md), moves the verification record here and keeps private résumé drafts outside the project.

## Portfolio edition

A clean Python 3.12.16 environment with 88 installed packages passed dependency checks. The full experiment was rerun. The checker reproduced all 235 metric comparisons, 28 interval radii and 3,360 forecast values. The simulation agreed with the [two saved policy rows](../reports/demo/simulation.json). All 37 automated tests passed again in 53.66 seconds, with 88.37% package statement coverage.

The [API example](../README.md#api-example) returned a first-day prediction of 14.748838 units and an order of 64. The dashboard control script passed. Eight local Chromium captures show the synthetic data. All five Mermaid diagrams rendered with Mermaid 11 locally. The offline documentation check covers Markdown targets and anchors, dependency labels and the comparison table. The GitHub profile and Kaggle landing page resolved. The LinkedIn profile could not be verified through automated access.

Docker SDK context filtering retained the Python sources, migration resources, theme and sample input. Tests against example paths rejected credentials, databases, caches and private inputs. A running Docker daemon is still required to check build and startup.

## Original audit environment

A source-only copy was installed in a new virtual environment using the frozen uv lock, dev and explain extras. The check ran with no inherited PYTHONPATH. Ruff lint and format checks passed. Alembic upgraded an empty database and found no schema differences. The full default run reproduced the same holdout metrics in a second installation. Training time depends on the host.

| Area | Evidence and limits |
|---|---|
| Data and ML | Seeded 43,800-row panel, 56 features, eight estimators, 5,040 validation forecasts per model, 1,680 test values and 1,680 future values. Tests include a small Optuna trial for both boosters. Default trial count is zero to keep the demo light. |
| Intervals | The 90% target gave 86.49% coverage. See reports/demo/test.json. |
| Inventory | 60 stock decisions and a paired holdout simulation. Lower average stock came with more lost units. All stock and costs are simulated. |
| API | Live /ready and /docs checks plus TestClient coverage of writes, lifecycle, errors, export, retrain, promotion and rollback. Authorization tests use an isolated test key. |
| UI | Chromium exercised eight pages and principal forecast, upload, simulation, inventory and what-if actions. Browser evidence is in docs/images. Testing was not exhaustive across all input combinations, devices or browsers. |
| Python | 37 tests passed with 88.37% statement coverage across src/stocksoon, including service and worker modules. See reports/demo/coverage.txt. This percentage does not measure the Streamlit script, notebooks, migrations, CI or containers. HTTPX2 was added to the dev extra to resolve the original test client warning. |
| Optional services | PostgreSQL 16.2 ran the migration and database/HTTP integration checks. A Celery solo worker using Redis 6.2.14 completed a real training job and logged an MLflow run with a local SQLite tracking backend. This separate integration exercise is outside the coverage measurement. |
| Notebooks | Both notebooks' Python cells ran in order with scripts/check_notebooks.py. A Jupyter kernel could not start in this workspace because the ZeroMQ resolver was denied a network operation. Interactive notebook rendering remains unverified. |
| M5 | The original audit used a small fixture. A [subsequent M5 evaluation](m5.md) processed 59,181,090 rows and scored 853,720 forecasts against actual sales. The application database uses a 70-series sample. |
| Deployment | Compose YAML and workflow YAML were parsed. Docker was absent. The container image, complete Compose environment, hosted GitHub Actions, Windows and macOS were not executed. No external service was published. |

## Release contents

The portfolio archive contains original code, the uv lock, sample CSV, diagrams, synthetic evidence, screenshots, test suite and learning documents. It omits environments, private settings, databases, executable model artifacts, external datasets and Git history. First launch rebuilds models locally. The ZIP was checked for read errors and every member compared byte for byte with its source.
