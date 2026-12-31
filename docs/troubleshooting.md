# Troubleshooting

| Symptom | Check and recover |
|---|---|
| Import fails or configs/defaults.toml missing | Run from the repository root. Use `uv sync --frozen --extra explain --extra dev` and the environment's own Python. |
| Missing native tree library | Install the OpenMP runtime for your OS. For a smaller manual run generate data and train with `--models weekly mean linear`. |
| API or UI port occupied | Stop the old process or set API_PORT and UI_PORT before running demo. For separate dashboard startup set API_URL to the actual backend base address. |
| No model or candidate only | Select the right dataset. Start Train models and inspect the training job. Promote eligible retraining candidates explicitly. |
| Validation fails | Check required headers, ISO dates, unique series-day keys, numeric flags and gaps. The default split needs 169 daily dates. |
| 403 on writes | Set the X-Admin-Key header to the local ADMIN_KEY. Restart both processes after changing the environment. |
| Database unavailable | Verify DATABASE_URL and readiness. In Compose use postgres internally. Check service logs and run migrations before application startup. |
| M5 files absent | Use the account-free demo or place authorized files in data/raw/m5. Check for a nested extraction folder. |
| Out of memory | Reduce M5 chunk size and max_rows. Disable trials and reduce models. Test on small before medium or full. |
| Redis or worker unavailable | Inspect worker logs, broker URL and queue health. Check job state before submitting a replacement. Use local demo mode when a broker is unavailable. |
| MLflow missing | Check the tracking URI and service health. Local model files and metrics remain available after a tracking failure. |
| Empty accuracy history | Save a non-scenario forecast first. Supply an updated snapshot containing sales after the forecast origin. |
| Insufficient forecast horizon | Request 28 days and keep supplier lead time plus review period within the horizon. |
| Jupyter kernel cannot start | Use `python scripts/check_notebooks.py` from the activated environment for a noninteractive execution of the same cells. |
| Unknown categories or stock warnings | Review catalog keys and simulated balances before acting. Changing an uploaded snapshot requires registering a new version. |

For a clean restart choose a fresh DEMAND_HOME instead of deleting history. Preserve the original database, artifacts and dataset snapshots together. Keep private paths, keys and user data out of issues.
