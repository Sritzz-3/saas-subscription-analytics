-- Logo churn = prior-active customers absent this month / prior active logos; revenue churn uses lost opening MRR.
WITH cm AS (SELECT c.customer_id,cal.month,COALESCE(SUM(p.mrr),0) mrr FROM customers c JOIN calendar cal ON cal.month_start>=substr(c.signup_date,1,7)||'-01' LEFT JOIN subscription_periods p ON p.customer_id=c.customer_id AND p.start_date<=cal.month_start AND (p.end_date IS NULL OR p.end_date>cal.month_start) GROUP BY c.customer_id,cal.month), l AS (SELECT *,LAG(mrr,1,0) OVER(PARTITION BY customer_id ORDER BY month) prev FROM cm)
SELECT month,SUM(CASE WHEN prev>0 AND mrr=0 THEN 1 ELSE 0 END)*1.0/NULLIF(SUM(CASE WHEN prev>0 THEN 1 ELSE 0 END),0) logo_churn,
 SUM(CASE WHEN prev>0 AND mrr=0 THEN prev ELSE 0 END)*1.0/NULLIF(SUM(prev),0) revenue_churn,
 1-POWER(1-SUM(CASE WHEN prev>0 AND mrr=0 THEN 1 ELSE 0 END)*1.0/NULLIF(SUM(CASE WHEN prev>0 THEN 1 ELSE 0 END),0),12) logo_churn_annualized,
 1-POWER(1-SUM(CASE WHEN prev>0 AND mrr=0 THEN prev ELSE 0 END)*1.0/NULLIF(SUM(prev),0),12) revenue_churn_annualized FROM l GROUP BY month ORDER BY month;
