# Benchmark evidence

The files in this folder describe a seeded, synthetic experiment. [Reproduction guide](../../docs/reproduce.md) · [Model card](../../docs/model_card.md) · [Audit](../../AUDIT_REPORT.md)

| Question | Evidence |
|---|---|
| How was the model chosen? | [Eight candidates](comparison.csv), [fold scores](folds.csv) and [grouped validation errors](validation_groups.csv) |
| Which features, dates and parameters were used? | [Run metadata](report.json), [importance values](importance.json), [tree importance](importance.png) and [SHAP magnitudes](shap.png) |
| How did the selected configuration perform on unseen dates? | [Holdout metrics](test.json), [predictions joined to actuals](test.csv) and [errors by group](test_groups.csv) |
| What was predicted after refitting on all data? | [Next 28 days](future.csv) and [recommended quantities](inventory.csv) using simulated stock |
| What happened in the historical simulation? | [Both policies](simulation.json) and [the assumptions](../../docs/inventory_optimization.md) |
| What was checked independently? | [Arithmetic and reloaded forecasts](independent_check.json) and [package statement coverage](coverage.txt) |

The holdout covers December 3–30, 2024. The forward forecast starts December 31. Future sales in that forecast have no observed ground truth here. The inventory comparison uses the holdout forecast from the earlier fit. Treat WAPE and coverage in the files as fractions. A value of 0.25 means 25%.

The complete training directory includes additional artifacts such as per-row validation predictions and serialized estimators. Regenerate them locally with the default configuration. Never load an untrusted joblib file.
