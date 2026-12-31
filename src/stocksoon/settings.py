import os
import tomllib
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path.cwd() / ".env")
ROOT = Path(os.getenv("DEMAND_HOME", "runtime")).resolve()
ROOT.mkdir(exist_ok=True, parents=True)
CONFIG = tomllib.loads(Path("configs/defaults.toml").read_text())
URL = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'local.db'}")
FULL = os.getenv("DEMAND_MODE") == "full"
KEY = os.getenv("ADMIN_KEY", "")
if FULL and len(KEY) < 20:
    raise RuntimeError("Full mode requires ADMIN_KEY of at least 20 characters")
