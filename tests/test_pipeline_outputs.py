from pathlib import Path
import unittest
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = PROJECT_ROOT / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"

EXPECTED_CSVS = [
    "00_data_quality_audit.csv",
    "01_revenue_mom_trends.csv",
    "02_delivery_sla_vs_reviews.csv",
    "03_state_logistics_sla.csv",
    "04_category_pareto.csv",
    "05_rfm_segment_summary.csv",
    "06_cohort_retention_matrix.csv",
    "07_funnel_channel_roi.csv",
]

EXPECTED_CHARTS = [
    "01_revenue_mom_trend.png",
    "02_delivery_sla_reviews.png",
    "03_rfm_segments.png",
    "04_funnel_channel_roi.png",
]


class TestPipelineOutputs(unittest.TestCase):
    def test_all_csv_exports_exist_and_nonempty(self):
        for name in EXPECTED_CSVS:
            path = REPORTS_DIR / name
            self.assertTrue(path.exists(), f"Missing CSV: {name}")
            df = pd.read_csv(path)
            self.assertGreater(len(df), 0, f"Empty CSV: {name}")

    def test_all_charts_exist_and_nonempty(self):
        for name in EXPECTED_CHARTS:
            path = CHARTS_DIR / name
            self.assertTrue(path.exists(), f"Missing chart: {name}")
            self.assertGreater(path.stat().st_size, 10_000, f"Chart too small: {name}")

    def test_no_fail_statuses_in_sql_audit(self):
        audit = pd.read_csv(REPORTS_DIR / "00_data_quality_audit.csv")
        fails = audit[audit["status"] == "FAIL"]
        self.assertEqual(len(fails), 0, f"SQL audit FAIL rows found:\n{fails}")

    def test_delivery_sla_share_sums_to_100(self):
        sla = pd.read_csv(REPORTS_DIR / "02_delivery_sla_vs_reviews.csv")
        total = pd.to_numeric(sla["order_share_pct"]).sum()
        self.assertAlmostEqual(total, 100.0, delta=0.2)

    def test_state_share_sums_to_100_and_valid_count(self):
        state = pd.read_csv(REPORTS_DIR / "03_state_logistics_sla.csv")
        self.assertLessEqual(len(state), 27)
        self.assertEqual(state["customer_state"].nunique(), len(state))
        total = pd.to_numeric(state["gmv_share_pct"]).sum()
        self.assertAlmostEqual(total, 100.0, delta=0.25)

    def test_category_pareto_is_monotonic_to_100(self):
        cat = pd.read_csv(REPORTS_DIR / "04_category_pareto.csv")
        cum = pd.to_numeric(cat["cum_gmv_share_pct"])
        self.assertTrue(cum.is_monotonic_increasing)
        self.assertAlmostEqual(cum.iloc[-1], 100.0, delta=0.1)

    def test_rfm_shares_sum_to_100(self):
        rfm = pd.read_csv(REPORTS_DIR / "05_rfm_segment_summary.csv")
        self.assertAlmostEqual(pd.to_numeric(rfm["buyer_share_pct"]).sum(), 100.0, delta=0.2)
        self.assertAlmostEqual(pd.to_numeric(rfm["revenue_share_pct"]).sum(), 100.0, delta=0.2)

    def test_funnel_monotonic_counts(self):
        funnel = pd.read_csv(REPORTS_DIR / "07_funnel_channel_roi.csv")
        self.assertTrue((funnel["closed_deals"] <= funnel["total_mqls"]).all())
        self.assertTrue((funnel["activated_sellers"] <= funnel["closed_deals"]).all())


if __name__ == "__main__":
    unittest.main()
