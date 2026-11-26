-- Warehouse calendar and interval definitions. A churn end_date is the first inactive month (exclusive).
CREATE TABLE IF NOT EXISTS calendar(month TEXT PRIMARY KEY, month_start TEXT NOT NULL, month_index INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS idx_period_customer_dates ON subscription_periods(customer_id, start_date, end_date);
CREATE INDEX IF NOT EXISTS idx_customers_signup ON customers(signup_date);
CREATE INDEX IF NOT EXISTS idx_usage_customer_month ON monthly_usage(customer_id, month);
