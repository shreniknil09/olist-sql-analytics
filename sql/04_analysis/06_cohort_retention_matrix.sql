-- Q6: Monthly Buyer Cohort Retention Matrix (Month 0 to Month 6, % Retained)

SELECT
    cohort_month,
    MAX(cohort_size) AS cohort_size,
    MAX(retention_rate_pct) FILTER (WHERE month_number = 1) AS m1_pct,
    MAX(retention_rate_pct) FILTER (WHERE month_number = 2) AS m2_pct,
    MAX(retention_rate_pct) FILTER (WHERE month_number = 3) AS m3_pct,
    MAX(retention_rate_pct) FILTER (WHERE month_number = 4) AS m4_pct,
    MAX(retention_rate_pct) FILTER (WHERE month_number = 5) AS m5_pct,
    MAX(retention_rate_pct) FILTER (WHERE month_number = 6) AS m6_pct
FROM mart.cohort_retention
GROUP BY cohort_month
ORDER BY cohort_month;
