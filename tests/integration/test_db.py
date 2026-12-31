import pytest
import sqlalchemy as sa

from stocksoon.data.demo import synthetic
from stocksoon.database import repository as repo
from stocksoon.database import schema as db


def test_storage():
    db.init()
    key = repo.ingest(synthetic(1, 1, days=60))
    assert len(repo.load(key)) == 60 and len(repo.stock(key)) == 1
    r = db.rows(db.sales, dataset_id=key)[0]
    del r["id"]
    with pytest.raises(sa.exc.IntegrityError):
        db.insert(db.sales, **r)
