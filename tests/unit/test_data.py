import pandas as pd
import pytest

from stocksoon.data.demo import simulate_inventory, synthetic
from stocksoon.data.eda import summaries
from stocksoon.data.ingest import m5, m5_calendar, read_file, validate


def test_organizer_calendar_requires_contiguous_ordered_days(tmp_path):
    path = tmp_path / "calendar.csv"
    dates = pd.date_range("2011-01-29", "2016-06-19")
    frame = pd.DataFrame(dict(date=dates, wm_yr_wk=1, event_name_1="", event_type_1=""))
    frame.to_csv(path, index=False)
    cal = m5_calendar(path)
    assert cal.d.iloc[[0, 1940, 1941, -1]].tolist() == ["d_1", "d_1941", "d_1942", "d_1969"]
    for invalid in [frame.iloc[1:], frame.iloc[::-1]]:
        invalid.to_csv(path, index=False)
        with pytest.raises(ValueError, match="complete ordered"):
            m5_calendar(path)


def test_demo():
    df = synthetic()
    assert df.equals(synthetic()) and len(df) == 43800 and df.units_sold.min() == 0
    assert len(simulate_inventory(df)) == 60


def test_policies():
    d = synthetic(1, 1, days=60)
    for bad in [
        d.drop(columns="date"),
        d.drop(index=5),
        pd.concat([d, d]),
        d.assign(units_sold=-1),
        d.assign(date="no"),
        d.assign(product_id=""),
        d.assign(is_holiday=3),
        d.assign(sell_price=-1),
    ]:
        with pytest.raises(ValueError):
            validate(bad)
    x, q = validate(pd.concat([d, d]).drop(index=4).assign(units_sold=-1), "last", "clip", "zero")
    assert (
        len(x) == 60
        and q["missing_dates"] == 1
        and q["duplicates"] == 59
        and not x.units_sold.any()
    )
    assert summaries(d)["date"]["sum"].sum() == d.units_sold.sum()


def test_m5(tmp_path):
    for name, rows in {
        "sales_train_validation": "item_id,store_id,cat_id,state_id,dept_id,d_1,d_2\nA,S,C,CA,D,3,9",
        "calendar": "date,d,wm_yr_wk,event_name_1,event_type_1\n2023-01-02,d_2,5,Fest,National\n2023-01-01,d_1,4,,",
        "sell_prices": "store_id,item_id,wm_yr_wk,sell_price\nS,A,5,2.5\nS,B,5,9",
    }.items():
        (tmp_path / f"{name}.csv").write_text(rows)
    x = read_file(next(m5(tmp_path, tmp_path)))
    assert (
        x.units_sold.tolist() == [3, 9]
        and pd.isna(x.sell_price[0])
        and x.sell_price[1] == 2.5
        and x.promotion.isna().all()
    )
