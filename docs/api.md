# API guide

Start with `python -m stocksoon demo`. FastAPI listens on [localhost](http://127.0.0.1:8000/docs). See [the generated schema](openapi.json) for types. The two root checks are GET /health for liveness and GET /ready for a database query. Other paths below are relative to /api/v1.

Use X-Admin-Key on writes if ADMIN_KEY is configured. Full mode requires a key. Reads are intended for the trusted local network only. Never expose the dashboard as a public proxy for an admin credential. Responses include X-Request-ID. Model listings include validation_wape for candidate review. Use local YYYY-MM-DD values for analytics filters. A missing resource returns 404, denied writes 403, oversized uploads 413 and invalid input 422. Unexpected errors return a generic 500. For paginated lists use limit between 1 and 2,000 and offset from zero.

| Method | Path | Purpose |
|---|---|---|
| GET | /status | Readiness and active mode |
| POST | /datasets/demo or /datasets/upload | Generate sales or send multipart field file. Returns dataset_id with 201. |
| GET | /datasets, /datasets/{id}, /datasets/{id}/quality | Snapshots, preview and checks |
| GET | /products, /stores, /categories | Supply dataset_id in the query |
| GET | /analytics/overview | Portfolio metrics for the champion |
| GET | /analytics/trends, /analytics/seasonality | Aggregate tables. Filter product_id, store_id, category_id, start and end. |
| POST | /training, /monitoring/retrain | Request a job with dataset_id, optional models, folds, trials and coverage. Returns 202 and job_id. |
| GET | /training, /training/{id} | List by dataset_id or poll one job |
| GET | /models, /models/{id} | List by dataset_id or read a full model record |
| GET | /models/{id}/metrics, /models/{id}/importance | Evaluation rows and available explanations |
| POST | /models/{id}/promote | Promote a candidate or pass rollback=true for an archived version |
| POST | /forecasts, /forecasts/batch | Same schema. Supply dataset, optional model_id, estimator name, horizon and optional product/store. Omit filters for every series. |
| GET | /forecasts/{id}, /forecasts/{id}/export | Read the saved run or export CSV |
| GET, PUT | /inventory, /inventory/{id} | List by dataset_id or edit a stock record |
| POST | /inventory/recommendations | Provide run_id and optional policy overrides. The forecast must span the protection period. |
| POST | /inventory/simulate | Supply dataset_id to compare the two policies |
| GET | /monitoring/drift, /monitoring/performance | Supply dataset_id and optionally actual_id for updated observations |

## Reproduce a request

From an activated Python session with the default demo running, the following snippet chooses the registered synthetic dataset and saves a CSV. It assumes one trained demo version.

```python
import os
from pathlib import Path
import httpx
from dotenv import load_dotenv

load_dotenv(".env")
api = httpx.Client(
    base_url="http://127.0.0.1:8000/api/v1/",
    timeout=120,
    headers={"X-Admin-Key": os.getenv("ADMIN_KEY", "")},
    trust_env=False,
)
ds = next(d for d in api.get("datasets").json() if d["source"] == "synthetic")
body = dict(dataset=ds["id"], product_id="P002", store_id="S01", horizon=28)
response = api.post("forecasts", json=body)
response.raise_for_status()
run = response.json()
print(run["values"][0])
order = api.post("inventory/recommendations", json={"run_id": run["run_id"]})
order.raise_for_status()
print(order.json()[0]["order"])
csv = api.get(f"forecasts/{run['run_id']}/export")
csv.raise_for_status()
out = Path(os.getenv("DEMAND_HOME", "runtime"))
out.mkdir(parents=True, exist_ok=True)
(out / "selected.csv").write_bytes(csv.content)
api.close()
```

A first-day value from the seeded run, rounded to six decimals, is shown below. The envelope contains an opaque run_id plus a values array.

```json
{"product_id":"P002","store_id":"S01","category_id":"Produce","origin":"2024-12-30","date":"2024-12-31","horizon":1,"prediction":14.748838,"lower":5.978896,"upper":23.518780,"nominal":0.9}
```

Passing price or promotion creates a fixed plan over the selected series and horizon. The model may ignore those fields. Hypothetical plans are excluded from performance scoring. IDs are generated separately on each installation.
