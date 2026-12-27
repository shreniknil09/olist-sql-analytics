from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = PROJECT_ROOT / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"
CHARTS_DIR.mkdir(parents=True, exist_ok=True)

NAVY = "#1E293B"
TEAL = "#0F766E"
TEAL_LIGHT = "#5EEAD4"
CORAL = "#DC2626"
AMBER = "#D97706"
SLATE = "#64748B"
MUTED = "#CBD5E1"
GRID = "#E2E8F0"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "axes.edgecolor": GRID,
        "axes.linewidth": 0.9,
        "axes.titleweight": "bold",
        "axes.titlesize": 12,
        "axes.labelsize": 10,
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
    }
)


def despine(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def chart_revenue_trend():
    df = pd.read_csv(REPORTS_DIR / "01_revenue_mom_trends.csv")
    df["purchase_month"] = pd.to_datetime(df["purchase_month"])
    for col in ["gmv_brl", "rolling_3m_gmv_brl"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    def is_full_month(val):
        if isinstance(val, str) and "/" in val:
            a, b = val.split("/")
            return a.strip() == b.strip()
        return False

    df["is_full"] = df["month_coverage"].apply(is_full_month)
    colors = [TEAL if full else MUTED for full in df["is_full"]]
    labels = df["purchase_month"].dt.strftime("%b '%y")
    x = np.arange(len(df))

    fig, ax = plt.subplots(figsize=(11, 4.8))
    ax.bar(x, df["gmv_brl"] / 1e6, color=colors, width=0.72, label="Monthly GMV (full month)")
    ax.plot(
        x,
        df["rolling_3m_gmv_brl"] / 1e6,
        color=AMBER,
        linewidth=2.3,
        marker="o",
        markersize=3.5,
        label="3-Month Rolling Avg",
    )

    # Legend patch for partial months if any exist
    if (~df["is_full"]).any():
        ax.bar([], [], color=MUTED, label="Partial boundary month")

    ax.set_xticks(x[::2])
    ax.set_xticklabels(labels.iloc[::2], rotation=35, ha="right", fontsize=8.5, color=SLATE)
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("R$ %.1fM"))
    ax.grid(axis="y", color=GRID, linestyle="--", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.set_title("Monthly Delivered GMV & 3-Month Rolling Trend (PostgreSQL Mart)", color=NAVY, pad=12)
    ax.set_ylabel("Delivered Product GMV (BRL)", color=NAVY)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    despine(ax)

    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "01_revenue_mom_trend.png", dpi=160)
    plt.close(fig)


def chart_delivery_sla():
    df = pd.read_csv(REPORTS_DIR / "02_delivery_sla_vs_reviews.csv")
    for col in ["avg_review_score", "pct_1_star", "delivered_orders"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    colors = [
        TEAL if b.startswith(("Early", "On Time")) else CORAL
        for b in df["delivery_delay_bucket"]
    ]
    y = np.arange(len(df))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.7), sharey=True)

    bars1 = ax1.barh(y, df["avg_review_score"], color=colors, height=0.62)
    ax1.set_yticks(y)
    ax1.set_yticklabels(df["delivery_delay_bucket"], fontsize=9.5, color=NAVY)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 5.2)
    ax1.set_title("Average Review Score (out of 5)", color=NAVY, pad=10)
    ax1.grid(axis="x", color=GRID, linestyle="--", linewidth=0.7)
    ax1.set_axisbelow(True)
    for bar, val in zip(bars1, df["avg_review_score"]):
        ax1.text(val + 0.08, bar.get_y() + bar.get_height() / 2, f"{val:.2f}", va="center", fontsize=8.8, color=NAVY)
    despine(ax1)

    bars2 = ax2.barh(y, df["pct_1_star"], color=colors, height=0.62)
    max_pct = max(df["pct_1_star"].max(), 10) * 1.18
    ax2.set_xlim(0, max_pct)
    ax2.set_title("1-Star Review Rate (%)", color=NAVY, pad=10)
    ax2.grid(axis="x", color=GRID, linestyle="--", linewidth=0.7)
    ax2.set_axisbelow(True)
    for bar, val in zip(bars2, df["pct_1_star"]):
        ax2.text(val + max_pct * 0.015, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", fontsize=8.8, color=NAVY)
    despine(ax2)

    fig.suptitle("Delivery SLA Breach Cost: Customer Satisfaction Drops Sharply When Late", fontsize=13, fontweight="bold", color=NAVY, y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(CHARTS_DIR / "02_delivery_sla_reviews.png", dpi=160)
    plt.close(fig)


def chart_rfm_segments():
    df = pd.read_csv(REPORTS_DIR / "05_rfm_segment_summary.csv")
    for col in ["buyer_share_pct", "revenue_share_pct", "total_revenue_brl"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.sort_values("total_revenue_brl", ascending=True).reset_index(drop=True)

    y = np.arange(len(df))
    h = 0.36

    fig, ax = plt.subplots(figsize=(10.5, 5.0))
    b1 = ax.barh(y + h / 2, df["buyer_share_pct"], height=h, color=MUTED, label="Share of Buyers (%)")
    b2 = ax.barh(y - h / 2, df["revenue_share_pct"], height=h, color=TEAL, label="Share of Total Revenue (%)")

    ax.set_yticks(y)
    ax.set_yticklabels(df["rfm_segment"], fontsize=9.5, color=NAVY)
    max_x = max(df["buyer_share_pct"].max(), df["revenue_share_pct"].max()) * 1.2
    ax.set_xlim(0, max_x)
    ax.xaxis.set_major_formatter(mticker.PercentFormatter())
    ax.grid(axis="x", color=GRID, linestyle="--", linewidth=0.7)
    ax.set_axisbelow(True)
    for bar, val in zip(b1, df["buyer_share_pct"]):
        ax.text(val + max_x * 0.012, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", fontsize=8, color=SLATE)
    for bar, val in zip(b2, df["revenue_share_pct"]):
        ax.text(val + max_x * 0.012, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", fontsize=8, fontweight="bold", color=NAVY)

    ax.set_title("RFM Buyer Segments: Share of Unique Buyers vs. Share of Revenue", color=NAVY, pad=12)
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    despine(ax)

    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "03_rfm_segments.png", dpi=160)
    plt.close(fig)


def chart_funnel_roi():
    df = pd.read_csv(REPORTS_DIR / "07_funnel_channel_roi.csv")
    for col in ["delivered_gmv_brl", "avg_gmv_per_closed_deal", "late_delivery_rate_pct", "total_mqls"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    reliable = df[df["sample_flag"] == "Reliable (>=100 MQLs)"].copy()
    if reliable.empty:
        reliable = df.head(8).copy()
    reliable = reliable.sort_values("delivered_gmv_brl", ascending=True).reset_index(drop=True)

    y = np.arange(len(reliable))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.9), sharey=True)

    max_gmv = max(reliable["delivered_gmv_brl"].max(), 1000) * 1.25
    bars1 = ax1.barh(y, reliable["delivered_gmv_brl"], color=TEAL, height=0.6)
    ax1.set_yticks(y)
    ax1.set_yticklabels(reliable["origin"], fontsize=9.5, color=NAVY)
    ax1.set_xlim(0, max_gmv)
    ax1.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"R$ {v/1e3:,.0f}k"))
    ax1.set_title("Total Delivered GMV (BRL)", color=NAVY, pad=10)
    ax1.grid(axis="x", color=GRID, linestyle="--", linewidth=0.7)
    ax1.set_axisbelow(True)
    for bar, val, mqls in zip(bars1, reliable["delivered_gmv_brl"], reliable["total_mqls"]):
        ax1.text(
            val + max_gmv * 0.015,
            bar.get_y() + bar.get_height() / 2,
            f"R$ {val:,.0f} ({int(mqls):,} MQLs)",
            va="center",
            fontsize=7.8,
            color=NAVY,
        )
    despine(ax1)

    yield_vals = reliable["avg_gmv_per_closed_deal"].fillna(0)
    max_y = max(yield_vals.max(), 100) * 1.28
    bar_colors = [
        CORAL if (pd.notna(lr) and lr >= 10.0) else AMBER if (pd.notna(lr) and lr >= 7.0) else TEAL_LIGHT
        for lr in reliable["late_delivery_rate_pct"]
    ]
    bars2 = ax2.barh(y, yield_vals, color=bar_colors, edgecolor=NAVY, linewidth=0.4, height=0.6)
    ax2.set_xlim(0, max_y)
    ax2.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"R$ {v/1e3:,.1f}k"))
    ax2.set_title("Avg GMV per Closed Deal (colored by SLA)", color=NAVY, pad=10)
    ax2.grid(axis="x", color=GRID, linestyle="--", linewidth=0.7)
    ax2.set_axisbelow(True)
    for bar, val, lr in zip(bars2, yield_vals, reliable["late_delivery_rate_pct"]):
        lr_txt = f"{lr:.1f}% late" if pd.notna(lr) else "n/a"
        ax2.text(
            val + max_y * 0.015,
            bar.get_y() + bar.get_height() / 2,
            f"R$ {val:,.0f} ({lr_txt})",
            va="center",
            fontsize=7.8,
            color=NAVY,
        )
    despine(ax2)

    fig.suptitle("Seller Acquisition Funnel ROI (Reliable Channels: >=100 MQLs)", fontsize=13, fontweight="bold", color=NAVY, y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(CHARTS_DIR / "04_funnel_channel_roi.png", dpi=160)
    plt.close(fig)


def main():
    chart_revenue_trend()
    chart_delivery_sla()
    chart_rfm_segments()
    chart_funnel_roi()
    print(f"Saved 4 charts to: {CHARTS_DIR}")


if __name__ == "__main__":
    main()
