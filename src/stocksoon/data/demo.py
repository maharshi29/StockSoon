"""Synthetic daily retail panel. No customer or retailer records."""

import numpy as np
import pandas as pd


def synthetic(stores=3, products=20, categories=4, days=730, seed=42):
    if min(stores, products, categories, days) < 1 or seed < 0:
        raise ValueError("Counts must be positive and seed non-negative")
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2023-01-01", periods=days)
    t = np.arange(days)
    holiday = dates.strftime("%m-%d").isin(["01-01", "07-04", "11-25", "12-25"])
    labels = ["Pantry", "Produce", "Home", "Drinks"]
    frames = []
    for i in range(products):
        price = rng.uniform(2, 34)
        level = rng.uniform(7, 39)
        weekly = np.array([0.88, 0.84, 0.96, 0.98, 1.12, 1.36, 1.2])[dates.dayofweek]
        annual = 1 + 0.19 * np.sin(2 * np.pi * t / 365 + i / 3)
        for j in range(stores):
            promo = np.repeat(rng.random((days + 6) // 7) < 0.12, 7)[:days]
            offer = np.round(price * (1 - 0.18 * promo) * (1 + 0.025 * (t // 365)), 2)
            mu = (
                level
                * (0.8 + 0.18 * j)
                * annual
                * weekly
                * (1 + 0.00025 * t)
                * (price / offer) ** 1.3
            )
            units = rng.poisson(mu * (1 + 0.35 * promo) * (1 + 0.55 * holiday))
            if i % 9 == 0:
                units[rng.random(days) < 0.78] = 0
            units[(t + 11 * i + j) % 183 < 2] = 0
            frames.append(
                pd.DataFrame(
                    dict(
                        date=dates,
                        product_id=f"P{i + 1:03}",
                        store_id=f"S{j + 1:02}",
                        category_id=labels[i % categories]
                        if i % categories < 4
                        else f"C{i % categories}",
                        state_id=f"Region {1 + j % 3}",
                        department_id=f"D{i % categories}",
                        units_sold=units,
                        sell_price=offer,
                        promotion=promo.astype(int),
                        event_name=np.where(holiday, "Holiday", ""),
                        is_holiday=holiday.astype(int),
                    )
                )
            )
    return pd.concat(frames, ignore_index=True)


def simulate_inventory(frame: pd.DataFrame, seed=42):
    rng = np.random.default_rng(seed)
    rows = []
    for (p, s), g in frame.groupby(["product_id", "store_id"]):
        level = g.units_sold.tail(28).mean()
        rows.append(
            dict(
                product_id=p,
                store_id=s,
                current_stock=int(level * rng.uniform(0, 26)),
                on_order=int(level * rng.integers(0, 4)),
                backorders=int(rng.integers(0, 4)),
                lead_time=int(rng.integers(2, 8)),
                review_period=5,
                holding_cost=0.04,
                penalty=2.0,
                service_level=0.95,
                simulated=True,
            )
        )
    return rows
