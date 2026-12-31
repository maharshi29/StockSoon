"""Check project Markdown links, badge versions and the benchmark table offline."""

import csv
import re
import tomllib
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def anchors(path):
    titles = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), flags=re.M)
    return {re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-") for title in titles}


def check_links():
    documents = [*ROOT.glob("*.md")]
    for folder in ("docs", "reports", ".github"):
        documents.extend((ROOT / folder).rglob("*.md"))
    local = 0
    urls = set()
    for page in documents:
        content = re.sub(r"```.*?```", "", page.read_text(encoding="utf-8"), flags=re.S)
        for link in re.findall(r"\]\(([^()]+)\)", content):
            parts = urlsplit(link)
            if parts.scheme in ("http", "https") and parts.netloc:
                urls.add(link)
                continue
            path = (page.parent / unquote(parts.path)).resolve() if parts.path else page
            if not path.is_relative_to(ROOT) or not path.exists():
                raise ValueError(f"Missing target in {page.name}: {link}")
            if parts.fragment and unquote(parts.fragment) not in anchors(path):
                raise ValueError(f"Missing heading in {page.name}: {link}")
            local += 1
    print(f"Checked {local} local links in {len(documents)} files.")
    print("Check online or with local services running:", *sorted(urls), sep="\n")


def check_evidence():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    with (ROOT / "uv.lock").open("rb") as f:
        packages = tomllib.load(f)["package"]
    for name in ("lightgbm", "xgboost-cpu", "fastapi", "streamlit"):
        label = name.removesuffix("-cpu")
        versions = {p["version"] for p in packages if p["name"] == name}
        badge = (ROOT / "docs" / "badges" / f"{label}.svg").read_text(encoding="utf-8")
        if not any(f">{v}</text>" in badge and f"{label} {v}]" in readme.lower() for v in versions):
            raise ValueError(f"Review the badge for {name}")
    names = {
        "lightgbm": "LightGBM",
        "xgboost": "XGBoost",
        "forest": "Random forest",
        "linear": "Linear regression",
        "ets": "Exponential smoothing",
        "mean": "Seven-day moving mean",
        "weekly": "Weekly seasonal naive",
        "naive": "Last observation",
    }
    with (ROOT / "reports/demo/comparison.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if {r["model"] for r in rows} != names.keys() or len(rows) != len(names):
        raise ValueError("Check the benchmark model list")
    for row in rows:
        name = names[row["model"]]
        line = (
            f"| {name} | {float(row['wape']):.2%} | "
            f"{float(row['mae']):.3f} | {float(row['rmse']):.3f} |"
        )
        if line not in readme.replace("**", "").splitlines():
            raise ValueError(f"README comparison differs from saved results for {name}")
    print("Verified dependency badges and all eight comparison rows.")


if __name__ == "__main__":
    check_links()
    check_evidence()
