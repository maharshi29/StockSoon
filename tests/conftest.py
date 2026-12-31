import os
import tempfile
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
# Keep Windows test runs isolated from temp folders owned by other accounts.
if os.name == "nt":
    os.environ.setdefault("PYTEST_DEBUG_TEMPROOT", tmp.name)
os.environ["DEMAND_HOME"] = tmp.name
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", "sqlite:///" + str(Path(tmp.name) / "test.db")
)
os.environ["DEMAND_MODE"] = "demo"
os.environ.pop("MLFLOW_TRACKING_URI", None)
os.environ["ADMIN_KEY"] = ""


def pytest_sessionfinish():
    from stocksoon.database.schema import engine

    # Release pooled SQLite handles before TemporaryDirectory removes test.db.
    engine.dispose()
