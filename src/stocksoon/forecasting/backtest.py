from time import perf_counter

import numpy as np
import pandas as pd
import psutil

from stocksoon.models.estimators import Model

from .metrics import score


def origins(n, folds=3):
    start = n - 28 * (folds + 1)
    if start < 57 or folds < 1:
        raise ValueError(f"Need at least {57 + 28 * (folds + 1)} days")
    return list(range(start, n - 28, 28))


def as_rows(panel, end, pred):
    n = len(panel.keys)
    frame = pd.concat([panel.keys] * len(pred), ignore_index=True)
    frame["origin"] = str(panel.dates[end - 1].date())
    frame["horizon"] = np.repeat(np.arange(1, len(pred) + 1), n)
    frame["date"] = (panel.dates[end - 1] + pd.to_timedelta(frame.horizon, unit="D")).dt.strftime(
        "%Y-%m-%d"
    )
    frame["prediction"] = pred.ravel()
    return frame


def evaluate(panel, end, train, name, params, fold):
    start = perf_counter()
    history = panel.y[:end]
    model = Model(name, params).fit(*train, history)
    fit = perf_counter() - start
    start = perf_counter()
    pred = panel.future(model, end, 28)
    elapsed = perf_counter() - start
    frame = as_rows(panel, end, pred)
    frame["actual"] = panel.y[end : end + 28].ravel()
    diff = history[7:] - history[:-7]
    den = np.isfinite(diff).sum(0)
    for k, v in [("scale", abs(diff)), ("scale2", diff**2)]:
        frame[k] = np.tile(np.nansum(v, axis=0) / np.maximum(1, den), 28)
    frame = frame.assign(model=name, fold=fold).dropna(subset=["actual", "prediction"])
    if frame.empty:
        raise ValueError("No evaluation observations")
    return (
        frame,
        model,
        dict(
            fold=fold,
            model=name,
            train_s=fit,
            predict_s=elapsed,
            rss_mb=psutil.Process().memory_info().rss / 1e6,
            **score(frame),
        ),
    )


def tune(panel, folds, name, trials, timeout):
    import optuna

    def loss(trial):
        params = dict(
            learning_rate=trial.suggest_float("learning_rate", 0.03, 0.2, log=True),
            n_estimators=trial.suggest_int("n_estimators", 40, 160),
            max_depth=trial.suggest_int("max_depth", 3, 8),
            colsample_bytree=trial.suggest_float("colsample_bytree", 0.6, 1),
            subsample=trial.suggest_float("subsample", 0.65, 1),
            reg_alpha=trial.suggest_float("reg_alpha", 1e-4, 3, log=True),
            reg_lambda=trial.suggest_float("reg_lambda", 0.01, 5, log=True),
        )
        if name == "lightgbm":
            params.update(
                num_leaves=trial.suggest_int("num_leaves", 12, 60),
                min_child_samples=trial.suggest_int("min_child_samples", 8, 60),
            )
        else:
            params["min_child_weight"] = trial.suggest_int("min_child_weight", 1, 12)
        records = [
            evaluate(panel, end, xy, name, params, i)[0] for i, (end, xy) in enumerate(folds)
        ]
        value = score(pd.concat(records))["wape"]
        return value if value is not None else float("inf")

    study = optuna.create_study(sampler=optuna.samplers.TPESampler(seed=42))
    study.optimize(loss, n_trials=trials, timeout=timeout)
    return study.best_params, study.trials_dataframe()
