import numpy as np

from stocksoon.data.demo import synthetic
from stocksoon.features.panel import Panel


class Add:
    def predict(self, x, i):
        return x.lag_1.to_numpy() + 1


def test_history():
    d = synthetic(2, 2, days=90)
    p = Panel(d)
    x, _t = p.training(60)
    assert np.array_equal(x.lag_7[:4], p.y[49])
    assert np.allclose(x.mean_7[:4], p.y[49:56].mean(0))
    assert np.allclose(x.price_change[:4], p.price[56] - p.price[55])
    assert x.dow[0] == p.dates[56].dayofweek
    d.loc[d.date >= p.dates[60], ["units_sold", "sell_price", "promotion"]] = 999
    q = Panel(d)
    assert x.equals(q.training(60)[0])
    assert np.array_equal(p.future(Add(), 60, 28), q.future(Add(), 60, 28))
    assert np.allclose(q.future(Add(), 60, 7)[6], p.y[59] + 7)
    d.loc[d.date == p.dates[56], "units_sold"] = 800
    assert Panel(d).training(60)[0].iloc[:4].equals(x.iloc[:4])
