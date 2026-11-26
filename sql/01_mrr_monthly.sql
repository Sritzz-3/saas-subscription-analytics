-- MRR is the sum of active monthly-equivalent subscription revenue on month start; ARR=12x MRR.
WITH customer_month AS (
 SELECT c.customer_id, cal.month, COALESCE(SUM(p.mrr),0) AS mrr
 FROM customers c JOIN calendar cal ON cal.month_start>=substr(c.signup_date,1,7)||'-01'
 LEFT JOIN subscription_periods p ON p.customer_id=c.customer_id AND p.start_date<=cal.month_start AND (p.end_date IS NULL OR p.end_date>cal.month_start)
 GROUP BY c.customer_id,cal.month
)
SELECT month,SUM(mrr) mrr,SUM(mrr)*12 arr,SUM(CASE WHEN mrr>0 THEN 1 ELSE 0 END) active_customers,
 SUM(mrr)*1.0/NULLIF(SUM(CASE WHEN mrr>0 THEN 1 ELSE 0 END),0) arpa
FROM customer_month GROUP BY month ORDER BY month;
