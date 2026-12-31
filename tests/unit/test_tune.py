from stocksoon.data.demo import synthetic
from stocksoon.forecasting.pipeline import forecast, train


def test_tune(tmp_path):
    d = synthetic(1, 2, days=140)
    report = train(d, tmp_path, models=["lightgbm", "xgboost"], trials=1, folds=1, shap_sample=0)
    for name in ["lightgbm", "xgboost"]:
        assert report["params"][name]["max_depth"] > 0
        assert (tmp_path / f"{name}_trials.csv").exists()
    for h in (7, 14, 28):
        pred = forecast(d, tmp_path, report, h)
        assert (
            len(pred) == 2 * h and pred.lower.ge(0).all() and pred.upper.ge(pred.prediction).all()
        )
