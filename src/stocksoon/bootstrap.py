from stocksoon.data.demo import synthetic
from stocksoon.database import repository as repo
from stocksoon.database import schema as db
from stocksoon.workers.jobs import submit


def bootstrap():
    db.init()
    demo = [
        d
        for d in db.rows(db.datasets, None, source="synthetic")
        if d["data"]["rows"] == 43800 and d["data"]["products"] == 20 and d["data"]["stores"] == 3
    ]
    key = demo[0]["id"] if demo else repo.ingest(synthetic())
    if not db.rows(db.models, 1, dataset_id=key, status="champion"):
        submit(key, sync=True)
    return key
