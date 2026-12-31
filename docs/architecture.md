# Architecture and boundaries

Start at `src/stocksoon/__main__.py`. The demo calls bootstrap, then starts Uvicorn in a child process, waits for /ready and starts Streamlit. The dashboard imports the HTTP client and display libraries. It has no database or model dependency at runtime beyond the shared package installation.

## Forecast request

1. The dashboard sends the dataset ID, horizon, optional product and store, and optional fixed plan to a versioned route.
2. FastAPI checks Pydantic constraints. The router checks the admin header on writes when enabled.
3. `service.make_forecast` resolves the dataset's champion or a specified compatible version. A series filter limits the response after forecasting so group aggregates stay consistent.
4. `forecasting.pipeline.forecast` loads the trusted estimator, rebuilds the panel in canonical key order and predicts a complete daily vector before updating any history. It looks up the selected estimator's saved residual radii.
5. `repository.save_run` inserts header and values in one transaction. The API returns a run ID and values. The inventory endpoint uses the stored run, current inventory and historical errors for that estimator.

## Training request

The API inserts a pending row and returns HTTP 202. A single local thread or a Celery worker marks it running. Data and models live under private IDs. The worker writes artifacts before the model row and commits the model, metric records and completed job together. A failure marks the job failed. A pending-to-running conditional update lets one worker claim a job. A duplicate delivery returns the stored model ID if already complete. A worker crash may require manual inspection of a running job and unregistered files. Queue delivery alone does not guarantee exactly-once processing.

## Scaling boundary

Only independent M5 chunks are converted at once. The forecasting core expects a complete in-memory daily panel for one registered dataset. Large deployments should separate offline feature preparation from online reads, paginate large batch results and move artifacts to a durable private store. Keep PostgreSQL and artifact backups consistent.
