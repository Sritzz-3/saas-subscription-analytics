-- Latest-month MRR is grouped by current segment. NRR and logo churn group the prior-month opening cohort by its prior segment.
WITH cm AS (
 SELECT c.customer_id,cal.month,COALESCE(SUM(p.mrr),0) mrr,MAX(p.plan) plan,MAX(p.billing_cycle) billing_cycle,c.acquisition_channel,c.company_size
 FROM customers c JOIN calendar cal ON cal.month_start>=substr(c.signup_date,1,7)||'-01'
 LEFT JOIN subscription_periods p ON p.customer_id=c.customer_id AND p.start_date<=cal.month_start AND (p.end_date IS NULL OR p.end_date>cal.month_start)
 GROUP BY c.customer_id,cal.month
), lagged AS (
 SELECT *,LAG(mrr,1,0) OVER(PARTITION BY customer_id ORDER BY month) prev_mrr,
 LAG(plan) OVER(PARTITION BY customer_id ORDER BY month) prev_plan,
 LAG(billing_cycle) OVER(PARTITION BY customer_id ORDER BY month) prev_billing_cycle,
 LAG(acquisition_channel) OVER(PARTITION BY customer_id ORDER BY month) prev_channel,
 LAG(company_size) OVER(PARTITION BY customer_id ORDER BY month) prev_company_size FROM cm
), latest AS (SELECT MAX(month) month FROM calendar),
 current_segments AS (
 SELECT month,'plan' segment_type,plan segment,SUM(mrr) mrr,SUM(CASE WHEN mrr>0 THEN 1 ELSE 0 END) active_customers FROM lagged WHERE month=(SELECT month FROM latest) AND plan IS NOT NULL GROUP BY month,plan
 UNION ALL SELECT month,'channel',acquisition_channel,SUM(mrr),SUM(CASE WHEN mrr>0 THEN 1 ELSE 0 END) FROM lagged WHERE month=(SELECT month FROM latest) GROUP BY month,acquisition_channel
 UNION ALL SELECT month,'company_size',company_size,SUM(mrr),SUM(CASE WHEN mrr>0 THEN 1 ELSE 0 END) FROM lagged WHERE month=(SELECT month FROM latest) GROUP BY month,company_size
 UNION ALL SELECT month,'billing_cycle',billing_cycle,SUM(mrr),SUM(CASE WHEN mrr>0 THEN 1 ELSE 0 END) FROM lagged WHERE month=(SELECT month FROM latest) AND billing_cycle IS NOT NULL GROUP BY month,billing_cycle
), prior_rows AS (
 SELECT month,'plan' segment_type,prev_plan segment,customer_id,prev_mrr,mrr FROM lagged WHERE month=(SELECT month FROM latest) AND prev_plan IS NOT NULL
 UNION ALL SELECT month,'channel',prev_channel,customer_id,prev_mrr,mrr FROM lagged WHERE month=(SELECT month FROM latest) AND prev_channel IS NOT NULL
 UNION ALL SELECT month,'company_size',prev_company_size,customer_id,prev_mrr,mrr FROM lagged WHERE month=(SELECT month FROM latest) AND prev_company_size IS NOT NULL
 UNION ALL SELECT month,'billing_cycle',prev_billing_cycle,customer_id,prev_mrr,mrr FROM lagged WHERE month=(SELECT month FROM latest) AND prev_billing_cycle IS NOT NULL
), prior_segments AS (
 SELECT segment_type,segment,SUM(prev_mrr) opening_mrr,
 SUM(CASE WHEN prev_mrr>0 THEN mrr ELSE 0 END) retained_mrr,
 SUM(CASE WHEN prev_mrr>0 AND mrr=0 THEN 1 ELSE 0 END) churned_logos,
 SUM(CASE WHEN prev_mrr>0 THEN 1 ELSE 0 END) opening_logos
 FROM prior_rows GROUP BY segment_type,segment
), keys AS (
 SELECT segment_type,segment FROM current_segments UNION SELECT segment_type,segment FROM prior_segments
)
SELECT k.segment_type,k.segment,COALESCE(c.mrr,0) mrr,COALESCE(c.active_customers,0) active_customers,
 p.retained_mrr*1.0/NULLIF(p.opening_mrr,0) nrr_monthly,
 p.churned_logos*1.0/NULLIF(p.opening_logos,0) logo_churn
FROM keys k LEFT JOIN current_segments c USING(segment_type,segment) LEFT JOIN prior_segments p USING(segment_type,segment)
ORDER BY k.segment_type,k.segment;
