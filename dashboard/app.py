import html
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
REPORT_DIR = PROJECT_ROOT / "report"
PALETTE = {
    "Night": "#E07A5F",
    "Day": "#3D8C8A",
    "control": "#63738A",
    "free_delivery": "#42A58A",
    "positive": "#16805D",
    "negative": "#C65454",
    "blue": "#5276A7",
    "gold": "#D1A24C",
}

st.set_page_config(
    page_title="Zippto Night Owl — Executive Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    [data-testid="stAppViewContainer"] { background: #F3F6FA; color: #17283C; }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stSidebar"] { background: #101B2B; }
    [data-testid="stSidebar"] * { color: #E7EDF5; }
    [data-testid="stSidebar"] [data-baseweb="select"] > div { background: #1B2A3E; border-color: #34455D; }
    .block-container { max-width: 1500px; padding-top: 1.4rem; padding-bottom: 3rem; }
    html, body, [class*="css"] { font-family: 'Segoe UI', 'Aptos', sans-serif; }
    h1, h2, h3 { font-family: 'Segoe UI', 'Aptos', sans-serif; letter-spacing: -0.025em; }
    h2 { color: #1D3047; margin-top: 0.6rem; }
    .hero {
      background: linear-gradient(118deg, #101B2B 0%, #1C3550 70%, #23545B 130%);
      color: #F8FAFC; border: 1px solid #263F5B; border-radius: 18px;
      padding: 1.45rem 1.7rem; margin-bottom: 1.15rem;
      box-shadow: 0 10px 28px rgba(21, 39, 60, 0.14);
    }
    .hero h1 { color: #FFFFFF; font-size: 1.8rem; margin: 0 0 .25rem 0; }
    .hero .sub { color: #C2D0DF; font-size: .9rem; }
    .hero .takeaway { color: #F1F7F5; font-size: 1rem; margin-top: .8rem; }
    .kpi-card {
      background: #FFFFFF; border: 1px solid #E1E8F0; border-radius: 14px;
      padding: 1rem 1.05rem; min-height: 104px;
      box-shadow: 0 3px 12px rgba(25, 45, 68, .045);
    }
    .kpi-label { color: #66768A; font-size: .77rem; font-weight: 700; letter-spacing: .045em; text-transform: uppercase; }
    .kpi-value { color: #162A41; font-family: 'Segoe UI', 'Aptos', sans-serif; font-size: 1.45rem; font-weight: 800; margin-top: .32rem; }
    .kpi-delta { font-size: .76rem; font-weight: 700; margin-top: .18rem; }
    .positive { color: #16805D; } .negative { color: #C65454; } .neutral { color: #758399; }
    div[data-testid="stTabs"] button { font-weight: 700; }
    div[data-testid="stTabs"] button[aria-selected="true"] { color: #177A72; }
    div[data-testid="stAlert"] { border-radius: 12px; }
    div[data-testid="stDataFrame"] { border: 1px solid #E1E8F0; border-radius: 12px; overflow: hidden; }
    .section-note { color: #65758B; font-size: .88rem; margin-top: -.4rem; }
    .decision-card {
      background: #FFFFFF; border: 1px solid #DFE7EF; border-left: 4px solid #E07A5F;
      border-radius: 12px; padding: 1rem 1.15rem; margin: .5rem 0 1rem 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def source_signature():
    source_paths = [
        DATA_DIR / "delivered_orders.parquet",
        DATA_DIR / "refund_orders.parquet",
        REPORT_DIR / "unit_economics.json",
        REPORT_DIR / "experiment.json",
        PROJECT_ROOT / "experiment_assignment.csv",
    ]
    return tuple(
        (str(path), path.stat().st_mtime_ns, path.stat().st_size)
        for path in source_paths
    )


@st.cache_data(show_spinner="Loading cleaned orders and report summaries...")
def load_data(signature):
    del signature
    delivered = pd.read_parquet(DATA_DIR / "delivered_orders.parquet")
    refunds = pd.read_parquet(DATA_DIR / "refund_orders.parquet")
    assignment = pd.read_csv(PROJECT_ROOT / "experiment_assignment.csv")
    unit_economics = json.loads(
        (REPORT_DIR / "unit_economics.json").read_text(encoding="utf-8")
    )
    experiment = json.loads(
        (REPORT_DIR / "experiment.json").read_text(encoding="utf-8")
    )

    if "hour" not in delivered and "created_at_ist" in delivered:
        delivered["hour"] = pd.to_datetime(
            delivered["created_at_ist"], errors="coerce"
        ).dt.hour
    if "hour_band" not in delivered and "hour" in delivered:
        delivered["hour_band"] = delivered["hour"].lt(4).map(
            {True: "Night", False: "Day"}
        )
    if "week" not in delivered and "order_date" in delivered:
        delivered["week"] = (
            (pd.to_datetime(delivered["order_date"]) - pd.Timestamp("2026-08-03")).dt.days
            // 7
            + 1
        )
    elif "week" not in delivered and "created_at_ist" in delivered:
        delivered["week"] = (
            (
                pd.to_datetime(delivered["created_at_ist"], errors="coerce").dt.normalize()
                - pd.Timestamp("2026-08-03")
            ).dt.days
            // 7
            + 1
        )

    if "parent_order_id" not in refunds and "order_id" in refunds:
        refunds["parent_order_id"] = refunds["order_id"].astype(str).str.replace(
            r"-R$", "", regex=True
        )
    if "parent_order_id" in refunds:
        order_lookup = delivered.set_index("order_id")
        for refund_column, order_column in [
            ("order_city", "city"),
            ("order_hour_band", "hour_band"),
            ("order_week", "week"),
        ]:
            if refund_column not in refunds and order_column in order_lookup:
                refunds[refund_column] = refunds["parent_order_id"].map(
                    order_lookup[order_column]
                )
    fallback_columns = {
        "refund_gmv": ("gmv", lambda values: values.abs()),
        "order_city": ("city", lambda values: values),
        "order_hour_band": ("hour_band", lambda values: values),
        "order_week": ("week", lambda values: values),
    }
    for output_column, (source_column, transform) in fallback_columns.items():
        if output_column not in refunds and source_column in refunds:
            refunds[output_column] = transform(refunds[source_column])

    if "experiment_group" not in assignment or "customer_id" not in assignment:
        raise ValueError(
            "experiment_assignment.csv must contain customer_id and experiment_group."
        )
    required_orders = {
        "order_id", "customer_id", "city", "gmv", "contribution_margin",
        "promised_minutes", "delivered_minutes", "hour", "hour_band", "week",
    }
    missing_orders = required_orders - set(delivered.columns)
    if missing_orders:
        raise ValueError(
            f"delivered_orders.parquet is missing required columns: {sorted(missing_orders)}"
        )
    required_refunds = {
        "customer_id", "refund_gmv", "order_city", "order_hour_band", "order_week",
    }
    missing_refunds = required_refunds - set(refunds.columns)
    if missing_refunds:
        raise ValueError(
            f"refund_orders.parquet is missing required columns: {sorted(missing_refunds)}"
        )
    delivered = delivered.merge(
        assignment[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left",
        validate="many_to_one",
    )
    refunds = refunds.merge(
        assignment[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left",
        validate="many_to_one",
    )
    return delivered, refunds, unit_economics, experiment


@st.cache_data
def read_markdown(path_string, modified_ns):
    del modified_ns
    return Path(path_string).read_text(encoding="utf-8")


@st.cache_data
def filtered_data(delivered, refunds, city, hour_band, week, experiment_group):
    orders = delivered
    refund_rows = refunds
    if city != "All":
        orders = orders[orders["city"] == city]
        refund_rows = refund_rows[refund_rows["order_city"] == city]
    if hour_band != "All":
        orders = orders[orders["hour_band"] == hour_band]
        refund_rows = refund_rows[refund_rows["order_hour_band"] == hour_band]
    if week != "All":
        orders = orders[orders["week"] == int(week)]
        refund_rows = refund_rows[refund_rows["order_week"] == int(week)]
    if experiment_group != "All":
        orders = orders[orders["experiment_group"] == experiment_group]
        refund_rows = refund_rows[
            refund_rows["experiment_group"] == experiment_group
        ]
    return orders, refund_rows


@st.cache_data
def csv_download(dataframe):
    return dataframe.to_csv(index=False).encode("utf-8")


def make_chart(fig, height=370):
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=10, r=10, t=48, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, sans-serif", color="#33465D", size=12),
        legend_title_text="",
        hoverlabel=dict(bgcolor="#132238", font_color="#FFFFFF"),
    )
    fig.update_xaxes(showgrid=False, linecolor="#DCE4ED")
    fig.update_yaxes(gridcolor="#E8EDF3", zerolinecolor="#CCD6E1")
    return fig


def kpi_card(label, value, delta="", status="neutral"):
    st.markdown(
        f"""
        <div class="kpi-card">
          <div class="kpi-label">{html.escape(label)}</div>
          <div class="kpi-value">{html.escape(value)}</div>
          <div class="kpi-delta {status}">{html.escape(delta)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def currency(value, decimals=2):
    return f"₹{value:,.{decimals}f}"


signature = source_signature()
d, r, unit_economics, experiment = load_data(signature)
d["week"] = d["week"].astype(int)
r["order_week"] = pd.to_numeric(r["order_week"], errors="coerce").astype("Int64")

all_cities = sorted(d["city"].dropna().unique().tolist())
all_weeks = sorted(d["week"].dropna().astype(int).unique().tolist())
all_groups = sorted(d["experiment_group"].dropna().unique().tolist())

st.sidebar.markdown("## Dashboard filters")
city = st.sidebar.selectbox(
    "City", ["All"] + all_cities, index=0, key="filter_city"
)
hour_band = st.sidebar.selectbox(
    "Hour Band", ["All", "Night", "Day"], index=0, key="filter_hour_band"
)
week = st.sidebar.selectbox(
    "Week", ["All"] + all_weeks, index=0, key="filter_week"
)
experiment_group = st.sidebar.selectbox(
    "Experiment Group", ["All"] + all_groups, index=0, key="filter_experiment_group"
)
st.sidebar.caption("Night Owl launched in Week 9.")

orders, refund_rows = filtered_data(
    d, r, city, hour_band, week, experiment_group
)
refund_total = float(refund_rows["refund_gmv"].sum())
gross_gmv = float(orders["gmv"].sum())
net_gmv = gross_gmv - refund_total
aov = float(orders["gmv"].mean()) if len(orders) else 0.0
cm_per_order = (
    float(orders["contribution_margin"].mean()) if len(orders) else 0.0
)
repeat_rate = (
    float(orders.groupby("customer_id").size().ge(2).mean())
    if len(orders)
    else 0.0
)
on_time_rate = (
    float(orders["delivered_minutes"].le(orders["promised_minutes"]).mean())
    if len(orders)
    else 0.0
)

date_series = pd.to_datetime(d.get("created_at_ist"), errors="coerce")
date_start = date_series.min().strftime("%d %b %Y")
date_end = date_series.max().strftime("%d %b %Y")
night_result = next(
    (
        row
        for row in unit_economics.get("by_hour_band", [])
        if row.get("hour_band") == "Night"
    ),
    {},
)
night_cm = float(night_result.get("contribution_margin_per_order", 0.0))
frequency = experiment.get("frequency", {})
free_frequency = frequency.get("free_delivery", {}).get(
    "night_orders_per_assigned_user", 0.0
)
frequency_lift = frequency.get("lift_pct", 0.0)
frequency_test = frequency.get("test", {})
frequency_p = frequency_test.get("welch_p_value", 1.0)
if night_cm < 0:
    takeaway = (
        f"Night contribution remains negative at {currency(night_cm)} per order; "
        f"free delivery increases night frequency {frequency_lift:.1f}% "
        f"(p={frequency_p:.3g}), so do not scale the offer unchanged."
    )
else:
    takeaway = (
        f"Night contribution is {currency(night_cm)} per order; free delivery "
        f"changes night frequency by {frequency_lift:+.1f}% (p={frequency_p:.3g})."
    )

st.markdown(
    f"""
    <section class="hero">
      <h1>Zippto Night Owl</h1>
      <div class="sub">Executive analytics &nbsp;·&nbsp; {date_start} — {date_end} IST</div>
      <div class="takeaway">{html.escape(takeaway)}</div>
    </section>
    """,
    unsafe_allow_html=True,
)

if week != "All" and int(week) < 9 and hour_band == "Night":
    st.info("Night Owl launched in Week 9 (28 Sep 2026, 00:00 IST).")

if not orders.empty:
    kpis = st.columns(6, gap="small")
    with kpis[0]:
        kpi_card("Orders", f"{len(orders):,}", "Delivered orders in selection")
    with kpis[1]:
        kpi_card(
            "Net GMV",
            currency(net_gmv, 0),
            f"{currency(refund_total, 0)} refunded and deducted",
            "negative" if refund_total > 0 else "neutral",
        )
    with kpis[2]:
        kpi_card("AOV", currency(aov), "Gross delivered GMV / order")
    with kpis[3]:
        kpi_card(
            "Contribution / Order",
            currency(cm_per_order),
            "Positive" if cm_per_order >= 0 else "Negative",
            "positive" if cm_per_order >= 0 else "negative",
        )
    with kpis[4]:
        kpi_card("Repeat Rate", f"{repeat_rate:.1%}", "2+ orders per customer")
    with kpis[5]:
        kpi_card("On-Time", f"{on_time_rate:.1%}", "Delivered within promise")
else:
    st.info("No delivered orders match these filters. Broaden the selection to view KPIs.")

tabs = st.tabs(
    ["Overview", "Unit Economics", "Experiment (A/B Test)", "Drill-Down", "Report & 12 Q&A"]
)

with tabs[0]:
    st.subheader("Overview")
    if orders.empty:
        st.info("No chart data for this selection.")
    else:
        city_band = (
            orders.groupby(["city", "hour_band"], as_index=False)
            .agg(orders=("order_id", "count"))
        )
        weekly = (
            orders.groupby("week", as_index=False)
            .agg(contribution_margin=("contribution_margin", "mean"))
        )
        on_time = (
            orders.assign(
                on_time=orders["delivered_minutes"].le(orders["promised_minutes"])
            )
            .groupby("hour_band", as_index=False)
            .agg(on_time_pct=("on_time", "mean"))
        )
        on_time["on_time_pct"] *= 100
        by_city_gmv = orders.groupby("city", as_index=False).agg(
            gmv=("gmv", "sum")
        )
        by_city_refunds = refund_rows.groupby("order_city", as_index=False).agg(
            refunds=("refund_gmv", "sum")
        ).rename(columns={"order_city": "city"})
        gmv_refunds = by_city_gmv.merge(by_city_refunds, on="city", how="left")
        gmv_refunds["refunds"] = gmv_refunds["refunds"].fillna(0)
        gmv_refunds["net_gmv"] = gmv_refunds["gmv"] - gmv_refunds["refunds"]

        left, right = st.columns(2)
        with left:
            st.plotly_chart(
                make_chart(
                    px.bar(
                        city_band,
                        x="city",
                        y="orders",
                        color="hour_band",
                        barmode="group",
                        color_discrete_map=PALETTE,
                        title="Delivered Orders by City & Hour Band",
                        labels={"orders": "Orders", "city": ""},
                    )
                ),
                use_container_width=True,
            )
        with right:
            weekly_fig = px.line(
                weekly,
                x="week",
                y="contribution_margin",
                markers=True,
                title="Weekly Contribution Margin per Order",
                labels={"week": "Week", "contribution_margin": "₹ / order"},
                color_discrete_sequence=[PALETTE["blue"]],
            )
            weekly_fig.add_vline(
                x=9,
                line_dash="dash",
                line_color=PALETTE["gold"],
                annotation_text="Night launch · W9",
                annotation_position="top right",
            )
            st.plotly_chart(make_chart(weekly_fig), use_container_width=True)

        left, right = st.columns(2)
        with left:
            st.plotly_chart(
                make_chart(
                    px.bar(
                        on_time,
                        x="hour_band",
                        y="on_time_pct",
                        color="hour_band",
                        color_discrete_map=PALETTE,
                        title="On-Time Delivery",
                        labels={"hour_band": "", "on_time_pct": "On-time %"},
                        text_auto=".1f",
                    ).update_yaxes(ticksuffix="%")
                ),
                use_container_width=True,
            )
        with right:
            gmv_long = gmv_refunds.melt(
                id_vars="city",
                value_vars=["gmv", "refunds", "net_gmv"],
                var_name="measure",
                value_name="amount",
            )
            st.plotly_chart(
                make_chart(
                    px.bar(
                        gmv_long,
                        x="city",
                        y="amount",
                        color="measure",
                        barmode="group",
                        color_discrete_map={
                            "gmv": PALETTE["blue"],
                            "refunds": PALETTE["negative"],
                            "net_gmv": PALETTE["positive"],
                        },
                        title="GMV vs Refunds by City",
                        labels={"amount": "INR", "city": ""},
                    )
                ),
                use_container_width=True,
            )

with tabs[1]:
    st.subheader("Unit Economics")
    st.caption("Since launch; order-level margin includes linked refund impact and allocated night-store costs.")
    totals = unit_economics.get("since_launch_total", {})
    gmv = float(totals.get("gmv", 0.0))
    discount = float(totals.get("discount", 0.0))
    fee = float(totals.get("delivery_fee", 0.0))
    margin_rate = float(unit_economics.get("gross_margin_on_goods", 0.22))
    goods_margin = margin_rate * (gmv - discount)
    waterfall = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=[
                "absolute", "relative", "relative", "relative", "total",
                "relative", "relative", "relative", "relative", "total",
            ],
            x=[
                "GMV", "Discount", f"Other {(1-margin_rate):.0%} of net GMV",
                "Delivery Fee", "Net Revenue", "Rider", "Packaging",
                "Night Store Cost", "Refund Impact", "Contribution Margin",
            ],
            y=[
                gmv,
                -discount,
                -((1 - margin_rate) * (gmv - discount)),
                fee,
                float(totals.get("net_revenue", goods_margin + fee)),
                -float(totals.get("rider_cost", 0.0)),
                -float(totals.get("packaging_cost", 0.0)),
                -float(totals.get("night_store_cost", 0.0)),
                -float(totals.get("refund_margin_impact", 0.0)),
                float(totals.get("contribution_margin", 0.0)),
            ],
            connector={"line": {"color": "#AAB7C6"}},
            increasing={"marker": {"color": PALETTE["positive"]}},
            decreasing={"marker": {"color": PALETTE["negative"]}},
            totals={"marker": {"color": PALETTE["blue"]}},
            hovertemplate="%{x}<br>₹%{y:,.0f}<extra></extra>",
        )
    )
    waterfall.update_layout(title="Since-Launch Contribution Waterfall", yaxis_title="INR")
    st.plotly_chart(make_chart(waterfall, height=440), use_container_width=True)

    since = orders[
        orders.get("since_launch", pd.Series(False, index=orders.index)).astype(bool)
    ]
    night_orders = since[since["hour_band"] == "Night"]
    city_night = night_orders.groupby("city", as_index=False).agg(
        contribution_margin=("contribution_margin", "mean")
    ).sort_values("contribution_margin")
    if city_night.empty:
        st.info("No since-launch night orders match the current filters.")
    else:
        city_fig = px.bar(
            city_night,
            x="city",
            y="contribution_margin",
            color="contribution_margin",
            color_continuous_scale=["#C65454", "#E6ECF2", "#16805D"],
            title="Night Contribution Margin per Order by City",
            labels={"city": "", "contribution_margin": "₹ / order"},
        )
        city_fig.add_hline(y=0, line_dash="dash", line_color="#758399")
        st.plotly_chart(make_chart(city_fig), use_container_width=True)

    band_rows = unit_economics.get("by_hour_band", [])
    if band_rows:
        st.markdown("#### Cost and margin by hour band")
        band_table = pd.DataFrame(band_rows).set_index("hour_band")
        st.dataframe(
            band_table.style.format("{:,.2f}", subset=band_table.select_dtypes("number").columns),
            width="stretch",
        )
    if not bool(unit_economics.get("night_positive", False)):
        st.warning("Night orders are contribution-margin negative overall.")

with tabs[2]:
    st.subheader("Experiment (A/B Test)")
    control = frequency.get("control", {})
    free = frequency.get("free_delivery", {})
    freq_ci = frequency_test.get("bootstrap_95_ci", [0.0, 0.0])
    lift, p_value = float(frequency.get("lift_pct", 0.0)), float(
        frequency_test.get("welch_p_value", 1.0)
    )
    a, b, c = st.columns(3)
    with a:
        kpi_card(
            "Control · Night Orders / User",
            f"{control.get('night_orders_per_assigned_user', 0):.4f}",
            f"{control.get('conversion_pct', 0):.2f}% night conversion",
        )
    with b:
        kpi_card(
            "Free Delivery · Night Orders / User",
            f"{free.get('night_orders_per_assigned_user', 0):.4f}",
            f"{free.get('conversion_pct', 0):.2f}% night conversion",
        )
    with c:
        kpi_card(
            "Frequency Lift",
            f"{lift:+.2f}%",
            f"Welch p={p_value:.3g}",
            "positive" if lift >= 0 else "negative",
        )
    st.caption(
        f"Bootstrap 95% CI for free-delivery minus control night orders per assigned user: "
        f"{freq_ci[0]:.4f} to {freq_ci[1]:.4f}."
    )

    aov_result = experiment.get("aov", {})
    cm_result = experiment.get("contribution_margin", {})
    left, right = st.columns(2)
    with left:
        kpi_card(
            "Night AOV · Free Delivery",
            currency(float(aov_result.get("free_delivery", 0.0))),
            f"Control {currency(float(aov_result.get('control', 0.0)))} · "
            f"p={float(aov_result.get('welch_p_value', 1.0)):.3g}",
        )
    with right:
        kpi_card(
            "Night CM / Order · Free Delivery",
            currency(float(cm_result.get("free_delivery_per_night_order", 0.0))),
            f"Control {currency(float(cm_result.get('control_per_night_order', 0.0)))} · "
            f"p={float(cm_result.get('welch_p_value', 1.0)):.3g}",
            "negative" if cm_result.get("free_delivery_per_night_order", 0) < 0 else "positive",
        )
    cm_ci = cm_result.get("bootstrap_95_ci", [0.0, 0.0])
    st.caption(
        f"Bootstrap 95% CI for contribution-margin difference: "
        f"{currency(float(cm_ci[0]))} to {currency(float(cm_ci[1]))} per order."
    )

    novelty = experiment.get("weekly_novelty", [])
    if novelty:
        weekly_rows = []
        for row in novelty:
            for group_name in ["control", "free_delivery"]:
                group_row = row.get(group_name, {})
                weekly_rows.append(
                    {
                        "Week": row.get("week"),
                        "Group": group_name,
                        "Night orders / assigned user": group_row.get(
                            "night_orders_per_assigned_user", 0.0
                        ),
                        "Contribution margin / order": group_row.get(
                            "contribution_margin_per_order", 0.0
                        ),
                    }
                )
        weekly_frame = pd.DataFrame(weekly_rows)
        left, right = st.columns(2)
        with left:
            st.plotly_chart(
                make_chart(
                    px.line(
                        weekly_frame,
                        x="Week",
                        y="Night orders / assigned user",
                        color="Group",
                        markers=True,
                        color_discrete_map=PALETTE,
                        title="Weekly Night Frequency · Weeks 9–16",
                    )
                ),
                use_container_width=True,
            )
        with right:
            st.plotly_chart(
                make_chart(
                    px.line(
                        weekly_frame,
                        x="Week",
                        y="Contribution margin / order",
                        color="Group",
                        markers=True,
                        color_discrete_map=PALETTE,
                        title="Weekly Night CM / Order · Weeks 9–16",
                    )
                ),
                use_container_width=True,
            )

with tabs[3]:
    st.subheader("Drill-Down")
    st.caption("Narrow the view hierarchically, then download the aggregated order summary.")
    drill_city_options = ["All"] + sorted(
        orders["city"].dropna().unique().tolist()
    )
    drill_city = st.selectbox(
        "Drill-Down City", drill_city_options, key="drill_city"
    )
    drill = orders if drill_city == "All" else orders[orders["city"] == drill_city]
    drill_band_options = ["All"] + sorted(
        drill["hour_band"].dropna().unique().tolist()
    )
    drill_band = st.selectbox(
        "Drill-Down Hour Band", drill_band_options, key="drill_band"
    )
    if drill_band != "All":
        drill = drill[drill["hour_band"] == drill_band]
    drill_week_options = ["All"] + sorted(
        drill["week"].dropna().astype(int).unique().tolist()
    )
    drill_week = st.selectbox(
        "Drill-Down Week", drill_week_options, key="drill_week"
    )
    if drill_week != "All":
        drill = drill[drill["week"] == int(drill_week)]
    drill_group_options = ["All"] + sorted(
        drill["experiment_group"].dropna().unique().tolist()
    )
    drill_group = st.selectbox(
        "Drill-Down Experiment Group", drill_group_options, key="drill_group"
    )
    if drill_group != "All":
        drill = drill[drill["experiment_group"] == drill_group]

    drill_refunds = refund_rows
    if drill_city != "All":
        drill_refunds = drill_refunds[drill_refunds["order_city"] == drill_city]
    if drill_band != "All":
        drill_refunds = drill_refunds[
            drill_refunds["order_hour_band"] == drill_band
        ]
    if drill_week != "All":
        drill_refunds = drill_refunds[
            drill_refunds["order_week"] == int(drill_week)
        ]
    if drill_group != "All":
        drill_refunds = drill_refunds[
            drill_refunds["experiment_group"] == drill_group
        ]

    group_keys = ["city", "hour_band", "week", "experiment_group"]
    drill = drill.assign(
        _on_time=drill["delivered_minutes"].le(drill["promised_minutes"])
    )
    summary = drill.groupby(group_keys, dropna=False).agg(
        orders=("order_id", "count"),
        customers=("customer_id", "nunique"),
        gross_gmv=("gmv", "sum"),
        aov=("gmv", "mean"),
        contribution_margin_per_order=("contribution_margin", "mean"),
        on_time_pct=("_on_time", "mean"),
    )
    summary["on_time_pct"] *= 100
    refund_summary = drill_refunds.groupby(
        ["order_city", "order_hour_band", "order_week", "experiment_group"],
        dropna=False,
    )["refund_gmv"].sum()
    if not summary.empty:
        refund_values = refund_summary.reindex(
            summary.index.rename(
                ["order_city", "order_hour_band", "order_week", "experiment_group"]
            ),
            fill_value=0.0,
        )
        summary["refund_gmv"] = refund_values.to_numpy()
        summary["net_gmv"] = summary["gross_gmv"] - summary["refund_gmv"]
    summary = summary.reset_index()
    st.dataframe(summary, width="stretch")
    st.download_button(
        "Download filtered summary (CSV)",
        data=csv_download(summary),
        file_name="zippto_night_owl_drilldown.csv",
        mime="text/csv",
        disabled=summary.empty,
    )

with tabs[4]:
    st.subheader("Report & 12 Q&A")
    memo_path = REPORT_DIR / "cfo_memo.md"
    answers_path = REPORT_DIR / "answers_table.md"
    memo = read_markdown(str(memo_path), memo_path.stat().st_mtime_ns)
    answers = read_markdown(str(answers_path), answers_path.stat().st_mtime_ns)
    with st.expander("M6 CFO Memo & M7 AI Judgment", expanded=True):
        st.markdown(memo)
    with st.expander("12 Business Questions and Exact SQL", expanded=False):
        st.markdown(answers)
