import numpy as np


def summaries(df):
    d = df.assign(
        weekday=df.date.dt.dayofweek,
        week=df.date.dt.to_period("W").astype(str),
        month=df.date.dt.strftime("%Y-%m"),
        year=df.date.dt.year,
        event=df.event_name.ne("").astype(int),
    )
    tables = {}
    for key in [
        "date",
        "week",
        "month",
        "year",
        "weekday",
        "category_id",
        "product_id",
        "store_id",
        "promotion",
        "event",
        "is_holiday",
    ]:
        tables[key] = d.groupby(key).units_sold.agg(["sum", "mean", "count"]).reset_index()
    p = tables["product_id"].sort_values("sum", ascending=False)
    tables.update(top=p.head(10), bottom=p.tail(10))
    g = d.groupby(["product_id", "store_id"]).units_sold
    v = g.agg(["mean", "std", "size"])
    v["zero_share"] = d.units_sold.eq(0).groupby([d.product_id, d.store_id]).mean()
    v["interval"] = 1 / (1 - v.zero_share).replace(0, np.nan)
    v["cv"] = v["std"] / v["mean"].replace(0, np.nan)
    tables["volatility"] = v.reset_index()
    tables["price"] = (
        d.dropna(subset=["sell_price"]).groupby("sell_price").units_sold.mean().reset_index()
    )
    tables["distribution"] = (
        d.units_sold.value_counts().sort_index().rename_axis("units").reset_index(name="frequency")
    )
    return tables


def explore(df):
    import matplotlib.pyplot as plt
    import seaborn as sns
    from statsmodels.graphics.tsaplots import plot_acf
    from statsmodels.tsa.seasonal import seasonal_decompose

    tables = summaries(df)
    for key, t in tables.items():
        if t.empty:
            continue
        _fig, ax = plt.subplots(figsize=(9, 3))
        if key == "volatility":
            ax.scatter(t.zero_share, t["std"])
            ax.set(xlabel="Fraction of zero days", ylabel="Daily SD (units)")
        elif key == "price":
            ax.scatter(t.sell_price, t.units_sold)
            ax.set(xlabel="Price", ylabel="Mean units sold")
        else:
            col = (
                "frequency"
                if key == "distribution"
                else ("mean" if key in ["weekday", "promotion", "event", "is_holiday"] else "sum")
            )
            t.plot(
                x=t.columns[0],
                y=col,
                kind="line" if len(t) > 30 else "bar",
                legend=False,
                ax=ax,
                color="#087e82",
            )
            ax.set_ylabel("Observations" if col == "frequency" else f"{col.title()} units")
        ax.set_title("Recorded sales by " + key.replace("_", " "))
        plt.tight_layout()
        plt.show()
        plt.close()
    plt.figure(figsize=(7, 4))
    sns.heatmap(df.select_dtypes("number").corr(), annot=True, cmap="vlag", center=0)
    plt.title("Pearson correlations")
    plt.show()
    plt.close()
    y = tables["date"].set_index("date")["sum"].asfreq("D")
    if len(y) >= 28 and y.notna().all() and y.std() > 0:
        seasonal_decompose(y, period=7).plot()
        plt.show()
        plt.close()
        plot_acf(y, lags=min(42, len(y) // 2))
        plt.title("Daily sales autocorrelation")
        plt.show()
        plt.close()
    print(
        f"Highest volume: {tables['top'].iloc[0, 0]} ({tables['top'].iloc[0, 1]:,.0f} units). "
        f"Median zero-day share: {tables['volatility'].zero_share.median():.1%}. "
        "Review intermittent items separately before planning stock."
    )
