# Reading the experiment

Use [comparison.csv](../reports/demo/comparison.csv) for pooled validation, [folds.csv](../reports/demo/folds.csv) for instability and [test.json](../reports/demo/test.json) for the one-time holdout. The model directory additionally includes validation.parquet, test.csv and separate grouped CSVs by model and fold, product, store, category, series and lead day. Grouped metrics recompute from rows. WAPE and coverage are fractions.

Let a be actual units, p be predicted units and e = p − a.

| Metric | Calculation and interpretation |
|---|---|
| MAE | Mean absolute error in units. |
| RMSE | Square root of mean squared error. More sensitive to spikes. |
| WAPE | Sum of absolute errors divided by total absolute actual units. High-volume items dominate. |
| SMAPE | Mean of 2 times absolute error divided by the sum of absolute actual and predicted units. Omit zero-zero pairs. |
| Bias | Mean e. A negative value means forecasts were low on average. |
| MASE | Mean absolute error scaled per row by the series' in-training mean absolute seven-day difference. |
| RMSSE | Square root of the mean of squared errors divided by the respective in-training mean squared seven-day differences. This is an unweighted row aggregation with no M5 hierarchy or revenue weighting. |
| Coverage and width | Share of observations inside inclusive bounds and mean upper minus lower bound. |
| Pinball | At each tail q, average max(q × (a − limit), (q − 1) × (a − limit)). At 90% the tails are 0.05 and 0.95. |

Undefined denominators yield null. Scaled metrics omit series with zero or unavailable training scales. Relative gain equals 1 − candidate WAPE / weekly WAPE and is undefined for a zero baseline. RSS is a process snapshot in decimal MB. Fit and prediction seconds omit feature preparation and report generation.

In the demo the best two models are close. Look for persistent rank changes by fold. A large relative gain over weekly naive does not settle whether the inventory policy is appropriate. Compare the simulation and observed undercoverage before setting a service target.
