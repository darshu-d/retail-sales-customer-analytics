"""Retail Sales & Customer Analytics - Streamlit dashboard.

Reads the star schema in powerbi/model/ (build it first with scripts/build_powerbi_model.py).
Run:  streamlit run dashboard/app.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

MODEL = Path(__file__).resolve().parents[1] / "powerbi" / "model"

BLUE = "#257de0"        # main series colour
ORANGE = "#f47230"      # second categorical slot (channel: Online)
GRID = "#e6e6e6"
TEXT2 = "#666666"
SEQ_BLUES = ["#d6e6f9", "#9cc3f0", "#5c9ee6", "#257de0", "#1a5aa6"]

st.set_page_config(page_title="Retail Sales & Customer Analytics", layout="wide")


@st.cache_data
def load() -> pd.DataFrame:
    fact = pd.read_csv(MODEL / "fact_sales.csv", parse_dates=["order_date"])
    product = pd.read_csv(MODEL / "dim_product.csv")
    store = pd.read_csv(MODEL / "dim_store.csv")
    df = (fact.merge(product[["product_id", "product_name", "category"]], on="product_id")
              .merge(store[["store_id", "region_name", "channel"]], on="store_id"))
    df["profit"] = df.revenue - df.cost
    df["year"] = df.order_date.dt.year
    df["month"] = df.order_date.dt.to_period("M").dt.to_timestamp()
    return df


def style(fig, height=340):
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=40, b=10),
        plot_bgcolor="white", paper_bgcolor="white",
        font=dict(color="#191919", size=12), title_font=dict(size=15),
        legend=dict(orientation="h", y=1.02, x=1, xanchor="right", yanchor="bottom", title=None),
        hoverlabel=dict(bgcolor="white"),
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(color=TEXT2))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont=dict(color=TEXT2))
    return fig


def money(x: float) -> str:
    if abs(x) >= 1e6:
        return f"€{x/1e6:,.2f}M"
    return f"€{x/1e3:,.0f}K" if abs(x) >= 1e3 else f"€{x:,.0f}"


df_all = load()

# ------------------------------------------------------------------ sidebar filters
st.sidebar.header("Filters")
years = st.sidebar.multiselect("Year", sorted(df_all.year.unique()), default=sorted(df_all.year.unique()))
regions = st.sidebar.multiselect("Region", sorted(df_all.region_name.unique()),
                                 default=sorted(df_all.region_name.unique()))
cats = st.sidebar.multiselect("Category", sorted(df_all.category.unique()),
                              default=sorted(df_all.category.unique()))
channels = st.sidebar.multiselect("Channel", sorted(df_all.channel.unique()),
                                  default=sorted(df_all.channel.unique()))
st.sidebar.caption("Synthetic, seeded dataset - 20,000 orders, 2023-2024.")

dims = (df_all.region_name.isin(regions) & df_all.category.isin(cats) & df_all.channel.isin(channels))
df = df_all[dims & df_all.year.isin(years)]

st.title("Retail Sales & Customer Analytics")
st.caption("PostgreSQL → star schema → Streamlit / Power BI · 2023-2024")

if df.empty:
    st.warning("No data for this selection - widen the filters.")
    st.stop()

# ------------------------------------------------------------------ KPIs
revenue, profit = df.revenue.sum(), df.profit.sum()
orders = df.order_id.nunique()
customers = df.customer_id.nunique()
orders_per_cust = df.groupby("customer_id").order_id.nunique()
repeat_rate = (orders_per_cust > 1).mean() * 100

# YoY growth: latest selected year vs the year before, same region/category/channel filters
latest = max(years)
rev_latest = df_all[dims & (df_all.year == latest)].revenue.sum()
rev_prev = df_all[dims & (df_all.year == latest - 1)].revenue.sum()
yoy = (rev_latest / rev_prev - 1) * 100 if rev_prev else np.nan

r1 = st.columns(5)
r1[0].metric("Total revenue", money(revenue))
r1[1].metric("Total profit", money(profit))
r1[2].metric("Profit margin", f"{profit / revenue * 100:.1f}%")
r1[3].metric("Orders", f"{orders:,}")
r1[4].metric("Avg order value", f"€{revenue / orders:,.2f}")
r2 = st.columns(5)
r2[0].metric("Units sold", f"{df.quantity.sum():,}")
r2[1].metric("Active customers", f"{customers:,}")
r2[2].metric("Revenue per customer", f"€{revenue / customers:,.0f}")
r2[3].metric("Repeat customer rate", f"{repeat_rate:.1f}%")
r2[4].metric(f"YoY growth ({latest})", "n/a" if np.isnan(yoy) else f"{yoy:+.1f}%")

st.divider()

# ------------------------------------------------------------------ trend + category
c1, c2 = st.columns([3, 2])
monthly = df.groupby("month", as_index=False).revenue.sum()
monthly["ma3"] = monthly.revenue.rolling(3, min_periods=1).mean()
fig = go.Figure()
fig.add_scatter(x=monthly.month, y=monthly.revenue, name="Monthly revenue", mode="lines+markers",
                line=dict(color=BLUE, width=2), marker=dict(size=8),
                hovertemplate="%{x|%b %Y}<br>€%{y:,.0f}<extra></extra>")
fig.add_scatter(x=monthly.month, y=monthly.ma3, name="3-month average", mode="lines",
                line=dict(color=TEXT2, width=2, dash="dash"),
                hovertemplate="%{x|%b %Y}<br>3M avg €%{y:,.0f}<extra></extra>")
fig.update_layout(title="Monthly revenue", hovermode="x unified")
fig.update_yaxes(tickprefix="€")
c1.plotly_chart(style(fig), width="stretch")

by_cat = df.groupby("category", as_index=False).agg(revenue=("revenue", "sum"), profit=("profit", "sum"))
by_cat = by_cat.sort_values("revenue")
fig = px.bar(by_cat, x="revenue", y="category", orientation="h", title="Revenue by category",
             text=by_cat.revenue.map(money))
fig.update_traces(marker_color=BLUE, textposition="outside", cliponaxis=False,
                  hovertemplate="%{y}<br>€%{x:,.0f}<extra></extra>")
fig.update_layout(xaxis_title=None, yaxis_title=None)
fig.update_xaxes(tickprefix="€", showgrid=True, gridcolor=GRID, range=[0, fig.data[0].x.max() * 1.18])
fig.update_yaxes(showgrid=False)
c2.plotly_chart(style(fig), width="stretch")

# ------------------------------------------------------------------ region x channel + margin scatter
c3, c4 = st.columns(2)
rc = df.groupby(["region_name", "channel"], as_index=False).revenue.sum()
fig = px.bar(rc, x="region_name", y="revenue", color="channel", title="Revenue by region and channel",
             color_discrete_map={"In-store": BLUE, "Online": ORANGE},
             category_orders={"channel": ["In-store", "Online"]})
fig.update_traces(marker_line_color="white", marker_line_width=2,
                  hovertemplate="%{x} · %{fullData.name}<br>€%{y:,.0f}<extra></extra>")
fig.update_layout(xaxis_title=None, yaxis_title=None, bargap=0.35)
fig.update_yaxes(tickprefix="€")
c3.plotly_chart(style(fig), width="stretch")

by_cat["margin_pct"] = by_cat.profit / by_cat.revenue * 100
fig = px.scatter(by_cat, x="revenue", y="margin_pct", text="category",
                 title="Category revenue vs profit margin")
fig.update_traces(marker=dict(size=14, color=BLUE, line=dict(color="white", width=2)),
                  textposition="top center",
                  hovertemplate="%{text}<br>Revenue €%{x:,.0f}<br>Margin %{y:.1f}%<extra></extra>")
top_rev = by_cat.revenue.max()
fig.update_traces(textposition=["middle left" if r == top_rev else "middle right" for r in by_cat.revenue],
                  textfont=dict(size=11, color=TEXT2))
fig.update_layout(xaxis_title="Revenue", yaxis_title="Profit margin %")
fig.update_xaxes(tickprefix="€", showgrid=True, gridcolor=GRID, range=[0, by_cat.revenue.max() * 1.2])
fig.update_yaxes(ticksuffix="%")
c4.plotly_chart(style(fig), width="stretch")

# ------------------------------------------------------------------ RFM
st.subheader("Customer segments (RFM)")
snapshot = df.order_date.max()
rfm = df.groupby("customer_id").agg(
    recency=("order_date", lambda s: (snapshot - s.max()).days),
    frequency=("order_id", "nunique"),
    monetary=("revenue", "sum"),
)
if len(rfm) >= 5:
    rfm["r"] = pd.qcut(rfm.recency.rank(method="first", ascending=False), 5, labels=False) + 1
    rfm["f"] = pd.qcut(rfm.frequency.rank(method="first"), 5, labels=False) + 1
    rfm["m"] = pd.qcut(rfm.monetary.rank(method="first"), 5, labels=False) + 1
    conds = [
        (rfm.r >= 4) & (rfm.f >= 4) & (rfm.m >= 4),
        (rfm.f >= 4) & (rfm.r >= 3),
        (rfm.r >= 4) & (rfm.f <= 2),
        (rfm.r <= 2) & (rfm.f >= 3),
        (rfm.r <= 2) & (rfm.f <= 2),
    ]
    rfm["segment"] = np.select(conds, ["Champions", "Loyal", "New / Promising", "At Risk", "Hibernating"],
                               default="Needs Attention")
    seg = (rfm.groupby("segment")
              .agg(customers=("monetary", "size"), avg_orders=("frequency", "mean"),
                   avg_recency_days=("recency", "mean"), revenue=("monetary", "sum"))
              .reset_index().sort_values("revenue", ascending=False))
    seg["revenue_share_%"] = seg.revenue / seg.revenue.sum() * 100
    seg = seg.rename(columns={"segment": "Segment", "customers": "Customers", "avg_orders": "Avg orders",
                              "avg_recency_days": "Recency (days)", "revenue": "Revenue",
                              "revenue_share_%": "Revenue share"})

    c5, c6 = st.columns([3, 2])
    shades = SEQ_BLUES[::-1] + ["#eaf2fc"]  # darkest = most revenue (seg is sorted)
    fig = go.Figure(go.Treemap(labels=seg.Segment, parents=[""] * len(seg), values=seg.Revenue,
                               marker=dict(colors=shades[:len(seg)]), sort=True))
    fig.update_layout(title="Revenue by RFM segment")
    fig.update_traces(texttemplate="%{label}<br>€%{value:,.0f}", marker=dict(line=dict(color="white", width=2)),
                      hovertemplate="%{label}<br>€%{value:,.0f}<extra></extra>")
    c5.plotly_chart(style(fig, 360), width="stretch")
    c6.dataframe(
        seg.style.format({"Avg orders": "{:.1f}", "Recency (days)": "{:.0f}",
                          "Revenue": "€{:,.0f}", "Revenue share": "{:.1f}%"}),
        hide_index=True, width="stretch",
    )
else:
    st.info("Not enough customers in this selection for RFM scoring.")

# ------------------------------------------------------------------ top products
st.subheader("Top 10 products")
pick = st.selectbox("Category", ["All categories"] + sorted(df.category.unique()))
top = df if pick == "All categories" else df[df.category == pick]
top = (top.groupby(["product_name", "category"], as_index=False)
          .agg(revenue=("revenue", "sum"), units=("quantity", "sum"), profit=("profit", "sum"))
          .nlargest(10, "revenue").sort_values("revenue"))
fig = px.bar(top, x="revenue", y="product_name", orientation="h", text=top.revenue.map(money),
             hover_data={"category": True, "units": ":,", "profit": ":,.0f"})
fig.update_traces(marker_color=BLUE, textposition="outside", cliponaxis=False)
fig.update_layout(xaxis_title=None, yaxis_title=None, title=f"Top 10 products by revenue - {pick}")
fig.update_xaxes(tickprefix="€", showgrid=True, gridcolor=GRID, range=[0, fig.data[0].x.max() * 1.18])
fig.update_yaxes(showgrid=False)
st.plotly_chart(style(fig, 400), width="stretch")
