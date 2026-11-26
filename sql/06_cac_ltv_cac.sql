-- CAC by acquisition channel/month is marketing spend divided by new customer signups.
SELECT s.month,s.channel,s.spend,COUNT(c.customer_id) new_customers,s.spend*1.0/NULLIF(COUNT(c.customer_id),0) cac
FROM marketing_spend s LEFT JOIN customers c ON substr(c.signup_date,1,7)=s.month AND c.acquisition_channel=s.channel GROUP BY s.month,s.channel,s.spend ORDER BY s.month,s.channel;
