from pathlib import Path
import pandas as pd

BI_DIR = Path("data/bi")
OUT_DIR = Path("app_data")


def find_col(df: pd.DataFrame, candidates: list[str], required: bool = True) -> str | None:
    lower_map = {c.lower(): c for c in df.columns}
    for cand in candidates:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    if required:
        raise KeyError(
            f"None of {candidates} found. Available columns: {list(df.columns)}"
        )
    return None


def to_bool_nullable(s: pd.Series) -> pd.Series:
    if pd.api.types.is_bool_dtype(s):
        return s.astype("boolean")
    mapping = {
        "true": True, "t": True, "1": True, "1.0": True, "yes": True,
        "false": False, "f": False, "0": False, "0.0": False, "no": False,
    }
    return s.astype("string").str.strip().str.lower().map(mapping).astype("boolean")


def build_order_summary() -> pd.DataFrame:
    src = BI_DIR / "mart_order_summary.csv"
    df = pd.read_csv(src)

    pay_col = find_col(df, ["primary_payment_type", "payment_type", "main_payment_type"])
    order_col = find_col(
        df,
        ["delay_bucket_order", "delay_bucket_sort", "delay_bucket_rank", "delay_bucket_id"],
        required=False,
    )

    df["is_delivered"] = to_bool_nullable(df["is_delivered"])
    df["is_late_delivery"] = to_bool_nullable(df["is_late_delivery"])
    df["purchase_month"] = pd.to_datetime(df["purchase_month"], errors="coerce")

    df = df[df["is_delivered"].fillna(False)].copy()

    keep = {
        "order_id": df["order_id"].astype(str),
        "purchase_month": df["purchase_month"].dt.strftime("%Y-%m-%d"),
        "customer_state": df["customer_state"].fillna("Unknown").astype(str).str.upper(),
        "payment_type": df[pay_col].fillna("unknown").astype(str).str.lower(),
        "is_late_delivery": df["is_late_delivery"],
        "gmv_price_brl": pd.to_numeric(df["gmv_price_brl"], errors="coerce").fillna(0.0).astype("float64"),
        "order_items_total_brl": pd.to_numeric(df["order_items_total_brl"], errors="coerce").fillna(0.0).astype("float64"),
        "review_score": pd.to_numeric(df["review_score"], errors="coerce").astype("float32"),
        "delivery_delay_bucket": df["delivery_delay_bucket"].fillna("Not Delivered / Missing Date").astype(str),
    }
    if order_col:
        keep["delay_bucket_order"] = pd.to_numeric(df[order_col], errors="coerce").fillna(99).astype("int16")

    out = pd.DataFrame(keep)
    out_path = OUT_DIR / "order_summary.csv.gz"
    out.to_csv(out_path, index=False, compression="gzip")

    delivered = out["order_id"].nunique()
    gmv = float(out["gmv_price_brl"].sum())
    aov = float(out["order_items_total_brl"].sum()) / delivered if delivered else 0.0
    sla = out[out["is_late_delivery"].notna()]
    late_pct = (100.0 * float(sla["is_late_delivery"].sum()) / len(sla)) if len(sla) else 0.0
    avg_rev = float(sla["review_score"].dropna().mean()) if len(sla) else 0.0
    print(f"order_summary.csv.gz saved ({len(out):,} rows, {out_path.stat().st_size / 1e6:.2f} MB)")
    print(f"KPIs -> Orders: {delivered:,} | GMV: R$ {gmv:,.0f} | AOV: {aov:.2f} | Late %: {late_pct:.2f}% | Avg Review: {avg_rev:.2f}")
    return out


def build_funnel_channels() -> pd.DataFrame:
    src = BI_DIR / "mart_funnel_channel_performance.csv"
    df = pd.read_csv(src)

    ch_col = find_col(df, ["origin", "channel", "funnel_channel", "lead_origin", "marketing_channel"])
    mql_col = find_col(df, ["mqls", "mql_count", "total_mqls", "qualified_leads", "leads"], required=False)

    out_dict = {
        "channel": df[ch_col].fillna("unknown").astype(str),
        "delivered_gmv_brl": pd.to_numeric(df["delivered_gmv_brl"], errors="coerce").fillna(0.0).astype("float64"),
        "closed_deals": pd.to_numeric(df["closed_deals"], errors="coerce").fillna(0).astype("int32"),
    }
    if mql_col:
        out_dict["mql_count"] = pd.to_numeric(df[mql_col], errors="coerce").fillna(0).astype("int32")

    out = pd.DataFrame(out_dict)
    out_path = OUT_DIR / "funnel_channels.csv.gz"
    out.to_csv(out_path, index=False, compression="gzip")
    print(f"funnel_channels.csv.gz saved ({len(out):,} rows, {out_path.stat().st_size / 1e6:.2f} MB, columns={list(out.columns)})")
    return out


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_order_summary()
    build_funnel_channels()
