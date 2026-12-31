# Data contract and M5

## Normalized sales

Use one record per product, store and local calendar day. The four required fields are `date` (YYYY-MM-DD), `product_id`, `store_id` and non-negative numeric `units_sold`. The loader retains string codes, trims whitespace and rejects empty IDs, spreadsheet formula prefixes and control characters. Prices must be finite and non-negative when present. Boolean flags use 0 or 1.

Optional fields include category_id, state_id, department_id, sell_price, promotion, event_name and is_holiday. Missing classifications default to Unknown. Each product must map to one category across stores and dates because the catalog stores a single category per product. CSV identifiers such as NA and 007 are preserved. Use a blank field for unavailable optional values. Dates in CSV must use the YYYY-MM-DD format. Numeric epoch values and timezone-bearing timestamps are rejected. Blank event names mean no known event. Missing price remains null in storage. Features carry past prices forward within the series and use zero before the first known quote. Missing promotion or holiday flags map to zero in the model. That convention can mask missing information. Recorded sales may understate actual demand when shelves are empty.

The default policies reject duplicate keys, negative sales and missing days between a series' first date and the common end date. Explicit API query parameters allow `duplicates=last` in file order, `returns=clip` for negative quantities and `missing=zero` for confirmed closed or zero-sales days. The quality report records source nulls, duplicates and missing dates, plus accepted rows, columns and bounds. Invalid uploads return 422 and never receive a dataset ID. Inventory starts simulated for every imported series. Review missing data before fitting. At least one series needs 57 days before the first validation window. For the default split supply 169 or more daily dates.

## Import

```bash
python -m stocksoon prepare-data --input data/sample/example.csv
python -m stocksoon prepare-data --input data/processed/retail.parquet
```

The second command expects your own file. Use the printed dataset ID with `train --dataset ID`. The dashboard and upload endpoint accept a single CSV or Parquet, limited to 25 MiB by default. Restrict access to trusted operators. Parquet metadata is checked before upload decoding. More than one million rows or a reported decoded size over ten times the upload limit requires CLI processing. This check does not guarantee bounded peak memory.

## Competition data

Use the [M5 evaluation guide](m5.md) to prepare all 30,490 series in `data/processed/m5`, reproduce the published results or load a cross-store sample into the dashboard. The commands below are a separate option for importing individual partitions into the application database under `runtime/`.

Sign in to [M5 Forecasting Accuracy](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data), review and accept the rules if eligible and use the authorized download. Extract calendar.csv, sell_prices.csv and sales_train_evaluation.csv or sales_train_validation.csv into data/raw/m5. Evaluation takes precedence when both exist. Keep competition files and credentials outside version control.

```bash
python -m stocksoon prepare-data --m5 data/raw/m5 --size small
python -m stocksoon prepare-data --m5 data/raw/m5 --size medium --chunk 64
python -m stocksoon prepare-data --m5 data/raw/m5 --size full --chunk 64
```

Choose one size. Small reads the first 60 series and medium the first 600. Full streams all sales rows. `--limit 100` overrides the size. The sample is ordered, so category and store coverage may be narrow. A chunk of 64 keeps the default small sample in one panel. Each partition prints a separate dataset ID. Use these IDs independently. For a larger single panel increase chunk size only after profiling memory. Full conversion also duplicates accepted records in SQL and can need substantial time and disk.

The converter streams price rows into temporary store buckets, restricts items before reading prices, melts only d_N columns and joins d to the calendar. A second join uses store_id, item_id and wm_yr_wk. Item, cat and dept become product, category and department. The first event is retained and National marks the holiday proxy. Promotion stays unknown. Float32 measures and categorical metadata reduce partition size. A fixture verifies out-of-order dates, a missing quote and exclusion of an unrelated price. Results for separate partitions are not an official M5 benchmark.
