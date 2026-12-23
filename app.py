from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.analysis import answers, load_study


st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")


@st.cache_data(show_spinner="Cleaning and analyzing the challenge data…")
def get_study():
    return load_study()


def allocate_store_costs(
    store_nights, scope_orders, selected_night_orders, assigned_group_share
):
    if store_nights.empty:
        return pd.DataFrame(columns=["city", "allocated_cost"])
    all_counts = (
        scope_orders.groupby(["store_id", "date"])
        .size()
        .rename("all_night_orders")
        .reset_index()
    )
    selected_counts = (
        selected_night_orders.groupby(["store_id", "date"])
        .size()
        .rename("selected_night_orders")
        .reset_index()
    )
    allocation = store_nights.merge(all_counts, on=["store_id", "date"], how="left")
    allocation = allocation.merge(selected_counts, on=["store_id", "date"], how="left")
    allocation[["all_night_orders", "selected_night_orders"]] = allocation[
        ["all_night_orders", "selected_night_orders"]
    ].fillna(0)
    allocation["selection_share"] = allocation["city"].map(assigned_group_share).fillna(0)
    allocation["allocated_cost"] = allocation["store_cost"] * allocation[
        "selection_share"
    ]
    has_orders = allocation["all_night_orders"].gt(0)
    allocation.loc[has_orders, "allocated_cost"] = (
        allocation.loc[has_orders, "store_cost"]
        * allocation.loc[has_orders, "selected_night_orders"]
        / allocation.loc[has_orders, "all_night_orders"]
    )
    return allocation.groupby("city", as_index=False)["allocated_cost"].sum()


study = get_study()
analysis = answers(study)
orders = study.orders.loc[study.orders["since_launch"]].copy()
orders = orders.merge(
    study.assignments[["customer_id", "experiment_group"]],
    on="customer_id",
    how="left",
    validate="many_to_one",
)
orders["experiment_group"] = orders["experiment_group"].fillna("unassigned")

st.title("🌙 Zippto Night Owl")
st.caption(
    "Are midnight–4 AM orders making or losing money? "
    f"Cleaned delivered orders from 28 Sep to {study.launch_end:%d %b %Y} (IST)."
)

cities = sorted(orders["city"].unique())
bands = list(orders["hour_band"].dropna().unique())
groups = sorted(orders["experiment_group"].unique())
available_weeks = sorted(int(week) for week in orders["week"].dropna().unique())

with st.sidebar:
    st.header("Explore")
    selected_cities = st.multiselect("City", cities, default=cities)
    selected_bands = st.multiselect("Hour band", bands, default=bands)
    week_range = st.select_slider(
        "Launch week",
        options=available_weeks,
        value=(available_weeks[0], available_weeks[-1]),
        key="launch_week_range_v2",
    )
    selected_groups = st.multiselect("Experiment group", groups, default=groups)

selected_weeks = list(range(week_range[0], week_range[1] + 1))
filtered = orders.loc[
    orders["city"].isin(selected_cities)
    & orders["hour_band"].isin(selected_bands)
    & orders["week"].isin(selected_weeks)
    & orders["experiment_group"].isin(selected_groups)
].copy()
scope_orders = orders.loc[
    orders["city"].isin(selected_cities)
    & orders["week"].isin(selected_weeks)
    & orders["night"]
].copy()
selected_night_orders = filtered.loc[filtered["night"]]
store_nights = study.store_nights.loc[
    study.store_nights["city"].isin(selected_cities)
    & study.store_nights["week"].isin(selected_weeks)
].copy()
assigned_by_city = study.assignments.merge(
    study.customers[["customer_id", "city"]],
    on="customer_id",
    how="left",
    validate="one_to_one",
)
assigned_city_totals = assigned_by_city.groupby("city").size()
selected_city_totals = assigned_by_city.loc[
    assigned_by_city["experiment_group"].isin(selected_groups)
].groupby("city").size()
assigned_group_share = (
    selected_city_totals.div(assigned_city_totals).fillna(0).to_dict()
)

if "Night (00-03)" in selected_bands and not store_nights.empty:
    city_costs = allocate_store_costs(
        store_nights, scope_orders, selected_night_orders, assigned_group_share
    )
    fixed_cost = float(city_costs["allocated_cost"].sum())
else:
    fixed_cost = 0.0

order_count = len(filtered)
net_gmv = float((filtered["gmv"] - filtered["refunded_gmv"]).sum())
average_order_value = float(filtered["gmv"].mean()) if order_count else None
margin_total = float(filtered["margin_before_store"].sum() - fixed_cost)
margin_per_order = margin_total / order_count if order_count else None
night_customer_counts = selected_night_orders.groupby("customer_id").size()
repeat_rate = (
    float(night_customer_counts.ge(2).mean()) if not night_customer_counts.empty else None
)
on_time_rate = (
    float(
        filtered["delivered_minutes"]
        .le(filtered["promised_minutes"])
        .mean()
    )
    if order_count
    else None
)

metric_cols = st.columns(3)
metric_cols[0].metric("Delivered orders", f"{order_count:,}")
metric_cols[1].metric(
    "Net GMV",
    f"₹{net_gmv:,.0f}" if order_count else "—",
    help=(
        "GMV less linked refunds for the current city, hour-band, week, "
        "and experiment-group filters."
    ),
)
metric_cols[2].metric(
    "AOV (gross GMV)",
    f"₹{average_order_value:,.0f}" if average_order_value is not None else "—",
    help="Mean order GMV before discounts and refunds, for the current dashboard filters.",
)
secondary_metric_cols = st.columns(3)
secondary_metric_cols[0].metric(
    "Contribution / order",
    f"₹{margin_per_order:,.2f}" if margin_per_order is not None else "—",
    help=(
        "Filtered variable contribution less the selected share of night store overhead, "
        "divided by filtered orders."
    ),
)
secondary_metric_cols[1].metric(
    "Night repeat rate",
    f"{repeat_rate:.1%}" if repeat_rate is not None else "—",
    help=(
        "Among customers with at least one night order in the filtered city/week/group cohort, "
        "the share with 2+ night orders. The night band must be selected."
    ),
)
secondary_metric_cols[2].metric(
    "On-time",
    f"{on_time_rate:.1%}" if on_time_rate is not None else "—",
    help="Share of filtered delivered orders delivered within the promised minutes.",
)
st.caption(
    f"Dashboard selection: launch weeks {week_range[0]}–{week_range[1]}; "
    f"{len(selected_cities)} cities; {len(selected_bands)} hour bands; "
    f"{len(selected_groups)} experiment groups. KPIs, charts, and drill-down use this selection. "
    "The experiment readout below uses all assigned users since launch."
)
st.caption(
    f"Night store overhead allocated in this selection: ₹{fixed_cost:,.0f}. "
    "For experiment-group filters, active-night costs follow order share and zero-order-night "
    "costs follow assigned-user share. The full company-level margin includes every store-night."
)

left, right = st.columns(2)
with left:
    st.subheader("Delivered orders by week")
    if not filtered.empty:
        weekly = (
            filtered.groupby("week", as_index=False)
            .agg(
                orders=("order_id", "size"),
                margin_before_store=("margin_before_store", "sum"),
            )
        )
        weekly_plot = px.bar(
            weekly,
            x="week",
            y="orders",
            labels={"week": "Launch week", "orders": "Delivered orders"},
        )
        st.plotly_chart(weekly_plot, width="stretch")
    else:
        st.info("No orders match the selected filters.")
with right:
    st.subheader("Contribution margin by city and hour band")
    if not filtered.empty:
        margin_chart = (
            filtered.groupby(["city", "hour_band"], as_index=False, observed=True)
            .agg(
                order_count=("order_id", "size"),
                variable_margin=("margin_before_store", "sum"),
            )
        )
        city_costs = allocate_store_costs(
            store_nights, scope_orders, selected_night_orders, assigned_group_share
        )
        margin_chart = margin_chart.merge(city_costs, on="city", how="left")
        margin_chart.loc[
            margin_chart["hour_band"].ne("Night (00-03)"), "allocated_cost"
        ] = 0.0
        margin_chart["allocated_cost"] = margin_chart["allocated_cost"].fillna(0)
        margin_chart["margin_per_order"] = (
            margin_chart["variable_margin"] - margin_chart["allocated_cost"]
        ) / margin_chart["order_count"]
        margin_plot = px.bar(
            margin_chart,
            x="city",
            y="margin_per_order",
            color="hour_band",
            barmode="group",
            text_auto=".1f",
            hover_data={
                "margin_per_order": ":.2f",
                "order_count": ":,",
                "allocated_cost": ":,.0f",
                "variable_margin": ":,.2f",
            },
            labels={
                "city": "City",
                "margin_per_order": "Contribution / order (₹)",
                "hour_band": "Hour band",
                "order_count": "Orders",
                "allocated_cost": "Allocated night store cost (₹)",
                "variable_margin": "Variable contribution (₹)",
            },
        )
        margin_plot.update_traces(
            texttemplate="₹%{y:.1f}",
            textposition="outside",
            cliponaxis=False,
        )
        margin_plot.update_yaxes(tickformat=".0f", automargin=True, zeroline=True)
        margin_plot.update_layout(
            uniformtext_minsize=9,
            uniformtext_mode="hide",
            legend_title_text="Hour band",
        )
        margin_plot.add_hline(y=0, line_dash="dash", line_color="gray")
        st.plotly_chart(margin_plot, width="stretch")
        night_city_margin = margin_chart.loc[
            margin_chart["hour_band"].eq("Night (00-03)")
        ].sort_values("city")
        if not night_city_margin.empty:
            night_values = " · ".join(
                f"{row.city}: ₹{row.margin_per_order:,.2f}"
                for row in night_city_margin.itertuples()
            )
            st.caption(f"Night contribution / order — {night_values}")

st.subheader("Order-level drill-down")
drill_columns = [
    "order_id",
    "created_at",
    "city",
    "hour_band",
    "experiment_group",
    "gmv",
    "discount",
    "refunded_gmv",
    "margin_before_store",
    "promised_minutes",
    "delivered_minutes",
]
drill_data = filtered[drill_columns].sort_values("created_at", ascending=False).copy()
drill_data = drill_data.rename(
    columns={
        "created_at": "Order time (IST)",
        "experiment_group": "Exp. group",
        "gmv": "GMV (₹)",
        "discount": "Discount (₹)",
        "refunded_gmv": "Refund (₹)",
        "margin_before_store": "Margin pre-store (₹)",
        "promised_minutes": "Prom. min",
        "delivered_minutes": "Deliv. min",
    }
)
for column in ("GMV (₹)", "Discount (₹)", "Refund (₹)", "Margin pre-store (₹)"):
    drill_data[column] = drill_data[column].round(2)
for column in ("Prom. min", "Deliv. min"):
    drill_data[column] = drill_data[column].round().astype("Int64")
selection = st.dataframe(
    drill_data,
    width="stretch",
    hide_index=True,
    on_select="rerun",
    selection_mode="single-row",
    column_config={
        "order_id": st.column_config.TextColumn("Order ID", width="small"),
        "Order time (IST)": st.column_config.DatetimeColumn(
            "Order time (IST)", format="YYYY-MM-DD HH:mm", width="medium"
        ),
        "city": st.column_config.TextColumn("City", width="small"),
        "hour_band": st.column_config.TextColumn("Hour band", width="small"),
        "Exp. group": st.column_config.TextColumn("Exp. group", width="small"),
        "GMV (₹)": st.column_config.NumberColumn("GMV (₹)", format="%.2f", width="small"),
        "Discount (₹)": st.column_config.NumberColumn(
            "Discount (₹)", format="%.2f", width="small"
        ),
        "Refund (₹)": st.column_config.NumberColumn("Refund (₹)", format="%.2f", width="small"),
        "Margin pre-store (₹)": st.column_config.NumberColumn(
            "Margin pre-store (₹)",
            format="%.2f",
            width="medium",
            help="Variable contribution per order before night store overhead.",
        ),
        "Prom. min": st.column_config.NumberColumn(
            "Prom. min", format="%d", width="small", help="Promised delivery time in minutes."
        ),
        "Deliv. min": st.column_config.NumberColumn(
            "Deliv. min", format="%d", width="small", help="Actual delivery time in minutes."
        ),
    },
)
selected_rows = selection.selection.rows
if selected_rows:
    detail = filtered[drill_columns].sort_values(
        "created_at", ascending=False
    ).iloc[selected_rows[0]]
    st.write("Selected order")
    st.json({key: str(value) for key, value in detail.to_dict().items()})

st.divider()
st.header("Free delivery experiment")
experiment = analysis["12"]
ctrl = experiment["night_orders_per_assigned_user"]["control_mean"]
free = experiment["night_orders_per_assigned_user"]["free_delivery_mean"]
lift = experiment["night_orders_per_assigned_user"]["lift_pct"]
experiment_cols = st.columns(4)
experiment_cols[0].metric("Control night orders / user", f"{ctrl:.3f}")
experiment_cols[1].metric("Free-delivery night orders / user", f"{free:.3f}")
experiment_cols[2].metric("Night-order lift", f"{lift:+.1f}%")
experiment_cols[3].metric(
    "95% CI for difference",
    f"[{experiment['night_orders_per_assigned_user']['ci95_low']:.3f}, "
    f"{experiment['night_orders_per_assigned_user']['ci95_high']:.3f}]",
)
st.caption(
    "Margin in the experiment is variable contribution per assigned user before fixed store-night "
    "overhead; that overhead is shared and not causally attributable to a random user."
)
weekly_experiment = pd.DataFrame(experiment["weekly_night_orders"])
if not weekly_experiment.empty:
    weekly_plot = go.Figure()
    weeks = weekly_experiment["week"]
    for name, mean_column, low_column, high_column, color, fill_color in (
        (
            "Control",
            "control_mean",
            "control_ci95_low",
            "control_ci95_high",
            "#4C78A8",
            "rgba(76, 120, 168, 0.14)",
        ),
        (
            "Free delivery",
            "free_delivery_mean",
            "free_delivery_ci95_low",
            "free_delivery_ci95_high",
            "#F58518",
            "rgba(245, 133, 24, 0.14)",
        ),
    ):
        weekly_plot.add_trace(
            go.Scatter(
                x=weeks,
                y=weekly_experiment[low_column],
                mode="lines",
                line={"width": 0},
                showlegend=False,
                hoverinfo="skip",
                legendgroup=name,
            )
        )
        weekly_plot.add_trace(
            go.Scatter(
                x=weeks,
                y=weekly_experiment[high_column],
                mode="lines",
                line={"width": 0},
                fill="tonexty",
                fillcolor=fill_color,
                showlegend=False,
                hoverinfo="skip",
                legendgroup=name,
            )
        )
        weekly_plot.add_trace(
            go.Scatter(
                x=weeks,
                y=weekly_experiment[mean_column],
                mode="lines+markers",
                name=name,
                line={"color": color, "width": 3},
                marker={"color": color, "size": 8},
                customdata=list(
                    zip(weekly_experiment[low_column], weekly_experiment[high_column])
                ),
                hovertemplate=(
                    "Launch week %{x}<br>%{fullData.name}: %{y:.3f}"
                    "<br>95% CI: [%{customdata[0]:.3f}, %{customdata[1]:.3f}]<extra></extra>"
                ),
                legendgroup=name,
            )
        )
    weekly_plot.update_layout(
        xaxis_title="Launch week",
        yaxis_title="Night orders / assigned user",
        legend_title_text="Assigned group",
        hovermode="x unified",
    )
    st.plotly_chart(weekly_plot, width="stretch")
    st.caption(
        "Shaded bands are 95% t-intervals for each group's weekly mean. Weekly points are "
        "descriptive; use the overall intention-to-treat estimate above for the experiment result."
    )

daytime = experiment["day_orders_per_assigned_user"]
st.subheader("Bonus: daytime halo effect")
st.caption("Do users assigned to free delivery at night also place more daytime orders?")
day_cols = st.columns(3)
day_cols[0].metric("Control day orders / user", f"{daytime['control_mean']:.3f}")
day_cols[1].metric("Free-delivery day orders / user", f"{daytime['free_delivery_mean']:.3f}")
day_cols[2].metric("Difference / user", f"{daytime['difference']:+.3f}")
st.caption(
    f"Free delivery minus control; 95% CI [{daytime['ci95_low']:.3f}, "
    f"{daytime['ci95_high']:.3f}], p={daytime['p_value']:.3g}. "
    "This intention-to-treat comparison includes all assigned users."
)

with st.expander("How to read the economics", expanded=True):
    st.markdown(
        """
        - Net revenue = 22% × (GMV − discount − linked refund) + delivery fee.
        - Variable contribution subtracts rider cost by IST hour and ₹7 packaging per delivered order.
        - Night contribution also subtracts ₹2,300 for every night-enabled store and calendar night
          from launch through the last observed date, including zero-order store-nights.
        - Day means all local hours outside 00:00–03:59 IST.
        """
    )
