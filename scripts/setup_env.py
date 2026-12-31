"""Generate local-only Compose settings without printing or replacing secrets."""

import os
import secrets
from pathlib import Path

with os.fdopen(os.open(Path(".env"), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
    f.writelines(f"{name}={secrets.token_hex(32)}\n" for name in ["POSTGRES_PASSWORD", "ADMIN_KEY"])
print("Created .env. Keep it private.")
