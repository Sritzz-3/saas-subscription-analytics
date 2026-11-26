-- Monthly NRR/GRR use the immediately prior active cohort. T12 NRR/GRR hold fixed the cohort active 12 months earlier.
WITH cm AS (SELECT c.customer_id,cal.month,COALESCE(SUM(p.mrr),0) mrr FROM customers c JOIN calendar cal ON cal.month_start>=substr(c.signup_date,1,7)||'-01' LEFT JOIN subscription_periods p ON p.customer_id=c.customer_id AND p.start_date<=cal.month_start AND (p.end_date IS NULL OR p.end_date>cal.month_start) GROUP BY c.customer_id,cal.month),
lagged AS (SELECT *,LAG(mrr,1,0) OVER(PARTITION BY customer_id ORDER BY month) prev_mrr,LAG(mrr,12) OVER(PARTITION BY customer_id ORDER BY month) mrr_12 FROM cm)
SELECT month,SUM(CASE WHEN prev_mrr>0 THEN mrr ELSE 0 END)*1.0/NULLIF(SUM(prev_mrr),0) nrr_monthly,
 SUM(CASE WHEN prev_mrr>0 THEN MIN(prev_mrr,mrr) ELSE 0 END)*1.0/NULLIF(SUM(prev_mrr),0) grr_monthly,
 SUM(CASE WHEN mrr_12>0 THEN mrr ELSE 0 END)*1.0/NULLIF(SUM(CASE WHEN mrr_12>0 THEN mrr_12 ELSE 0 END),0) nrr_t12,
 SUM(CASE WHEN mrr_12>0 THEN MIN(mrr_12,mrr) ELSE 0 END)*1.0/NULLIF(SUM(CASE WHEN mrr_12>0 THEN mrr_12 ELSE 0 END),0) grr_t12
FROM lagged GROUP BY month ORDER BY month;
