"""Check executable entry points and committed deployment contracts."""

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import sqlalchemy as sa
import yaml

from stocksoon.api.app import app
from stocksoon.database.schema import meta


def test_schema_and_workflow():
    assert json.loads(Path("docs/openapi.json").read_text()) == app.openapi()
    compose = yaml.safe_load(Path("docker-compose.yml").read_text())
    services = compose["services"]
    assert set(services) == {"dashboard", "backend", "worker", "postgres", "redis", "mlflow"}
    for cfg in services.values():
        assert cfg["healthcheck"]["test"]
        assert all(v.startswith("127.0.0.1:") for v in cfg.get("ports", []))
        assert set(cfg.get("depends_on", {})) <= set(services)
    ci = yaml.load(Path(".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)
    assert set(ci["on"]) == {"push", "pull_request"}
    commands = " ".join(step.get("run", "") for step in ci["jobs"]["test"]["steps"])
    for cmd in (
        "uv lock --check",
        "uv sync --frozen",
        "ruff check",
        "pytest",
        "alembic check",
        "docker compose config",
        "docker build",
    ):
        assert cmd in commands


def test_env_generation_is_private_and_exclusive(tmp_path):
    cmd = [sys.executable, str(Path("scripts/setup_env.py").resolve())]
    subprocess.run(cmd, cwd=tmp_path, check=True, capture_output=True)
    p = tmp_path / ".env"
    before = p.read_bytes()
    if os.name == "posix":
        assert stat.S_IMODE(p.stat().st_mode) == 0o600
    assert subprocess.run(cmd, cwd=tmp_path, capture_output=True).returncode != 0
    assert before == p.read_bytes()


def test_upgrade_downgrade_upgrade(tmp_path):
    uri = "sqlite:///" + str(tmp_path / "schema.db")
    env = {**os.environ, "DATABASE_URL": uri}

    def migrate(*args):
        subprocess.run([sys.executable, "-m", "alembic", *args], check=True, env=env)

    migrate("upgrade", "head")
    migrate("check")
    migrate("downgrade", "base")
    engine = sa.create_engine(uri)
    assert not set(sa.inspect(engine).get_table_names()).intersection(meta.tables)
    migrate("upgrade", "head")
    assert set(meta.tables) <= set(sa.inspect(engine).get_table_names())
    engine.dispose()
