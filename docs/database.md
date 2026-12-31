# Persistence and migrations

The SQLAlchemy Core declarations in `src/stocksoon/database/schema.py` define 13 tables. Each has an application-generated UUID string and UTC creation and update fields. Core transactions are scoped with `engine.begin()` and read connections with `engine.connect()`. SQLite enables foreign keys on connection. PostgreSQL locks the dataset row during model promotion.

| Entity | Key invariant |
|---|---|
| datasets | The ID versions one accepted snapshot. A pandas content fingerprint identifies repeated normalized rows within a pinned environment. |
| products, stores | External codes are unique inside a dataset. Their surrogate keys are scoped to the version. |
| sales | One record per dataset, product, store and day. Bulk inserts use chunks of 4,000. Optional attributes live in JSON. |
| inventory | Unique per dataset and series. Simulated fields can be edited for planning. |
| training_jobs, retraining_jobs | Status and options live on the main record. A retraining row records its trigger and job. |
| model_versions, model_metrics | One registered configuration per completed run with validation, test and fold records. |
| forecast_runs, forecast_values | Model and dataset references sit on the header. Values use external product and store codes, unique within a run and date. |
| inventory_recommendations | The run links each set of stored decisions to a forecast. Recomputing after an inventory edit can change the result. |
| monitoring_results | CLI snapshots connect the forecast model to the selected observations. Dashboard reads are transient. |

The normalized Parquet snapshot is the computation input. SQL stores corresponding rows, lifecycle records and audit history. Do not update sales with manual SQL. Ingest a new version instead. Back up both the database and DEMAND_HOME. An interrupted process can leave orphan files that require reconciliation.

## Database relationships

These diagrams follow all foreign keys in the [SQLAlchemy schema](../src/stocksoon/database/schema.py). Each line links one parent to zero or more child rows unless marked as zero or one. The three views share table names. Each diagram shows a different stage of a run.

### Catalog and observations

```mermaid
erDiagram
    datasets ||--o{ products : lists
    datasets ||--o{ stores : includes
    datasets ||--o{ sales : records
    datasets ||--o{ inventory : initializes
    products ||--o{ sales : identifies
    stores ||--o{ sales : reports
    products ||--o{ inventory : identifies
    stores ||--o{ inventory : holds
```

### Training and evaluation

```mermaid
erDiagram
    datasets ||--o{ training_jobs : starts
    datasets ||--o{ retraining_jobs : supplies
    training_jobs ||--o| retraining_jobs : extends
    datasets ||--o{ model_versions : owns
    training_jobs ||--o{ model_versions : produces
    model_versions ||--o{ model_metrics : scores
```

The schema makes `retraining_jobs.job_id` unique. It does not impose uniqueness on `model_versions.job_id`. The [worker](../src/stocksoon/workers/jobs.py) claims a pending job with a conditional update to prevent duplicate execution.

### Forecasts, recommendations and monitoring

```mermaid
erDiagram
    datasets ||--o{ forecast_runs : supplies
    model_versions ||--o{ forecast_runs : generates
    forecast_runs ||--o{ forecast_values : contains
    forecast_runs ||--o{ inventory_recommendations : supports
    datasets ||--o{ monitoring_results : provides
    model_versions ||--o{ monitoring_results : links
```

The [repository](../src/stocksoon/database/repository.py) writes each forecast header and its daily values in one transaction. Product and store labels in `forecast_values` are external codes. They have no direct foreign key to the catalog. A monitoring result may reference a newer dataset containing realized sales.

## Schema operations

Use `alembic upgrade head` on an empty database, then `alembic check`. The demo also calls create_all for convenience. For an existing unversioned demo, point DEMAND_HOME at a fresh directory before migration or compare the schema carefully before stamping. Changing the schema requires a reviewed migration generated with `alembic revision --autogenerate -m "describe_change"`. Avoid destructive downgrade on a populated store. Tests use an isolated SQLite directory unless TEST_DATABASE_URL names a disposable database.
