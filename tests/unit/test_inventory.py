import pandas as pd
import pytest

from stocksoon.data.demo import simulate_inventory, synthetic
from stocksoon.inventory.policy import buffer, recommend


def test_policy():
    i = simulate_inventory(synthetic(1, 1))[0]
    i.update(current_stock=2, on_order=3, backorders=1, lead_time=4, review_period=3)
    d = pd.DataFrame(
        dict(
            date=range(7),
            prediction=[2] * 7,
            actual=[1, 2, 3, 1, 2, 3, 2],
            horizon=range(1, 8),
            origin="A",
        )
    )
    r = recommend(i, d, d)
    assert r["position"] == 4 and r["status"] == "Critical" and r["days_remaining"] == 0
    assert r["safety_stock"] == pytest.approx(1.64485 * d.actual.std() * 2, rel=1e-4)
    assert r["reorder_point"] == 8 + r["safety_stock"] and r["order"] == 14
    assert recommend(i, d, d.iloc[:0])["order"] is None
    with pytest.raises(ValueError):
        recommend(i, d.head(), d)
    assert buffer(pd.concat([d.assign(origin=i) for i in range(12)]), 3, 0.95) == 0
