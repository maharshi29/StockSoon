# Forecasting methodology

## Decision timeline

The forecast origin is the last fully observed day. With n dates and three folds, the first training cutoff is n − 112. The next two cutoffs advance by 28 days. All item-store series use the same cutoff. Only pairs with history by that cutoff enter a fold. A first sale after the cutoff cannot change training capacity, dilute recursive averages, or count as a zero forecast. The 60 demo series all start together. The last 28 days stay outside tuning, calibration and model choice.

| Training through | Score from | Score through |
|---|---|---|
| 2024-09-09 | 2024-09-10 | 2024-10-07 |
| 2024-10-07 | 2024-10-08 | 2024-11-04 |
| 2024-11-04 | 2024-11-05 | 2024-12-02 |
| 2024-12-02 | 2024-12-03 | 2024-12-30 |

The final row is the holdout. Folds expand on the demo. On larger panels, max_rows limits the estimator's training matrix to the most recent whole days, so the effective fit becomes a capped window. At least one day is retained. The raw history still supplies feature lags.

## Competitors

Last-value, weekly and seven-day moving average read columns from the shared panel. Linear regression fits a training-only StandardScaler. Random forest averages randomized trees. LightGBM and XGBoost fit global boosted trees on the same features across series. Squared-error predictions are clipped at zero for operational use. The ETS comparator estimates an additive seven-day seasonal pattern from up to 365 prior days with fixed level and seasonality smoothing. It produces a fitted 28-day path and uses a local mean for constant or very short series.

## Selection and uncertainty

Pooled validation WAPE ranks candidates, then MAE and alphabetical model name break ties. When the entire validation denominator is zero, the ranking falls back to MAE. A weekly comparator is always included. The optional Optuna objective repeats all validation windows for each trial. It tunes tree size, rounds, learning rate, row and column sampling and regularization. The seeded sampler is reproducible for a fixed trial count unless the timeout intervenes. Run `python -m stocksoon train --models lightgbm xgboost --trials 2` on a selected dataset. Trial history lives alongside the model report.

For each model and lead day h, compute the higher empirical quantile of absolute out-of-fold errors at the desired nominal coverage. With fewer than 30 observations at h use the pooled radius. The interval is [max(0, prediction − radius), prediction + radius]. Pooling across items can over-cover low volumes and under-cover high volumes. Residuals are dependent and selection uses the same validation windows. The untouched holdout reveals realized coverage. Do not sum marginal interval endpoints to claim a joint portfolio interval.

Save the pre-test estimator as evaluation.joblib. Fit a fresh deployment estimator through the last observed date and save it under its estimator name. The dashboard offers the winner and enabled simple comparators. For a new decision date ingest updated history and train a candidate. Re-running evaluation reads the recorded holdout results. Avoid iterating model choices on these results.
