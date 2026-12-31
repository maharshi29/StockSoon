# Model card · Synthetic demo

**Intended use** is daily store-product sales planning for a fixed roster, with a person reviewing replenishment. Use the system as a reproducible portfolio demonstration. It has no verified retailer outcomes.

**Training data.** Seed 42, 60 item-store series, 730 days, observed synthetic sales including intermittent zeros. The final deployment model was fitted after testing, through December 30, 2024. The next 28 days refer to the dataset calendar. No real inventory balances or supplier contracts were used.

**Selected model.** LightGBM with 90 rounds, learning rate 0.075, depth cap 6 and two training threads won pooled validation. The run did not tune hyperparameters. It achieved 25.12% validation WAPE and 26.96% holdout WAPE. The holdout MAE was 7.09 units, signed bias −1.51 units, and actual 90% interval coverage 86.49%. Inspect the [run metadata](../reports/demo/report.json).

**Attribution.** Mean absolute TreeSHAP on the first projected day was about 4.03 units for the exponentially weighted mean, 3.28 for weekday, 1.95 for the 28-day median and 1.86 for yesterday's sales. These values summarize magnitude across 60 rows. Local signed values explain a particular raw prediction relative to the tree baseline. Correlation among lag features can move credit between predictors. Changes in what-if forecasts are associations. A promotion effect would need separate causal evidence.

![First-day mean absolute TreeSHAP](../reports/demo/shap.png)

**Failure modes.** Little sales history, unavailable offers, correlated errors, holiday spikes, changing assortments and stockout censoring can all bias decisions. Monitor absolute error by volume segment, unexpected missingness, bias and coverage. Recalibrate with more origins before relying on service levels. Keep the prior model available and avoid automatic replacement.
