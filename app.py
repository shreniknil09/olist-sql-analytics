from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Olist Executive Dashboard — Growth & SLA Risk",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Semantic Color Tokens ────────────────────────────────────────────────────
NAVY = "#0F172A"
SLATE = "#64748B"
BORDER = "#E2E8F0"
TEAL = "#0F766E"
TEAL_BRIGHT = "#14B8A6"
AMBER = "#D97706"
CORAL = "#DC2626"
CORAL_DARK = "#B91C1C"
GRAY_BAR = "#94A3B8"

BUCKET_FALLBACK_ORDER = {
    "Early (>3 days)": 0,
    "Early (1-3 days)": 1,
    "On Time (0 days)": 2,
    "Late (1-3 days)": 3,
    "Late (4-7 days)": 4,
    "Late (8-14 days)": 5,
    "Late (15+ days)": 6,
}

# ── Styling ──────────────────────────────────────────────────────────────────
st.markdown(
    f"""
    <style>
      header[data-testid="stHeader"] {{
        background: rgba(248, 250, 252, 0.96);
        backdrop-filter: blur(4px);
      }}
      .block-container,
      div[data-testid="stMainBlockContainer"] {{
        padding-top: 4.25rem !important;
        padding-bottom: 1.5rem !important;
        max-width: 1400px;
      }}
      .hero-banner {{
        background: {NAVY};
        border-radius: 10px;
        padding: 13px 20px;
        border-left: 5px solid {TEAL_BRIGHT};
        margin-bottom: 10px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
      }}
      .hero-title {{
        color: #FFFFFF;
        font-size: 1.45rem;
        font-weight: 700;
        margin: 0;
        line-height: 1.25;
      }}
      .hero-sub {{
        color: #94A3B8;
        font-size: 0.86rem;
        margin: 4px 0 0 0;
      }}
      .hero-pill {{
        background: rgba(20, 184, 166, 0.16);
        color: #5EEAD4;
        border: 1px solid rgba(94, 234, 212, 0.35);
        border-radius: 999px;
        padding: 5px 12px;
        font-size: 0.78rem;
        font-weight: 600;
        white-space: nowrap;
      }}
      .kpi-card {{
        background: #FFFFFF;
        border: 1px solid {BORDER};
        border-radius: 8px;
        padding: 10px 14px 10px 14px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        height: 100%;
      }}
      .kpi-label {{
        font-size: 0.78rem;
        font-weight: 600;
        color: #475569;
        margin-bottom: 4px;
      }}
      .kpi-value {{
        font-size: 1.65rem;
        font-weight: 700;
        color: {NAVY};
        line-height: 1.15;
        font-variant-numeric: tabular-nums;
      }}
      .kpi-sub {{
        font-size: 0.74rem;
        color: {SLATE};
        margin-top: 5px;
      }}
      .chart-title {{
        font-size: 0.96rem;
        font-weight: 700;
        color: {NAVY};
        margin: 0 0 2px 0;
      }}
      .chart-sub {{
        font-size: 0.77rem;
        color: {SLATE};
        margin: 0 0 6px 0;
      }}
      .footer-bar {{
        border-top: 1px solid {BORDER};
        margin-top: 18px;
        padding-top: 10px;
        font-size: 0.78rem;
        color: {SLATE};
        text-align: center;
      }}
      .footer-bar a {{
        color: {TEAL};
        text-decoration: none;
        font-weight: 600;
      }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ── Helpers ──────────────────────────────────────────────────────────────────
def to_bool_nullable(s: pd.Series) -> pd.Series:
    if pd.api.types.is_bool_dtype(s):
        return s.astype("boolean")
    mapping = {
        "true": True, "t": True, "1": True, "1.0": True, "yes": True,
        "false": False, "f": False, "0": False, "0.0": False, "no": False,
    }
    return s.astype("string").str.strip().str.lower().map(mapping).astype("boolean")


def format_brl(val: float) -> str:
    if val >= 1_000_000:
        return f"R$ {val / 1_000_000:.2f}M"
    return f"R$ {val:,.0f}"


def compute_kpis(df: pd.DataFrame) -> dict:
    orders = int(df["order_id"].nunique())
    gmv = float(df["gmv_price_brl"].sum())
    aov = float(df["order_items_total_brl"].sum()) / orders if orders else 0.0
    sla = df[df["is_late_delivery"].notna()]
    sla_count = len(sla)
    late_pct = (100.0 * float(sla["is_late_delivery"].sum()) / sla_count) if sla_count else None
    rev_series = sla["review_score"].dropna()
    rev_count = len(rev_series)
    avg_rev = float(rev_series.mean()) if rev_count else None
    return {
        "orders": orders,
        "gmv": gmv,
        "aov": aov,
        "late_pct": late_pct,
        "avg_rev": avg_rev,
        "sla_count": sla_count,
        "rev_count": rev_count,
    }


def render_kpi(label: str, value: str, sub: str, accent: str, val_color: str = NAVY) -> None:
    st.markdown(
        f"""
        <div class="kpi-card" style="border-top: 4px solid {accent};">
          <div class="kpi-label">{label}</div>
          <div class="kpi-value" style="color: {val_color};">{value}</div>
          <div class="kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def reset_filters() -> None:
    st.session_state["filter_month"] = "All"
    st.session_state["filter_state"] = "All"
    st.session_state["filter_payment"] = "All"


@st.cache_data
def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    data_dir = Path("app_data")
    orders = pd.read_csv(
        data_dir / "order_summary.csv.gz",
        dtype={
            "order_id": str,
            "customer_state": str,
            "payment_type": str,
            "delivery_delay_bucket": str,
        },
    )
    orders["purchase_month"] = pd.to_datetime(orders["purchase_month"], errors="coerce")
    orders["month_label"] = orders["purchase_month"].dt.strftime("%Y-%m")
    orders["is_late_delivery"] = to_bool_nullable(orders["is_late_delivery"])
    orders["gmv_price_brl"] = pd.to_numeric(orders["gmv_price_brl"], errors="coerce").fillna(0.0)
    orders["order_items_total_brl"] = pd.to_numeric(orders["order_items_total_brl"], errors="coerce").fillna(0.0)
    orders["review_score"] = pd.to_numeric(orders["review_score"], errors="coerce")
    if "delay_bucket_order" in orders.columns:
        orders["delay_bucket_order"] = pd.to_numeric(orders["delay_bucket_order"], errors="coerce").fillna(99).astype("int16")

    funnel = pd.read_csv(data_dir / "funnel_channels.csv.gz")
    funnel["delivered_gmv_brl"] = pd.to_numeric(funnel["delivered_gmv_brl"], errors="coerce").fillna(0.0)
    funnel["closed_deals"] = pd.to_numeric(funnel["closed_deals"], errors="coerce").fillna(0).astype("int32")
    if "mql_count" in funnel.columns:
        funnel["mql_count"] = pd.to_numeric(funnel["mql_count"], errors="coerce").fillna(0).astype("int32")

    return orders, funnel


# ── Load & Baseline ──────────────────────────────────────────────────────────
orders_df, funnel_df = load_data()
base_kpis = compute_kpis(orders_df)

# ── Hero Header ──────────────────────────────────────────────────────────────
st.markdown(
    f"""
    <div class="hero-banner">
      <div>
        <div class="hero-title">Olist Executive Dashboard — Growth &amp; SLA Risk</div>
        <div class="hero-sub">
          {base_kpis['orders']:,} Delivered Orders &nbsp;·&nbsp;
          {format_brl(base_kpis['gmv'])} GMV &nbsp;·&nbsp;
          PostgreSQL Mart Layer (2016–2018)
        </div>
      </div>
      <div class="hero-pill">PostgreSQL → CSV.gz → Streamlit · 8/8 Tests Passed</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Filter Bar ───────────────────────────────────────────────────────────────
months = ["All"] + sorted(orders_df["month_label"].dropna().unique().tolist())
states = ["All"] + sorted(orders_df["customer_state"].dropna().unique().tolist())
payments = ["All"] + sorted(orders_df["payment_type"].dropna().unique().tolist())

f1, f2, f3, f4 = st.columns([2, 1.5, 2, 1], vertical_alignment="bottom")
sel_month = f1.selectbox("MONTH", months, key="filter_month")
sel_state = f2.selectbox("STATE", states, key="filter_state")
sel_payment = f3.selectbox("PAYMENT TYPE", payments, key="filter_payment")
f4.button("Reset filters", on_click=reset_filters)

is_filtered = any(v != "All" for v in (sel_month, sel_state, sel_payment))

filtered = orders_df
if sel_month != "All":
    filtered = filtered[filtered["month_label"] == sel_month]
if sel_state != "All":
    filtered = filtered[filtered["customer_state"] == sel_state]
if sel_payment != "All":
    filtered = filtered[filtered["payment_type"] == sel_payment]

if filtered.empty:
    st.info("No delivered orders match the selected filter combination. Click **Reset filters** to restore the full view.")
    st.stop()

kpis = compute_kpis(filtered)

# ── KPI Strip ────────────────────────────────────────────────────────────────
share_pct = 100.0 * kpis["orders"] / base_kpis["orders"]

k1, k2, k3, k4, k5 = st.columns(5)
with k1:
    sub = f"{share_pct:.1f}% of all delivered" if is_filtered else "Distinct delivered orders"
    render_kpi("Delivered Orders", f"{kpis['orders']:,}", sub, TEAL)
with k2:
    sub = f"{100.0 * kpis['gmv'] / base_kpis['gmv']:.1f}% of total GMV" if is_filtered else f"R$ {kpis['gmv']:,.0f} product GMV"
    render_kpi("Delivered GMV (BRL)", format_brl(kpis["gmv"]), sub, TEAL)
with k3:
    sub = f"{kpis['aov'] - base_kpis['aov']:+.2f} vs. {base_kpis['aov']:.2f} overall" if is_filtered else "Items total ÷ orders"
    render_kpi("AOV (BRL)", f"{kpis['aov']:.2f}", sub, TEAL)
with k4:
    if kpis["late_pct"] is None or base_kpis["late_pct"] is None:
        render_kpi("Late Delivery %", "N/A", "No SLA-tracked orders", CORAL)
    else:
        late_diff = kpis["late_pct"] - base_kpis["late_pct"]
        sub = f"{late_diff:+.2f} pp vs. {base_kpis['late_pct']:.2f}% overall" if is_filtered else f"{kpis['sla_count']:,} SLA-tracked orders"
        val_col = CORAL if kpis["late_pct"] >= base_kpis["late_pct"] else TEAL
        render_kpi("Late Delivery %", f"{kpis['late_pct']:.2f}%", sub, CORAL, val_color=val_col)
with k5:
    if kpis["avg_rev"] is None or base_kpis["avg_rev"] is None:
        render_kpi("Avg Review (SLA-Tracked)", "N/A", "No SLA-reviewed orders", NAVY)
    else:
        rev_diff = kpis["avg_rev"] - base_kpis["avg_rev"]
        sub = f"{rev_diff:+.2f} vs. {base_kpis['avg_rev']:.2f} overall" if is_filtered else "SLA-tracked, out of 5.00"
        render_kpi("Avg Review (SLA-Tracked)", f"{kpis['avg_rev']:.2f}", sub, NAVY)

st.markdown('<div style="height: 6px;"></div>', unsafe_allow_html=True)

# ── Row 1: Monthly Trend & Delay-to-Review Impact ───────────────────────────
r1c1, r1c2 = st.columns([1.28, 1.0])

with r1c1:
    with st.container(border=True):
        head_l, head_r = st.columns([2.2, 1])
        with head_l:
            st.markdown('<div class="chart-title">Monthly Delivered GMV vs. Late Delivery %</div>', unsafe_allow_html=True)
        with head_r:
            hide_partial = st.toggle(
                "Hide <50 orders",
                value=True,
                help="Hides tiny edge months like Sep 2016 where 1 late order spikes Late % to 100%.",
            )

        monthly = (
            filtered.groupby("month_label", as_index=False)
            .agg(
                orders=("order_id", "nunique"),
                gmv=("gmv_price_brl", "sum"),
                sla_orders=("is_late_delivery", lambda s: int(s.notna().sum())),
                late_orders=("is_late_delivery", lambda s: int(s.fillna(False).sum())),
            )
            .sort_values("month_label")
        )
        if hide_partial and (monthly["orders"] >= 50).any():
            monthly = monthly[monthly["orders"] >= 50].copy()

        monthly["late_pct"] = monthly.apply(
            lambda r: (100.0 * r["late_orders"] / r["sla_orders"]) if r["sla_orders"] else 0.0,
            axis=1,
        )
        peak_row = monthly.loc[monthly["gmv"].idxmax()]
        st.markdown(
            f'<div class="chart-sub">Peak month shown: {peak_row["month_label"]} ({format_brl(peak_row["gmv"])} · {int(peak_row["orders"]):,} orders)</div>',
            unsafe_allow_html=True,
        )

        fig1 = go.Figure()
        fig1.add_trace(
            go.Bar(
                x=monthly["month_label"],
                y=monthly["gmv"],
                name="Delivered GMV (BRL)",
                marker_color=TEAL,
                customdata=monthly[["orders"]],
                hovertemplate="<b>%{x}</b><br>GMV: R$ %{y:,.0f}<br>Orders: %{customdata[0]:,}<extra></extra>",
            )
        )
        fig1.add_trace(
            go.Scatter(
                x=monthly["month_label"],
                y=monthly["late_pct"],
                name="Late Delivery %",
                yaxis="y2",
                mode="lines+markers",
                line=dict(color=CORAL, width=2.3),
                marker=dict(size=5, color=CORAL),
                hovertemplate="Late Delivery: %{y:.2f}%<extra></extra>",
            )
        )
        y2_max = max(22.0, float(monthly["late_pct"].max()) * 1.18)
        fig1.update_layout(
            height=270,
            margin=dict(l=8, r=8, t=12, b=10),
            paper_bgcolor="white",
            plot_bgcolor="white",
            hovermode="x unified",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(size=11)),
            xaxis=dict(type="category", tickangle=-35, tickfont=dict(size=10), showgrid=False),
            yaxis=dict(tickprefix="R$ ", gridcolor="#F1F5F9", tickfont=dict(size=10)),
            yaxis2=dict(
                overlaying="y",
                side="right",
                range=[0, y2_max],
                ticksuffix="%",
                showgrid=False,
                tickfont=dict(size=10, color=CORAL),
            ),
        )
        st.plotly_chart(fig1, width="stretch", config={"displayModeBar": False})

with r1c2:
    with st.container(border=True):
        st.markdown('<div class="chart-title">1-Star Review Rate by Delivery Delay Bucket</div>', unsafe_allow_html=True)

        rev_df = filtered[
            (filtered["delivery_delay_bucket"] != "Not Delivered / Missing Date")
            & (filtered["review_score"].notna())
        ].copy()

        if rev_df.empty:
            st.info("No SLA-reviewed orders for this selection.")
        else:
            if "delay_bucket_order" in rev_df.columns:
                order_col = "delay_bucket_order"
            else:
                rev_df["_sort_order"] = rev_df["delivery_delay_bucket"].map(BUCKET_FALLBACK_ORDER).fillna(99)
                order_col = "_sort_order"

            buckets = (
                rev_df.groupby("delivery_delay_bucket", as_index=False)
                .agg(
                    sort_key=(order_col, "min"),
                    reviewed=("review_score", "count"),
                    one_star=("review_score", lambda s: int((s == 1).sum())),
                    avg_score=("review_score", "mean"),
                )
                .sort_values("sort_key")
            )
            buckets["one_star_pct"] = 100.0 * buckets["one_star"] / buckets["reviewed"]

            def bucket_color(label: str) -> str:
                if label.startswith(("Early", "On Time")):
                    return TEAL
                if "1-3" in label or "4-7" in label:
                    return AMBER
                if "8-14" in label:
                    return CORAL
                return CORAL_DARK

            colors = [bucket_color(lbl) for lbl in buckets["delivery_delay_bucket"]]
            early_val = buckets.loc[buckets["delivery_delay_bucket"].str.contains(">3", na=False), "one_star_pct"]
            late15_val = buckets.loc[buckets["delivery_delay_bucket"].str.contains("15\\+", na=False), "one_star_pct"]
            sub_txt = (
                f"Late (15+ days): {late15_val.iloc[0]:.1f}% 1-star vs. {early_val.iloc[0]:.1f}% when >3 days early"
                if len(early_val) and len(late15_val)
                else "Share of reviewed delivered orders rated 1 star"
            )
            st.markdown(f'<div class="chart-sub">{sub_txt}</div>', unsafe_allow_html=True)

            max_pct = float(buckets["one_star_pct"].max())
            fig2 = go.Figure(
                go.Bar(
                    x=buckets["one_star_pct"],
                    y=buckets["delivery_delay_bucket"],
                    orientation="h",
                    marker_color=colors,
                    text=[f"{v:.1f}%" for v in buckets["one_star_pct"]],
                    textposition="outside",
                    textfont=dict(size=11, color=NAVY),
                    cliponaxis=False,
                    customdata=buckets[["reviewed", "avg_score"]],
                    hovertemplate=(
                        "<b>%{y}</b><br>1-Star Rate: %{x:.1f}%<br>"
                        "Avg Review: %{customdata[1]:.2f}/5<br>"
                        "Reviews: %{customdata[0]:,}<extra></extra>"
                    ),
                )
            )
            fig2.update_layout(
                height=275,
                margin=dict(l=8, r=24, t=12, b=10),
                paper_bgcolor="white",
                plot_bgcolor="white",
                yaxis=dict(
                    categoryorder="array",
                    categoryarray=buckets["delivery_delay_bucket"].tolist()[::-1],
                    tickfont=dict(size=11),
                ),
                xaxis=dict(range=[0, max(88.0, max_pct * 1.2)], visible=False),
            )
            st.plotly_chart(fig2, width="stretch", config={"displayModeBar": False})

# ── Row 2: Top 10 States & Seller Funnel ────────────────────────────────────
r2c1, r2c2 = st.columns([1.28, 1.0])

with r2c1:
    with st.container(border=True):
        st.markdown('<div class="chart-title">Top 10 States by Delivered GMV (Colored by Late %)</div>', unsafe_allow_html=True)

        state_agg = (
            filtered.groupby("customer_state", as_index=False)
            .agg(
                orders=("order_id", "nunique"),
                gmv=("gmv_price_brl", "sum"),
                aov_sum=("order_items_total_brl", "sum"),
                sla_orders=("is_late_delivery", lambda s: int(s.notna().sum())),
                late_orders=("is_late_delivery", lambda s: int(s.fillna(False).sum())),
                avg_review=("review_score", "mean"),
            )
            .sort_values("gmv", ascending=False)
        )
        state_agg["late_pct"] = state_agg.apply(
            lambda r: (100.0 * r["late_orders"] / r["sla_orders"]) if r["sla_orders"] else 0.0,
            axis=1,
        )
        state_agg["share_pct"] = 100.0 * state_agg["gmv"] / kpis["gmv"] if kpis["gmv"] else 0.0
        top10 = state_agg.head(10).copy()
        top3_share = float(top10.head(3)["share_pct"].sum())
        st.markdown(
            f'<div class="chart-sub">Top 3 states capture {top3_share:.1f}% of GMV · Bar color = Late % (Teal = low → Coral = high)</div>',
            unsafe_allow_html=True,
        )

        cmin = min(4.0, float(top10["late_pct"].min()))
        cmax = max(16.0, float(top10["late_pct"].max()))
        fig3 = go.Figure(
            go.Bar(
                x=top10["gmv"],
                y=top10["customer_state"],
                orientation="h",
                marker=dict(
                    color=top10["late_pct"],
                    colorscale=[[0.0, TEAL], [0.45, AMBER], [1.0, CORAL]],
                    cmin=cmin,
                    cmax=cmax,
                    colorbar=dict(title="Late %", thickness=10, len=0.72, ticksuffix="%"),
                ),
                text=[format_brl(v) for v in top10["gmv"]],
                textposition="outside",
                textfont=dict(size=10.5, color=NAVY),
                cliponaxis=False,
                customdata=top10[["orders", "share_pct", "late_pct", "avg_review"]].assign(
                    avg_review=lambda d: d["avg_review"].fillna(0.0)
                ),
                hovertemplate=(
                    "<b>%{y}</b><br>GMV: R$ %{x:,.0f} (%{customdata[1]:.1f}%)<br>"
                    "Orders: %{customdata[0]:,}<br>Late Delivery: %{customdata[2]:.2f}%<br>"
                    "Avg Review: %{customdata[3]:.2f}<extra></extra>"
                ),
            )
        )
        fig3.update_layout(
            height=270,
            margin=dict(l=8, r=36, t=10, b=8),
            paper_bgcolor="white",
            plot_bgcolor="white",
            yaxis=dict(
                categoryorder="array",
                categoryarray=top10["customer_state"].tolist()[::-1],
                tickfont=dict(size=11),
            ),
            xaxis=dict(range=[0, float(top10["gmv"].max()) * 1.24], visible=False),
        )
        st.plotly_chart(fig3, width="stretch", config={"displayModeBar": False})

with r2c2:
    with st.container(border=True):
        st.markdown('<div class="chart-title">Seller Funnel GMV by Channel (100+ MQLs)</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="chart-sub">Full-period rollup (independent of slicers) · Gray = unattributed "unknown"/"other"</div>',
            unsafe_allow_html=True,
        )

        f_plot = funnel_df.copy()
        if "mql_count" in f_plot.columns:
            f_plot = f_plot[f_plot["mql_count"] >= 100].copy()
        f_plot = f_plot.sort_values("delivered_gmv_brl", ascending=False)
        f_plot["gmv_per_deal"] = f_plot.apply(
            lambda r: (r["delivered_gmv_brl"] / r["closed_deals"]) if r["closed_deals"] else 0.0,
            axis=1,
        )

        attr_rank = 0
        f_colors = []
        for ch in f_plot["channel"]:
            low = ch.lower()
            if "unknown" in low or "other" in low:
                f_colors.append(GRAY_BAR)
            else:
                f_colors.append(TEAL if attr_rank == 0 else NAVY)
                attr_rank += 1

        def fmt_k(v: float) -> str:
            return f"R$ {v / 1000:.1f}K" if v >= 1000 else f"R$ {v:,.0f}"

        hover_cols = f_plot[["closed_deals", "gmv_per_deal"]].copy()
        if "mql_count" in f_plot.columns:
            hover_cols["mql_count"] = f_plot["mql_count"]
            ht = (
                "<b>%{y}</b><br>GMV: R$ %{x:,.0f}<br>Closed Deals: %{customdata[0]:,}<br>"
                "GMV / Deal: R$ %{customdata[1]:,.0f}<br>MQLs: %{customdata[2]:,}<extra></extra>"
            )
        else:
            ht = (
                "<b>%{y}</b><br>GMV: R$ %{x:,.0f}<br>Closed Deals: %{customdata[0]:,}<br>"
                "GMV / Deal: R$ %{customdata[1]:,.0f}<extra></extra>"
            )

        fig4 = go.Figure(
            go.Bar(
                x=f_plot["delivered_gmv_brl"],
                y=f_plot["channel"],
                orientation="h",
                marker_color=f_colors,
                text=[fmt_k(v) for v in f_plot["delivered_gmv_brl"]],
                textposition="outside",
                textfont=dict(size=10.5, color=NAVY),
                cliponaxis=False,
                customdata=hover_cols,
                hovertemplate=ht,
            )
        )
        fig4.update_layout(
            height=270,
            margin=dict(l=8, r=36, t=10, b=8),
            paper_bgcolor="white",
            plot_bgcolor="white",
            yaxis=dict(
                categoryorder="array",
                categoryarray=f_plot["channel"].tolist()[::-1],
                tickfont=dict(size=11),
            ),
            xaxis=dict(range=[0, float(f_plot["delivered_gmv_brl"].max()) * 1.28], visible=False),
        )
        st.plotly_chart(fig4, width="stretch", config={"displayModeBar": False})

# ── Expandable State Breakdown Table + Download ──────────────────────────────
with st.expander("Explore full state-by-state SLA breakdown & download CSV"):
    table_df = state_agg.copy()
    table_df["aov_brl"] = table_df.apply(lambda r: (r["aov_sum"] / r["orders"]) if r["orders"] else 0.0, axis=1)
    display_df = table_df[
        ["customer_state", "orders", "gmv", "share_pct", "aov_brl", "late_pct", "avg_review"]
    ].rename(
        columns={
            "customer_state": "State",
            "orders": "Delivered Orders",
            "gmv": "GMV (BRL)",
            "share_pct": "GMV Share %",
            "aov_brl": "AOV (BRL)",
            "late_pct": "Late %",
            "avg_review": "Avg Review",
        }
    )

    try:
        st.dataframe(
            display_df,
            width="stretch",
            hide_index=True,
            column_config={
                "Delivered Orders": st.column_config.NumberColumn("Delivered Orders", format="%d"),
                "GMV (BRL)": st.column_config.NumberColumn("GMV (BRL)", format="R$ %.0f"),
                "GMV Share %": st.column_config.NumberColumn("GMV Share %", format="%.2f%%"),
                "AOV (BRL)": st.column_config.NumberColumn("AOV (BRL)", format="R$ %.2f"),
                "Late %": st.column_config.NumberColumn("Late %", format="%.2f%%"),
                "Avg Review": st.column_config.NumberColumn("Avg Review", format="%.2f"),
            },
        )
    except Exception:
        # Fallback when pyarrow DLL is blocked on restricted Windows environments
        fallback_df = display_df.copy()
        fallback_df["Delivered Orders"] = fallback_df["Delivered Orders"].map(lambda v: f"{v:,}")
        fallback_df["GMV (BRL)"] = fallback_df["GMV (BRL)"].map(lambda v: f"R$ {v:,.0f}")
        fallback_df["GMV Share %"] = fallback_df["GMV Share %"].map(lambda v: f"{v:.2f}%")
        fallback_df["AOV (BRL)"] = fallback_df["AOV (BRL)"].map(lambda v: f"R$ {v:.2f}")
        fallback_df["Late %"] = fallback_df["Late %"].map(lambda v: f"{v:.2f}%")
        fallback_df["Avg Review"] = fallback_df["Avg Review"].map(lambda v: f"{v:.2f}" if pd.notna(v) else "N/A")
        st.markdown(fallback_df.to_html(index=False, border=0), unsafe_allow_html=True)

    st.download_button(
        "Download filtered state summary (CSV)",
        data=display_df.to_csv(index=False).encode("utf-8"),
        file_name="olist_state_sla_summary.csv",
        mime="text/csv",
    )

# ── Footer ───────────────────────────────────────────────────────────────────
st.markdown(
    """
    <div class="footer-bar">
      Source: Olist Brazilian E-Commerce + Marketing Funnel (2016–2018) &nbsp;·&nbsp;
      Modeled in PostgreSQL (<code>raw → staging → mart</code>) &nbsp;·&nbsp;
      Companion to Power BI <code>.pbix</code> workbook &nbsp;·&nbsp;
      <a href="https://github.com/shreniknil09/olist-sql-analytics" target="_blank">github.com/shreniknil09/olist-sql-analytics</a>
    </div>
    """,
    unsafe_allow_html=True,
)
