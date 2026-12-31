# StockSoon dashboard tour

These captures show the local Streamlit app running in Chromium at 1480 × 1160 with the synthetic demo. The displayed IDs belong to that run. Forecast dates follow the dataset calendar. [Launch instructions](../README.md#quick-start) · [Measured results](../README.md#results-and-limitations)

## 1. Executive overview

Read the solid sales line and the dashed future path. A product may be at risk in one store and overstocked in another.

![Recorded sales, 28-day projection, portfolio metrics and store totals](images/overview.png)

## 2. Data management

Check the current snapshot and quality summary before training. Try the [400-row sample](../data/sample/example.csv) on a separate snapshot.

![File import controls and data quality summary](images/data.png)

## 3. Exploratory analysis

Follow a series across the calendar. A high share of zero-sales days can indicate intermittent demand or unavailable stock.

![Exploration controls and historical summary plots](images/eda.png)

## 4. Demand forecasting

Generate a 7-, 14- or 28-day forecast and download the daily values. The shaded band represents uncertainty for individual dates.

![Forecast selection and daily prediction interval](images/forecast.png)

## 5. Model performance

Compare the validation ranking with the selected model's held-out performance. Review errors and the gap between target and measured coverage.

![Validation comparison and holdout diagnostics](images/models.png)

## 6. Inventory optimization

Calculate replenishment using the initial simulated balances. The separate historical simulation compares two policies under the same demand path.

![Replenishment controls and calculated order recommendations](images/inventory.png)

## 7. Model monitoring

Select later observed sales to score forecasts. A fresh demo has no matching future actuals. [Monitoring rules](monitoring.md) describe the candidate and rollback workflow.

![Monitoring overview with review signals and training controls](images/monitor.png)

## 8. What-if analysis

Change a planned price or promotion and compare order quantities. Scenario changes show model sensitivity and cannot establish a causal promotion effect.

![What-if inputs and the comparison of planned scenarios](images/scenario.png)
