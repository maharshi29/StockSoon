# 64 technical interview questions with answers

## Data and business problem

1. **What does this project predict?** Daily recorded units for an item in a store over the next 7, 14 or 28 days. Sales are a proxy for demand because stockouts can censor purchases.
2. **Why use an item-store pair?** An item sells at different rates across locations. A pooled total cannot tell a buyer where to send inventory.
3. **What makes the demo reproducible?** A fixed generator seed, deterministic model settings, pinned packages, recorded cutoffs and saved configuration. Numerical libraries can still vary across machines.
4. **Why reject missing days?** Row-based shifts have calendar meaning only on a daily grid. Missing data could represent a reporting outage.
5. **How are returns handled?** Negative sales fail by default. An explicit clipping policy can replace negatives with zero if that matches the business definition.
6. **How are M5 prices joined?** Map d_N to calendar dates and week codes, then merge by store, item and wm_yr_wk. Validate a many-to-one join to prevent multiplying sales.
7. **How is memory controlled?** Select sales rows before melting, stream price buckets, use compact Parquet partitions and cap the recent whole days in a training matrix.
8. **What does a large zero-day share suggest?** Demand may be intermittent, or stockouts and missing reports may hide sales. Inspect availability before interpreting it as customer behavior.

## Time-series features

9. **Why is a random split invalid here?** Later outcomes could enter the training history for earlier decisions. Chronological splits reproduce what a forecaster knew.
10. **How does lag_7 differ from mean_7?** One uses the exact value a week earlier. The other averages the previous seven days.
11. **How do you prevent a rolling mean from containing its label?** Pass only the outcome matrix before the target index into the feature routine. The latest available row is yesterday.
12. **Why encode weekday using a sine and cosine pair?** The two coordinates describe a circle, placing Sunday beside Monday and distinguishing opposite phases.
13. **What does EWMA capture?** A recent demand level with declining influence from older observations. In this implementation the last 56 values receive normalized exponential weights.
14. **How do you prevent cross-store leakage?** Each matrix column has a fixed product-store key. Group averages use only past rows. Predict all columns before appending any result.
15. **Can tomorrow's price be a predictor?** Yes when the plan is known at the origin. Otherwise carry the last observed quote. Reading the realized validation price would be optimistic.
16. **How do new products behave?** For fewer than 56 available days the recursive fallback averages up to seven recent values. A completely unseen item requires a new snapshot.
17. **How would you detect leakage automatically?** Replace held-out quantities and prices with extreme values, refit at the same origin and assert identical earlier features and forecasts.
18. **What is training-serving skew?** Features or transformations differ between fitting and inference. Shared step logic and column checks reduce skew, though future offer uncertainty remains.

## Models and evaluation

19. **What is seasonal naive?** Repeat the value observed on the same weekday last week. In a recursive 28-day forecast this repeats the last weekly profile.
20. **Why include simple baselines?** They quantify the improvement a more complex model must justify relative to something easy to operate.
21. **Why use a global tree model?** It learns common relationships across series. Group history, prices and recent scale still let individual series behave differently.
22. **How does a random forest reduce variance?** It averages trees trained with random samples and feature subsets. Lower correlation among their errors makes averaging more useful.
23. **How does boosting differ?** New trees sequentially correct remaining loss gradients. Learning rate, tree size and rounds jointly determine capacity.
24. **Why can LightGBM overfit?** Best-first leaf growth can concentrate splits in small regions. Bound depth and leaves, require minimum samples and check later dates.
25. **What does XGBoost regularize?** Leaf weights and tree complexity affect its objective. Minimum child weight, shrinkage and subsampling further control fitting.
26. **Why standardize a linear model?** It improves numerical scale and makes coefficients more comparable. It does not remove correlations among overlapping lag and rolling features.
27. **When might ETS help?** A stable local level and repeating seasonal pattern can be described compactly without cross-series features. Unexpected promotions remain hard.
28. **How does a recursive forecast work?** Predict the next date, append those predictions to history, update features and repeat. Errors can propagate into later dates.
29. **What would direct forecasting change?** A separate target for each lead day avoids feeding earlier errors back, at the cost of more models or a more complex multi-output fit.
30. **Why three expanding windows?** They observe the same method at different origins and allow training records to grow. A cap limits the effective window for large panels.
31. **What information does Optuna use?** Its objective pools validation forecasts across chronological folds. The final 28 days are never passed as evaluation outcomes to the objective.
32. **How does model selection handle ties?** Sort by pooled WAPE, then lower MAE, then estimator name. Undefined WAPE sorts after valid values.
33. **What was the measured improvement?** On the synthetic validation rows LightGBM achieved 25.12% WAPE against 33.49% for weekly naive, about 24.98% relative reduction using unrounded values.
34. **What does holdout WAPE of 26.96% mean?** Total absolute error was about 26.96% of total recorded units. It does not represent a classification accuracy.
35. **Why report both MAE and RMSE?** MAE is typical absolute unit error. Squaring emphasizes occasional large misses in RMSE.
36. **What happens for all-zero actuals?** WAPE is undefined. Absolute errors remain usable and SMAPE skips both-zero observations.
37. **What do MASE and RMSSE scale against?** In-sample seasonal differences at a lag of seven within each series. Constant-series zero scales are excluded and reported as undefined when no valid rows remain.
38. **Is the project reporting official M5 WRMSSE?** No. A competition score requires hierarchical aggregation and specific revenue weights in addition to scaling.
39. **Why persist two fits?** The evaluation fit excludes the holdout. The deployment fit can use every observation after evaluation is frozen.
40. **Why avoid rounding before scoring?** A conditional expected value can be fractional. Order quantities must be integers, but premature rounding changes measured model error.

## Uncertainty, explanations and inventory

41. **How are bounds estimated?** Take the chosen quantile of absolute validation errors by lead day. Use pooled errors when fewer than 30 are available. Clip the lower endpoint at zero.
42. **What does 86.49% coverage at a 90% target imply?** More holdout observations fell outside than intended. Investigate changing variance, volume segments and calibration sample size.
43. **What does pinball loss penalize?** It weights overprediction and underprediction asymmetrically for a selected quantile, encouraging a correctly placed tail.
44. **How would you explain SHAP?** Signed feature contributions decompose a model output relative to a reference expectation. Mean absolute values summarize magnitude across the sampled rows.
45. **Does SHAP reveal the true effect of promotions?** No. The model may associate promotions with seasonality and prior sales. Causal estimation needs additional assumptions or experimentation.
46. **Why distinguish position from on-hand inventory?** Position includes orders in transit and subtracts backorders. On-hand stock determines what can satisfy immediate demand.
47. **Where does the square-root safety factor come from?** Independent equal-variance daily errors have variances that add. The standard deviation of the sum grows with the square root of the number of days.
48. **When is the cumulative error method preferable?** With enough complete forecast origins, empirical cumulative underprediction can reflect serial dependence that a daily independence formula ignores.
49. **What is a protection period?** Lead time plus the interval until the next review. A periodic buyer must cover expected demand over both periods.
50. **What did the simulation demonstrate?** The forecast policy carried about 9.8 fewer units per series-day on average but missed 56 additional units. This tradeoff is specific to the synthetic assumptions.

## Engineering and operations

51. **Why return HTTP 202 for training?** The job has been accepted and may still fail. Clients can poll the job ID without keeping a long HTTP connection open.
52. **What prevents a partial forecast write?** A SQLAlchemy transaction includes the header and values. An error rolls back both. A uniqueness constraint protects each series and date in the run.
53. **How do Redis and Celery interact?** Redis brokers a job ID. The worker loads the snapshot, trains locally against shared storage and records state in SQL. Broker health alone cannot prove completion.
54. **How do you measure post-deployment accuracy?** Match each run's origin and future target dates against the same product and store in a later snapshot. Only observed matches are scored.
55. **How is promotion controlled?** A candidate needs defined validation WAPE at least as good as weekly. With an existing champion it also needs matching origins and no regression. An archived model supports rollback.
56. **What would you harden before serving real retailers?** Add tenant-aware authorization, audited secrets, quotas, artifact integrity checks, durable retry handling, recovery tests and real observation monitoring. Validate prediction quality against each retailer's own decision timeline.

## Review the actual implementation

57. **Can the mere presence of a future SKU cause leakage?** Yes. If it contributes a zero to tomorrow's store average before launch, other forecasts change. The regression fixture appends a late SKU and checks that a flat 10-unit series stays at 10 and still contributes exactly 28 scored rows.
58. **Why could a healthy product still get an order?** The status uses a lead-time reorder point. At a scheduled review the order covers lead time plus the review period. A position above the reorder point can still be below that larger target.
59. **Which model won the first validation window?** XGBoost. LightGBM won the other two and had slightly lower pooled WAPE. The difference is small enough to warrant additional origins.
60. **How would you verify a rounded order from the dashboard?** For P002 in S01, add 69 and 63, then subtract three. The 129-unit position falls 63.66 below the initial target. The suggested order is 64.
61. **How does the checker verify saved metrics?** It joins the predictions to the input snapshot, reconstructs seasonal denominators at each cutoff and compares its own arithmetic with the stored scores.
62. **What can a replay test miss?** A completed job returns its existing version, but an interrupted worker may leave a running job without registered artifacts. Recovery needs stale-job detection and reconciliation.
63. **Why can two demand policies have different costs and fill rates?** Inventory incurs daily holding cost and missed sales incur a penalty. Those assumptions assign a value to each outcome. A purchasing team might also require a minimum fill rate.
64. **What would you test with more data?** Compare errors by demand volume, item age and promotion status across more rolling origins. Recalibrate on older windows and measure coverage on a fresh later period.
