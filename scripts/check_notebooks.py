"""Run trusted project notebook cells in order without a kernel subprocess."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
for path in sorted(Path("notebooks").glob("*.ipynb")):
    context = {"__name__": "__main__"}
    for cell in json.loads(path.read_text(encoding="utf8"))["cells"]:
        if cell["cell_type"] == "code":
            exec(compile("".join(cell["source"]), str(path), "exec"), context)
    print("Executed", path)
