"""StockSoon views use HTTP only. All forecasts, metrics and policies live on the server."""

import datetime as dt
from pathlib import Path

import httpx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from stocksoon.api.client import Client

st.set_page_config(page_title="StockSoon · Retail planning", layout="wide", page_icon="📈")
NAVY = "#173c61"
TEAL = "#00877d"
COLORS = [TEAL, NAVY, "#6f9bc1", "#eba954", "#755da6"]
st.markdown(
    """<style>
[data-testid=stHeader]{background:transparent;height:2rem}
.block-container{padding-top:2.6rem;padding-bottom:3rem;max-width:1540px}
[data-testid=stSidebar]{border-right:1px solid #e0e8ed}
[data-testid=stSidebar] > div:first-child{background:#fff}
[data-testid=stSidebarUserContent]{padding-top:2.4rem}
[data-testid=stSidebar] [role=radiogroup]{gap:4px}
[data-testid=stSidebar] [role=radiogroup] label{margin:0;border-radius:8px;padding:10px 12px;width:100%}
[data-testid=stSidebar] [role=radiogroup] label:has(input:checked){background:#def4ef;color:#00695f}
[data-testid=stSidebar] [role=radiogroup] label:hover{background:#eef6f5}
[data-testid=stSidebar] [role=radiogroup] label > div:first-child{display:none}
[data-testid=stSidebar] [role=radiogroup] p{font-size:.94rem;font-weight:550}
h1{font-size:2.1rem!important;letter-spacing:-1.1px;padding:0 0 .2rem!important}
h3{font-size:1.1rem!important;letter-spacing:-.25px}
[data-testid=stMetric]{padding:15px 18px;background:white;border:1px solid #deE6ed;border-radius:12px}
[data-testid=stMetricValue]{font-size:1.75rem;letter-spacing:-.8px;font-weight:650}
[data-testid=stMetricLabel] p{font-size:13px;color:#50667c}
[data-testid=stVerticalBlockBorderWrapper]{border-color:#dfe7ed!important}
div[data-testid=stVerticalBlock]:has(>div>div>div>div>.cardtag){background:white}
.brand{font-size:26px;font-weight:800;letter-spacing:-1.3px;margin-bottom:16px}
.brand span{color:#00877d}
.wordmark{display:inline-block;background:#007d74;color:white;padding:5px 10px;margin-right:9px;border-radius:9px}
.eyebrow{color:#00766c;letter-spacing:1.6px;font-weight:700;font-size:11px;text-transform:uppercase}
</style>""",
    unsafe_allow_html=True,
)


@st.cache_resource
def client():
    return Client()


api = client()
pages = [
    "Executive overview",
    "Data management",
    "Exploratory analysis",
    "Demand forecasting",
    "Model performance",
    "Inventory optimization",
    "Model monitoring",
    "What-if analysis",
]


def plot(fig, height=310):
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=12, t=10, b=4),
        font=dict(color="#486279", size=12),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        hovermode="x unified",
        legend=dict(orientation="h", y=1.02, x=0, yanchor="bottom"),
        colorway=COLORS,
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#e5ebf0", zeroline=False)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def heading(label):
    st.markdown("### " + label)


def cards(items):
    for c, (title, value) in zip(st.columns(len(items)), items, strict=False):
        c.metric(title, value)


def pct(v):
    return "—" if v is None else f"{v:.2%}"


def path_chart(history, future, band=False):
    fig = go.Figure()
    fig.add_scatter(
        x=history.date,
        y=history.units_sold,
        name="Recorded sales",
        line=dict(color=NAVY, width=2.3),
    )
    if band:
        fig.add_scatter(
            x=future.date, y=future.upper, line=dict(width=0), hoverinfo="skip", showlegend=False
        )
        fig.add_scatter(
            x=future.date,
            y=future.lower,
            line=dict(width=0),
            fill="tonexty",
            fillcolor="rgba(0,141,128,.14)",
            name=f"{future.nominal.iloc[0]:.0%} target interval",
        )
    fig.add_scatter(
        x=future.date,
        y=future.prediction,
        name="Forecast",
        line=dict(color=TEAL, width=2.7, dash="dash"),
    )
    fig.add_vrect(
        x0=future.date.iloc[0], x1=future.date.iloc[-1], fillcolor=TEAL, opacity=0.045, line_width=0
    )
    fig.update_yaxes(title="Units / day", rangemode="tozero")
    plot(fig, 290)


def download(df, label):
    st.download_button("Download CSV", df.to_csv(index=False), label + ".csv", "text/csv")


def table(data):
    st.dataframe(pd.DataFrame(data), hide_index=True, width="stretch")


def card():
    return st.container(border=True)


def bar(d, x, y, title):
    heading(title)
    plot(px.bar(d, x=x, y=y, color_discrete_sequence=[TEAL]), 245)


def overview():
    v = api.get("analytics/overview", **args)
    cards(
        [
            ("Historical units", f"{v['units']:,.0f}"),
            ("Next 28 days · units", f"{v['future']:,.0f}"),
            ("Active products", v["products"]),
            ("Stores", v["stores"]),
        ]
    )
    cards(
        [
            ("Test WAPE", pct(v["wape"])),
            ("Products at risk", v["risk"]),
            ("Overstocked products", v["overstock"]),
            ("Suggested order · units", f"{v['order']:,}"),
        ]
    )
    with card():
        heading("Daily demand")
        path_chart(pd.DataFrame(v["history"]), pd.DataFrame(v["forecast"]))
    for c, k, label in zip(
        st.columns(3),
        ["category_id", "product_id", "store_id"],
        ["Category mix", "Top products", "Store performance"],
        strict=False,
    ):
        data = v["mix"][k]
        with c, card():
            heading(label)
            if k == "category_id":
                fig = go.Figure(
                    go.Pie(
                        labels=list(data),
                        values=list(data.values()),
                        hole=0.63,
                        textinfo="percent",
                        marker_colors=COLORS,
                    )
                )
            else:
                s = pd.Series(data).head(5).sort_values()
                fig = go.Figure(
                    go.Bar(
                        x=s.values,
                        y=s.index,
                        orientation="h",
                        marker_color=TEAL if k == "product_id" else NAVY,
                    )
                )
                fig.update_xaxes(title="Units sold")
            plot(fig, 220)
    st.caption(
        "Stock figures use simulated inventory. Risk and overstock counts can overlap across stores."
    )


def manage():
    left, right = st.columns([2, 1])
    with left, card():
        heading("Import daily sales")
        f = st.file_uploader("CSV or Parquet · up to 25 MB", type=["csv", "parquet"])
        if f and st.button("Validate and import", type="primary"):
            created = api.call("POST", "datasets/upload", files={"file": (f.name, f.getvalue())})
            st.session_state.dataset = created["dataset_id"]
            st.rerun()
    with right, card():
        heading("Try a sample")
        if st.button("Generate demo data"):
            st.session_state.dataset = api.post("datasets/demo")["dataset_id"]
            st.rerun()
        st.download_button(
            "Sample CSV", Path("data/sample/example.csv").read_bytes(), "example.csv", "text/csv"
        )
    q = api.get(f"datasets/{key}/quality")
    cards(
        [
            ("Rows", f"{q['rows']:,}"),
            ("Products", q["products"]),
            ("Missing days", q["missing_dates"]),
            ("Duplicates", q["duplicates"]),
        ]
    )
    if st.button("Train models", type="primary"):
        st.success("Training queued · " + api.post("training", **args)["job_id"])
    table(api.get("training", **args))
    with st.expander("Quality report and missing fields"):
        st.json(q)
    heading("First 100 rows")
    table(api.get(f"datasets/{key}")["preview"])


def choose(both=False):
    a, b = st.columns(2)
    items = api.get("inventory", **args)
    options = sorted({v["product_id"] for v in items})
    product = a.selectbox(
        "Product", ([None] if both else []) + options, format_func=lambda s: s or "All products"
    )
    stores = sorted({v["store_id"] for v in items if not product or v["product_id"] == product})
    store = b.selectbox(
        "Store", ([None] if both else []) + stores, format_func=lambda s: s or "All stores"
    )
    return dict(product_id=product, store_id=store)


def explore():
    selected = choose(True)
    a, b = st.columns(2)
    categories = api.get("categories", **args)
    if selected["product_id"]:
        # Avoid contradictory item and category filters.
        categories = [
            r["category"]
            for r in api.get("products", limit=2000, **args)
            if r["code"] == selected["product_id"]
        ]
    cat = a.selectbox(
        "Category",
        [None, *categories],
        format_func=lambda s: s or "All categories",
    )
    dates = b.date_input(
        "Period", [dt.date.fromisoformat(info["data"][k]) for k in ["start", "end"]]
    )
    if len(dates) != 2:
        st.stop()
    t = api.get(
        "analytics/trends", **args, **selected, category_id=cat, start=dates[0], end=dates[1]
    )
    d = pd.DataFrame(t["date"])
    d.date = pd.to_datetime(d.date)
    heading("Daily units sold")
    plot(px.line(d, x="date", y="sum", labels={"sum": "Units"}))
    heading("Sales calendar · units")
    d["week"] = d.date - pd.to_timedelta(d.date.dt.dayofweek, unit="D")
    d["day"] = d.date.dt.dayofweek
    plot(
        px.imshow(
            d.pivot(index="day", columns="week", values="sum"),
            aspect="auto",
            color_continuous_scale="Teal",
            labels=dict(y="Monday = 0", color="Units"),
        ),
        230,
    )
    for names in [
        [("weekday", "mean", "Average units · Monday = 0"), ("month", "sum", "Monthly units")],
        [
            ("distribution", "frequency", "Recorded unit counts"),
            ("promotion", "mean", "Mean units by promotion flag"),
        ],
    ]:
        for col, (k, y, title) in zip(st.columns(2), names, strict=False):
            with col, card():
                if t[k]:
                    df = pd.DataFrame(t[k])
                    bar(df, df.columns[0], y, title)
                else:
                    st.info(title + " unavailable")
    if t["price"]:
        heading("Price and mean daily units")
        plot(px.scatter(pd.DataFrame(t["price"]), x="sell_price", y="units_sold"))
    heading("Volatility and intermittent demand")
    table(t["volatility"])


def forecasting():
    selected = choose()
    a, b = st.columns(2)
    name = a.selectbox("Estimator", model["data"]["models"])
    horizon = b.selectbox("Forecast days", [7, 14, 28], index=2)
    if st.button("Generate forecast", type="primary"):
        with st.spinner("Forecasting daily demand…"):
            result = api.post("forecasts", dataset=key, **selected, name=name, horizon=horizon)
            st.session_state.pred = (model["id"], selected, name, horizon, result)
    saved = st.session_state.get("pred")
    if not saved or saved[:4] != (model["id"], selected, name, horizon):
        st.info("Choose a series and generate a forecast to see daily intervals.")
        return
    d = pd.DataFrame(saved[4]["values"])
    h = pd.DataFrame(api.get("analytics/trends", **args, **selected)["date"]).rename(
        columns={"sum": "units_sold"}
    )
    cards(
        [
            ("Expected units", f"{d.prediction.sum():,.1f}"),
            ("Daily mean", f"{d.prediction.mean():,.1f}"),
            ("Peak date", d.loc[d.prediction.idxmax(), "date"]),
        ]
    )
    with card():
        heading(f"{selected['product_id']}  /  {selected['store_id']} · {horizon} days")
        path_chart(h.tail(70), d, True)
    download(d, "demand")
    table(d)


def performance():
    mid = model["id"]
    report = api.get(f"models/{mid}/metrics")
    m = report["test"]
    cards(
        [
            ("Test WAPE", pct(m["wape"])),
            ("Test MAE", f"{m['mae']:.2f}"),
            ("Bias · units", f"{m['bias']:+.2f}"),
            (f"Coverage · {report['config']['coverage']:.0%} target", pct(m["coverage"])),
        ]
    )
    heading("Walk-forward validation")
    st.caption(
        "WAPE and relative gain are fractions. Gain compares each estimator with the weekly baseline."
    )
    table(report["validation"])
    with st.expander("Fold results and complete holdout metrics"):
        table(report["folds"])
        st.json(m)
    d = pd.DataFrame(report["observed"])
    d["error"] = d.prediction - d.actual
    a, b = st.columns(2)
    with a, card():
        heading("Holdout · actual vs forecast")
        plot(
            px.line(
                d.groupby("date", as_index=False)[["actual", "prediction"]].sum(),
                x="date",
                y=["actual", "prediction"],
                labels={"value": "Units"},
            )
        )
    with b, card():
        heading("Residual distribution")
        plot(px.histogram(d, x="error", nbins=45))
    imp = api.get(f"models/{mid}/importance")
    for k, title in [
        ("importance", "Global importance"),
        ("shap", "Mean absolute SHAP · first day"),
        ("first_series", "First series · signed SHAP contributions"),
    ]:
        if imp.get(k):
            if k == "first_series" and "series_key" in imp:
                title = (
                    f"{title} · {imp['series_key']['product_id']} / {imp['series_key']['store_id']}"
                )
            heading(title)
            s = pd.Series(imp[k]).sort_values(key=abs).tail(12)
            plot(go.Figure(go.Bar(x=s.values, y=s.index, orientation="h", marker_color=TEAL)))
    st.caption(
        "Associations only. Install the explain extra before training for supported tree explanations."
    )


def policy_inputs():
    a, b, c = st.columns(3)
    return dict(
        lead_time=a.slider("Lead time · days", 1, 14, 5),
        service_level=b.slider("Service target", 0.5, 0.99, 0.95),
        current_stock=c.number_input("Stock on hand", min_value=0, value=100),
    )


def inventory():
    st.caption(
        "Inventory and costs are simulated. Suggested orders cover lead time plus the review period."
    )
    override = st.checkbox("Apply a common policy and stock level")
    policy = policy_inputs() if override else {}
    if st.button("Calculate orders", type="primary"):
        f = api.post("forecasts/batch", dataset=key)
        st.session_state.rec = (
            model["id"],
            policy,
            api.post("inventory/recommendations", run_id=f["run_id"], **policy),
        )
    saved = st.session_state.get("rec")
    if saved and saved[:2] == (model["id"], policy):
        df = pd.DataFrame(saved[2])
        heading("Replenishment recommendations")
        table(
            df[
                ["product_id", "store_id", "status", "order"]
                + [c for c in df if c not in ["product_id", "store_id", "status", "order", "id"]]
            ]
        )
        download(df, "inventory")
    else:
        table(api.get("inventory", **args))
    if st.button("Simulate historical policies"):
        st.caption(
            "Holdout simulation using stored lead times and costs. Inventory is the average per series-day."
        )
        simulated = api.post("inventory/simulate", **args)
        if simulated:
            table(simulated)
        else:
            st.info("A complete holdout and validation history are needed for simulation.")


def monitoring():
    st.write("Champion", model["winner"] if model else "None")
    actual = st.selectbox(
        "Dataset with observed outcomes",
        list(labels),
        index=list(labels).index(key),
        format_func=labels.get,
    )
    if model:
        results = api.get("monitoring/drift", **args, actual_id=actual)
        st.caption(f"Model age {results['age_days']} days · review signals")
        st.write(", ".join(results["triggers"]) or "No active triggers")
        table([{"feature": k, **v} for k, v in results["drift"].items() if v])
        if results["history"]:
            table(results["history"])
        else:
            st.info(
                "No matching future actuals yet. Select an updated dataset to score saved forecasts."
            )
        with st.expander("Missing values and new categories"):
            st.json({k: results[k] for k in ("missing", "unknown_categories")})
    heading("Versions and training jobs")
    table(versions)
    if any(r["status"] == "candidate" for r in versions):
        st.caption(
            "Review validation WAPE before promoting. The API enforces the baseline and matching-window checks."
        )
        table(
            [
                {
                    "version": r["id"][:8],
                    "role": r["status"],
                    "estimator": r["winner"],
                    "validation_wape": r["validation_wape"],
                }
                for r in versions
                if r["status"] != "archived"
            ]
        )
    table(api.get("training", **args))
    if st.button("Train candidate on selected observations"):
        started = api.post("monitoring/retrain", dataset_id=actual)
        st.success(
            f"Job {started['job_id']} · select {labels[actual]} in the sidebar to review this candidate."
        )
    for row in versions:
        if row["status"] == "champion":
            continue
        rollback = row["status"] == "archived"
        if st.button(("Roll back to " if rollback else "Promote ") + row["id"]):
            api.post(f"models/{row['id']}/promote?rollback={str(rollback).lower()}")
            st.rerun()
    if st.button("Refresh status"):
        st.rerun()


def scenario():
    selected = choose()
    a, b = st.columns(2)
    price = a.number_input("Future price per unit", min_value=0.0, value=10.0)
    promo = b.checkbox("Planned promotion")
    policy = policy_inputs()
    st.caption(
        "Model estimates for a fixed 28-day plan. Price and promotion effects are associations. Unsupported features may have no effect."
    )
    if st.button("Compare scenarios", type="primary"):
        result = {}
        for label, extras in [("Baseline", {}), ("Scenario", dict(price=price, promotion=promo))]:
            f = api.post("forecasts", dataset=key, **selected, **extras)
            r = api.post(
                "inventory/recommendations", run_id=f["run_id"], **(policy if extras else {})
            )[0]
            result[label] = pd.DataFrame(f["values"]).set_index("date").prediction
            st.write(
                f"{label} · {result[label].sum():,.1f} expected units · order {r['order']} · {r['status']}"
            )
        plot(px.line(pd.DataFrame(result), labels={"value": "Units"}))


try:
    datasets = api.get("datasets", limit=2000)
    if not datasets:
        if st.button("Generate first demo dataset"):
            api.post("datasets/demo")
            st.rerun()
        st.stop()
    labels = {x["id"]: x["name"] + " · " + x["id"][:6] for x in datasets}
    with st.sidebar:
        st.markdown(
            '<div class="brand"><b class="wordmark">↗</b>Stock<span>Soon</span></div>',
            unsafe_allow_html=True,
        )
        st.markdown('<div class="eyebrow">Retail planning</div>', unsafe_allow_html=True)
        page = st.radio("Workspace", pages, label_visibility="collapsed")
        st.divider()
        default = st.session_state.get("dataset", datasets[0]["id"])
        key = st.selectbox(
            "Dataset",
            list(labels),
            index=list(labels).index(default) if default in labels else 0,
            format_func=labels.get,
        )
        info = next(r for r in datasets if r["id"] == key)
        st.caption(
            "Synthetic sales · simulated stock"
            if info["source"] == "synthetic"
            else "Imported sales · simulated stock"
        )
        st.caption("History ends " + info["data"]["end"])
    args = dict(dataset_id=key)
    versions = api.get("models", limit=2000, **args)
    model = next((r for r in versions if r["status"] == "champion"), None)
    st.markdown(
        '<div class="eyebrow">StockSoon &nbsp; / &nbsp; '
        + ("Synthetic demo" if info["source"] == "synthetic" else "Retail data")
        + "</div>",
        unsafe_allow_html=True,
    )
    st.title(page)
    if model:
        st.caption(
            f"{model['winner'].upper()}   ·   {info['data']['start']}  —  {info['data']['end']}   ·   Model {model['id'][:8]}"
        )
    if not model and page not in [pages[1], pages[2], pages[6]]:
        st.info("Open Data management to train a model, or Model monitoring to review candidates.")
        st.stop()
    if page == pages[3]:
        model = api.get("models/" + model["id"])
    [overview, manage, explore, forecasting, performance, inventory, monitoring, scenario][
        pages.index(page)
    ]()
except (ValueError, httpx.HTTPError) as exc:
    st.error(
        str(exc)
        if isinstance(exc, ValueError)
        else "Cannot reach the API. Check API_URL and server health."
    )
