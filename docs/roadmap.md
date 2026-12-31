# 30 days with StockSoon

Allow 45–75 minutes a day. Finish each session by explaining the output without reading the code. Use fresh DEMAND_HOME directories for experiments so the reference run stays intact.

| Day | Work through | Evidence to keep |
|---:|---|---|
| 1 | Install the locked environment and run demo | A working overview and health response |
| 2 | Trace argparse, bootstrap and server startup | A short process diagram with ports |
| 3 | Change synthetic seed, stores and products | Two distribution summaries |
| 4 | Inject duplicates, gaps and returns in a copy | A table of rejection and cleaning policies |
| 5 | Read the two-day M5 test fixture | A hand-checked calendar and price join |
| 6 | Run 01_retail_eda and inspect weekday patterns | A chart and one supported observation |
| 7 | Compare intermittent and steady products | A shortlist based on zero share and volatility |
| 8 | Trace the Panel axes and first valid example | Three lags computed manually |
| 9 | Recalculate a rolling mean and group aggregate | A test against one feature row |
| 10 | Change future values and rerun leakage tests | A brief explanation of temporal isolation |
| 11 | Reproduce weekly and mean baselines | A 14-day forecast for one series |
| 12 | Fit a linear model and inspect its scaler | Training means checked against the fold |
| 13 | Vary random forest depth in an experiment | Fit time and validation error |
| 14 | Compare LightGBM and XGBoost | A description of how each controls complexity |
| 15 | Inspect seasonal smoothing for one product | A seasonal path and a limitation |
| 16 | Walk through all origins in backtest.py | A timeline with the holdout marked |
| 17 | Calculate MAE, WAPE and bias by hand | A spreadsheet or assertion matching score |
| 18 | Run a two-trial search on the small sample | Trial history and parameter comparison |
| 19 | Run 02_forecast_lab and reload the model | Equal predictions before and after persistence |
| 20 | Compare interval coverage and width by horizon | A calibration diagnosis |
| 21 | Inspect global and first-series SHAP | A signed attribution with a causal caveat |
| 22 | Recalculate one reorder recommendation | Position, protection demand and rounded order |
| 23 | Review both inventory policies | A fill-rate versus inventory tradeoff |
| 24 | Inspect the database schema and migration | Trace one forecast back to the dataset |
| 25 | Test an API request and an invalid horizon | A 201 response and a 422 response |
| 26 | Follow a Streamlit action through Client | A saved CSV and a request ID |
| 27 | Read job status transitions and tracking | A model version and training report |
| 28 | Score an extended snapshot, promote and roll back | A release decision using validation evidence |
| 29 | Run CI commands and review Compose | A test report and service dependency map |
| 30 | Practice the project explanation and ten questions | A three-minute demonstration with limitations |

For day 28 use `tests/end_to_end/test_api.py` as a reproducible example. For day 29 a Docker host is required for the image build. Describe any unavailable checks accurately.
