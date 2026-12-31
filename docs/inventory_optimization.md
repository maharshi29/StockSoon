# Stock policy and simulation

Inventory is simulated. Holding cost is per unit per day. Stockout penalty is per unit of lost demand. The dashboard presents a periodic-review policy with deterministic supplier lead time and service levels from 0.50 up to but excluding 1.

If a delivery takes 4 days and review happens every 3 days, a buyer needs a 7-day protection window. With 20 units on hand, 8 on order and 2 backordered, inventory position is 26. If expected protection demand is 42 units, daily error SD is 2 and desired service is 95%, protection safety stock is approximately 1.645 × 2 × √7 = 8.70. The target is 50.70 and the order rounds up to 25. This numerical example illustrates the rule.

Lead-time safety stock and protection safety stock are computed separately. The default formula assumes independent, approximately centered daily errors with stable variance. With ten complete validation origins, use the empirical service quantile of cumulative actual minus predicted demand, floored at zero. This captures some error correlation. Neither method models uncertain delivery times. Require enough forecast days for lead plus review. The service rejects shorter paths.

At each scheduled review the order is the positive gap between the target and the inventory position, rounded up. The reorder point informs the status label. It does not gate the periodic order. A healthy item can still require an order.

Critical means expected depletion before delivery or backorders greater than on-hand units. Low stock indicates position at or below the reorder point for a positive target. Overstock exceeds 1.5 times target. Other decision-ready records are healthy. Fewer than two calibration errors produce insufficient information. Slow-moving means average predicted units below one per day. Depletion uses on-hand units net of backorders and ignores pending deliveries without a scheduled arrival. A blank date means no depletion on the supplied path.

## Historical comparison

Both policies start with the last 28 pre-test days' mean times the protection period, rounded up. Orders arrive before daily demand. At each review, both methods use the same lead times, service buffer, costs and current pipeline. One uses the pre-test trailing mean and the other the forecast fixed at the holdout origin. A protection period extending past the end cycles the fixed forecast for the tail. New orders that cannot arrive inside the simulation are skipped. Actuals are consumed after decisions and shortages become lost sales. No future actual enters ordering.

| Simulated measure | Forecast | Trailing mean |
|---|---:|---:|
| Stockout series-days | 66 | 65 |
| Unmet units | 1,877 | 1,821 |
| Mean inventory per series-day | 111.04 | 120.84 |
| Fill rate | 95.75% | 95.88% |
| Holding cost in simulated units | 7,462.04 | 8,120.28 |
| Shortage cost in simulated units | 3,754.00 | 3,642.00 |

The forecast policy carried less stock and missed 56 more units. This single synthetic period gives no evidence of realized financial savings. Review [simulation.json](../reports/demo/simulation.json) and vary penalties, review frequency and service assumptions before preferring either policy.
