import joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

BASE = {"weekly": "lag_7", "naive": "lag_1", "mean": "mean_7"}
NAMES = (*BASE, "linear", "forest", "ets", "xgboost", "lightgbm")


class Model:
    def __init__(self, name, params=None):
        if name not in NAMES:
            raise ValueError("Unknown estimator")
        self.name = name
        self.params = params or {}
        self.est = None

    def fit(self, x, target, history):
        self.columns = x.columns.tolist()
        if self.name in BASE:
            return self
        if self.name == "ets":
            from statsmodels.tsa.holtwinters import ExponentialSmoothing

            def fit_series(y):
                a = y[np.isfinite(y)][-365:]
                if len(a) < 14 or np.ptp(a) == 0:
                    return np.repeat(np.mean(a[-7:]) if len(a) else 0, 28)
                return (
                    ExponentialSmoothing(
                        a, seasonal="add", seasonal_periods=7, initialization_method="estimated"
                    )
                    .fit(smoothing_level=0.2, smoothing_seasonal=0.12, optimized=False)
                    .forecast(28)
                )

            self.path = np.array([fit_series(y) for y in history.T]).T
            return self
        if self.name == "linear":
            self.est = make_pipeline(StandardScaler(), LinearRegression())
        if self.name == "forest":
            self.est = RandomForestRegressor(
                n_estimators=24,
                max_depth=12,
                min_samples_leaf=6,
                max_features=0.55,
                n_jobs=2,
                random_state=42,
            )
        common = {
            "n_estimators": 90,
            "learning_rate": 0.075,
            "max_depth": 6,
            "random_state": 42,
            "n_jobs": 2,
            **self.params,
        }
        if self.name == "lightgbm":
            from lightgbm import LGBMRegressor

            self.est = LGBMRegressor(
                **common, verbosity=-1, subsample_freq=1, force_col_wise=True, deterministic=True
            )
        if self.name == "xgboost":
            from xgboost import XGBRegressor

            self.est = XGBRegressor(**common, tree_method="hist", objective="reg:squarederror")
        with threadpool_limits(limits=2):
            self.est.fit(x, target)
        return self

    def predict(self, x, i=0):
        if x.columns.tolist() != self.columns:
            raise ValueError("Feature schema mismatch")
        if self.name in BASE:
            return x[BASE[self.name]].to_numpy()
        if self.name == "ets":
            return self.path[i]
        return self.est.predict(x)

    def get_params(self):
        if self.name in BASE:
            return {"feature": BASE[self.name]}
        if self.name == "ets":
            return {"period": 7, "level": 0.2, "seasonal": 0.12, "max_history": 365}
        if self.name == "linear":
            return {"scale": "StandardScaler", **self.est[-1].get_params()}
        # XGBoost represents its missing marker as NaN. Keep reports strict JSON.
        return {
            k: ("NaN" if isinstance(v, float) and np.isnan(v) else v)
            for k, v in self.est.get_params(deep=False).items()
        }

    def save(self, path):
        joblib.dump(self, path, compress=3)

    @staticmethod
    def load(path):
        """Only call with private artifact paths from the model registry."""
        return joblib.load(path)

    def importance(self, x, sample=120):
        if self.name in BASE:
            return {"importance": {BASE[self.name]: 1.0}}
        if self.name == "ets":
            return {"importance": {}}
        weights = (
            abs(self.est[-1].coef_) if self.name == "linear" else self.est.feature_importances_
        )
        out = {"importance": dict(zip(self.columns, map(float, weights), strict=False))}
        if sample and self.name != "linear":
            try:
                import shap
            except ImportError:
                return out
            data = x.iloc[:sample]
            values = np.asarray(shap.TreeExplainer(self.est)(data, check_additivity=False).values)
            out["shap"] = dict(zip(self.columns, np.abs(values).mean(0).tolist(), strict=False))
            out["first_series"] = dict(zip(self.columns, values[0].tolist(), strict=False))
            out["features"] = data.iloc[0].to_dict()
        return out
