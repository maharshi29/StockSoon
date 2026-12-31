import numpy as np
import pandas as pd


def ratio(a, b):
    return float(a / b) if b > 0 else None


def score(d: pd.DataFrame):
    a = d.actual.to_numpy(float)
    p = d.prediction.to_numpy(float)
    e = p - a
    ae = abs(e)
    den = abs(a) + abs(p)

    def scaled(z, k, root=False):
        if k not in d:
            return None
        scales = d[k].to_numpy(float)
        valid = (scales > 0) & np.isfinite(scales)
        if not valid.any():
            return None
        mean = np.mean(z[valid] / scales[valid])
        return float(np.sqrt(mean) if root else mean)

    result = dict(
        mae=float(ae.mean()),
        rmse=float(np.sqrt((e**2).mean())),
        wape=ratio(ae.sum(), abs(a).sum()),
        smape=float((2 * ae[den > 0] / den[den > 0]).mean()) if (den > 0).any() else None,
        bias=float(e.mean()),
        mase=scaled(ae, "scale"),
        rmsse=scaled(e**2, "scale2", True),
    )
    if "lower" in d:
        lo, hi = d.lower.to_numpy(), d.upper.to_numpy()
        result.update(coverage=float(((a >= lo) & (a <= hi)).mean()), width=float((hi - lo).mean()))
        for k, y, q in [
            ("lower", lo, (1 - d.nominal.iloc[0]) / 2),
            ("upper", hi, (1 + d.nominal.iloc[0]) / 2),
        ]:
            result["pinball_" + k] = float(np.maximum(q * (a - y), (q - 1) * (a - y)).mean())
    return result


def slices(d):
    rows = []
    for keys in [
        ["model", "fold"],
        ["model", "store_id"],
        ["model", "product_id"],
        ["model", "category_id"],
        ["model", "product_id", "store_id"],
        ["model", "horizon"],
    ]:
        for values, part in d.groupby(keys):
            rows.append(
                {
                    "dimension": "/".join(keys[1:]),
                    **dict(zip(keys, values, strict=False)),
                    **score(part),
                }
            )
    return pd.DataFrame(rows)


def calibration(d, nominal=0.9):
    if not 0 < nominal < 1:
        raise ValueError("Coverage must be strictly between zero and one")
    d = d.reset_index(drop=True)
    errors = abs(d.actual - d.prediction).dropna()
    if errors.empty:
        raise ValueError("No observed residuals for calibration")
    pooled = float(errors.quantile(nominal, interpolation="higher"))
    return {
        str(h): float(g.quantile(nominal, interpolation="higher")) if len(g) >= 30 else pooled
        for h, g in errors.groupby(d.loc[errors.index, "horizon"])
    }


def bounds(frame, radii, nominal):
    r = frame.horizon.astype(str).map(radii)
    if not 0 < nominal < 1 or not np.isfinite(r).all() or (r < 0).any():
        raise ValueError("Invalid coverage or missing/invalid calibration horizon")
    return frame.assign(
        lower=(frame.prediction - r).clip(lower=0), upper=frame.prediction + r, nominal=nominal
    )
