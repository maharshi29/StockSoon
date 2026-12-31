# Feature dictionary

`Panel` stores dates along the first axis and sorted product-store keys along the second. `training(end)` feeds `step` slices ending strictly before each label. `future` calls the same function and appends a vector of non-negative predictions. Numeric predictors are float32 in the saved column order. Schema mismatch raises an error. Date alignment comes from the validated daily grid. A missing record cannot silently shift a weekly lag.

| Column or pattern | Calculation and purpose |
|---|---|
| day, month, year, dow | Calendar day, month, year and weekday starting Monday at zero. Capture day-specific effects. |
| week, quarter | ISO week number and calendar quarter for broader cycles. |
| weekend, month_start, month_end | Binary shopping-calendar boundaries. |
| week_sin, week_cos | Sine and cosine of 2π times weekday / 7. Sunday and Monday stay close. |
| year_sin, year_cos | Annual phase from day of year / 365.25. |
| promotion, is_holiday, event | Planned or historical indicators. Event indicates a non-empty name. Public scenarios supply constant promotion and price. Future holiday and event flags default to zero. |
| lag_1, lag_7, lag_14, lag_21, lag_28, lag_56 | Earlier series values in exact days. A seven-day lag aligns weekdays. |
| mean_W, std_W | Prior W-day mean and population standard deviation, for W in 7, 14, 28, 56. |
| min_W, max_W, median_W | Prior window range and robust center for the same four windows. |
| zero_W | Fraction of prior W days at zero for intermittent sales. |
| ewma | Normalized weighted mean of 56 earlier values. Each step into the past multiplies the weight by 0.85. |
| trend, growth | Last seven-day mean minus preceding seven-day mean. Growth divides the difference by that previous mean plus one. |
| price | Day's historical offer during fitting. At inference use a supplied plan or the last known price. |
| price_change | Price minus the prior quote. |
| historical_price, relative_price | Prior 28-day average price and current offer divided by that average floored at 0.01. |
| product_id_mean, store_id_mean, category_id_mean | Past 28-day total divided by available series-days for each group. Only prior values or earlier forecasts enter these means. |

Identifiers define groups, with no learned ordinal interpretation. Unknown category labels form their own groups. Changing the roster or category for a deployed snapshot requires a new dataset version. Training skips rows without a full 56-day warm-up. For a short history the forecasting fallback repeats a recursive recent mean of available values. A series with no history at the origin remains absent from scoring and recursive group averages until a later origin has observations. It does not consume training capacity. The forecast buffer retains 56 prior days plus the requested horizon. Cold starts carry greater uncertainty.

**Worked example.** At the end of Sunday, Monday's lag_1 is Sunday's observed sale and lag_7 is the preceding Monday's sale. Tuesday's lag_1 becomes Monday's estimate. A 7-day window moves forward one day and includes that estimate. Use tests/unit/test_features.py and tests/unit/test_edges.py to see how these boundaries are tested.
