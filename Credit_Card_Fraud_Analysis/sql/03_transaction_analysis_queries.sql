-- =============================================================================
-- File: 03_transaction_analysis_queries.sql
-- Purpose: Core Exploratory & Pattern Analysis Queries (Oracle SQL)
-- =============================================================================

-- 1. Portfolio Summary & Class Imbalance Check
SELECT
    COUNT(*) AS total_transactions,
    SUM(is_fraud_actual) AS total_actual_fraud,
    COUNT(*) - SUM(is_fraud_actual) AS total_legitimate,
    ROUND(AVG(is_fraud_actual) * 100, 4) AS fraud_rate_pct,
    ROUND(SUM(amount), 2) AS total_spend_usd,
    ROUND(SUM(CASE WHEN is_fraud_actual = 1 THEN amount ELSE 0 END), 2) AS fraud_exposure_usd,
    ROUND(AVG(CASE WHEN is_fraud_actual = 1 THEN amount END), 2) AS avg_fraud_amount,
    ROUND(AVG(CASE WHEN is_fraud_actual = 0 THEN amount END), 2) AS avg_legit_amount
FROM fact_transactions;

-- 2. Monthly Fraud Trend & Flagged Comparison
SELECT
    d.year_month,
    COUNT(*) AS total_tx,
    SUM(f.is_fraud_actual) AS actual_fraud_tx,
    SUM(f.is_fraud_flagged) AS flagged_tx,
    ROUND(AVG(f.is_fraud_actual) * 100, 3) AS actual_fraud_pct,
    ROUND(SUM(CASE WHEN f.is_fraud_actual = 1 THEN f.amount ELSE 0 END), 2) AS fraud_amount_usd
FROM fact_transactions f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.year_month
ORDER BY d.year_month;

-- 3. Hourly Fraud Distribution (Highlighting Late-Night & Post-Midnight Spike)
SELECT
    t.hour_24,
    t.time_band,
    COUNT(*) AS total_tx,
    SUM(f.is_fraud_actual) AS actual_fraud_tx,
    ROUND(AVG(f.is_fraud_actual) * 100, 3) AS fraud_rate_pct,
    ROUND(AVG(CASE WHEN f.is_fraud_actual = 1 THEN f.amount END), 2) AS avg_fraud_amt
FROM fact_transactions f
JOIN dim_time t ON f.time_key = t.time_key
GROUP BY t.hour_24, t.time_band
ORDER BY t.hour_24;

-- 4. Merchant Category Risk Ranking Using DENSE_RANK()
SELECT
    m.category,
    COUNT(*) AS total_tx,
    SUM(f.is_fraud_actual) AS fraud_tx,
    ROUND(AVG(f.is_fraud_actual) * 100, 3) AS fraud_rate_pct,
    ROUND(SUM(CASE WHEN f.is_fraud_actual = 1 THEN f.amount ELSE 0 END), 2) AS fraud_loss_usd,
    DENSE_RANK() OVER (ORDER BY AVG(f.is_fraud_actual) DESC) AS risk_rank
FROM fact_transactions f
JOIN dim_merchant m ON f.merchant_id = m.merchant_id
GROUP BY m.category
ORDER BY risk_rank;

-- 5. Top 15 High-Risk Merchants (Minimum 500 Transactions)
SELECT *
FROM (
    SELECT
        m.merchant_id,
        m.merchant_name,
        m.category,
        COUNT(*) AS total_tx,
        SUM(f.is_fraud_actual) AS fraud_tx,
        ROUND(AVG(f.is_fraud_actual) * 100, 2) AS fraud_rate_pct
    FROM fact_transactions f
    JOIN dim_merchant m ON f.merchant_id = m.merchant_id
    GROUP BY m.merchant_id, m.merchant_name, m.category
    HAVING COUNT(*) >= 500
    ORDER BY fraud_rate_pct DESC, fraud_tx DESC
)
WHERE ROWNUM <= 15;

-- 6. State-Level Geographic Fraud Exposure
SELECT
    c.state,
    COUNT(DISTINCT c.card_id) AS active_cards,
    COUNT(*) AS total_tx,
    SUM(f.is_fraud_actual) AS actual_fraud_tx,
    ROUND(AVG(f.is_fraud_actual) * 100, 3) AS fraud_rate_pct,
    ROUND(AVG(f.distance_km), 2) AS avg_home_to_merch_km
FROM fact_transactions f
JOIN dim_cardholder c ON f.card_id = c.card_id
GROUP BY c.state
ORDER BY actual_fraud_tx DESC;

-- 7. Near-Duplicate Transaction Audit (Repeat Card + Merchant + Exact Amount)
SELECT
    is_near_duplicate,
    COUNT(*) AS tx_count,
    SUM(is_fraud_actual) AS actual_fraud_tx,
    ROUND(AVG(is_fraud_actual) * 100, 4) AS fraud_rate_pct
FROM fact_transactions
GROUP BY is_near_duplicate;
