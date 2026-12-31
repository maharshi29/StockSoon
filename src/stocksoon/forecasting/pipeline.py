"""Train, select on rolling validation, test once, then refit for deployment."""

import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from stocksoon.features.panel import Panel
from stocksoon.models.estimators import Model
from stocksoon.settings import CONFIG

from .backtest import as_rows, evaluate, origins, tune
from .metrics import bounds, calibration, score, slices


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, default=str, allow_nan=False))


def train(df: pd.DataFrame, out: Path, **options):
    start = perf_counter()
    cfg = {**CONFIG["training"], **options}
    out.mkdir(exist_ok=True, parents=True)
    p = Panel(df)
    n = len(p.dates)
    folds = [(t, p.training(t, cfg["max_rows"])) for t in origins(n, cfg["folds"])]
    comparison = []
    all_frames = []
    details = []
    params = {}
    radii = {}
    fitted_params = {}
    for name in dict.fromkeys(["weekly", *cfg["models"]]):
        params[name] = {}
        if cfg["trials"] and name in ("lightgbm", "xgboost"):
            params[name], history = tune(p, folds, name, cfg["trials"], cfg["timeout"])
            history.to_csv(out / f"{name}_trials.csv", index=False)
        results = []
        for i, (end, xy) in enumerate(folds, 1):
            d, estimator, info = evaluate(p, end, xy, name, params[name], i)
            fitted_params[name] = estimator.get_params()
            results.append(d)
            details.append(info)
        valid = pd.concat(results, ignore_index=True)
        all_frames.append(valid)
        radii[name] = calibration(valid, cfg["coverage"])
        comparison.append(
            {
                "model": name,
                **score(valid),
                **{
                    key: sum(x[key] for x in details if x["model"] == name)
                    for key in ["train_s", "predict_s"]
                },
            }
        )
    comparison.sort(
        key=lambda v: (v["wape"] if v["wape"] is not None else np.inf, v["mae"], v["model"])
    )
    winner = comparison[0]["model"]
    baseline = next(v["wape"] for v in comparison if v["model"] == "weekly")
    for row in comparison:
        row["relative_gain"] = (
            1 - row["wape"] / baseline if baseline and row["wape"] is not None else None
        )
    valid = pd.concat(all_frames, ignore_index=True)
    valid.to_parquet(out / "validation.parquet", index=False)
    only = valid[valid.model == winner]
    # Holdout remains untouched until model and interval radii are fixed.
    del folds, all_frames, results, xy, estimator
    test, model, test_profile = evaluate(
        p, n - 28, p.training(n - 28, cfg["max_rows"]), winner, params[winner], "test"
    )
    model.save(out / "evaluation.joblib")
    test = bounds(test, radii[winner], cfg["coverage"])
    test.to_csv(out / "test.csv", index=False)
    final = score(test)
    save_json(out / "test.json", final)
    pd.DataFrame([final]).to_csv(out / "test_metrics.csv", index=False)
    pd.DataFrame(comparison).to_csv(out / "comparison.csv", index=False)
    pd.DataFrame(details).to_csv(out / "folds.csv", index=False)
    slices(valid).to_csv(out / "validation_groups.csv", index=False)
    slices(test).to_csv(out / "test_groups.csv", index=False)
    xy = p.training(n, cfg["max_rows"])
    models = [winner, *[a for a in ("weekly", "mean", "naive") if a in radii and a != winner]]
    deployed = {}
    for name in models:
        m = Model(name, params[name]).fit(*xy, p.y)
        m.save(out / f"{name}.joblib")
        deployed[name] = m
    deployed_model = deployed[winner]
    pred, x = p.future(deployed_model, n, 28, explain=True)
    # Never explain a fallback prediction with an unused tree.
    eligible = np.isfinite(p.y[-56])
    importance = deployed_model.importance(x.loc[eligible], cfg["shap_sample"])
    if "first_series" in importance:
        importance["series_key"] = p.keys.loc[eligible].iloc[0].to_dict()
    save_json(out / "importance.json", importance)
    if importance["importance"]:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        for key in ["importance", "shap"]:
            if key not in importance:
                continue
            fig, ax = plt.subplots(figsize=(8, 5))
            pd.Series(importance[key]).nlargest(14).sort_values().plot.barh(ax=ax, color="#0a8588")
            ax.set_title(
                "Mean absolute SHAP · day one"
                if key == "shap"
                else f"{winner} · feature importance"
            )
            fig.tight_layout()
            fig.savefig(out / f"{key}.png")
            plt.close(fig)
    bounds(as_rows(p, n, pred), radii[winner], cfg["coverage"]).to_csv(
        out / "future.csv", index=False
    )
    report = dict(
        winner=winner,
        models=models,
        validation=comparison,
        test=final,
        test_profile=test_profile,
        folds=details,
        params=params,
        model_params=deployed_model.get_params(),
        all_model_params=fitted_params,
        features=xy[0].columns.tolist(),
        start=str(p.dates[0].date()),
        origin=str(p.dates[-1].date()),
        validation_origins=only.origin.unique().tolist(),
        test_origin=test.origin.iloc[0],
        radii=radii,
        config=cfg,
        seconds=perf_counter() - start,
    )
    save_json(out / "report.json", report)
    lines = ["# Validation comparison", "", "Model | WAPE | MAE | RMSE", "---|---:|---:|---:"]
    for r in comparison:
        w = "undefined" if r["wape"] is None else f"{r['wape']:.2%}"
        lines.append(f"{r['model']} | {w} | {r['mae']:.3f} | {r['rmse']:.3f}")
    (out / "comparison.md").write_text(
        "\n".join(lines) + f"\n\nSelected {winner}. Holdout metrics in test.json.\n"
    )
    return report


def forecast(df, out, report, horizon=28, name=None, plan=None):
    name = name or report["winner"]
    if name not in report["models"] or horizon not in [7, 14, 28]:
        raise ValueError("Unavailable model or horizon")
    p = Panel(df)
    m = Model.load(out / f"{name}.joblib")
    pred = p.future(m, len(p.dates), horizon, plan)
    return bounds(
        as_rows(p, len(p.dates), pred), report["radii"][name], report["config"]["coverage"]
    )
