-- =============================================================================
-- File: 06_powerbi_views.sql
-- Purpose: Production Oracle Views for Power BI Reporting & DirectQuery
-- =============================================================================

-- 1. Denormalized Analytical Transaction View (Optional single-table Power BI feed)
CREATE OR REPLACE VIEW vw_pbi_fact_transactions AS
SELECT
    f.transaction_id,
    f.trans_num,
    f.trans_timestamp,
    d.full_date AS transaction_date,
    d.year_month,
    d.day_name,
    d.is_weekend,
    t.hour_24,
    t.time_band,
    t.is_late_night,
    c.card_id,
    c.first_name || ' ' || c.last_name AS cardholder_name,
    c.gender,
    c.city AS cardholder_city,
    c.state AS cardholder_state,
    m.merchant_id,
    m.merchant_name,
    m.category,
    f.amount,
    CASE
        WHEN f.amount < 50 THEN 'Small (< $50)'
        WHEN f.amount < 250 THEN 'Medium ($50-$249)'
        WHEN f.amount < 750 THEN 'High ($250-$749)'
        ELSE 'Very High ($750+)'
    END AS amount_band,
    f.distance_km,
    f.mins_since_prev_tx,
    f.tx_count_1h,
    f.tx_count_24h,
    f.crosses_midnight_60m,
    f.is_near_duplicate,
    f.rule_high_value,
    f.rule_velocity_burst,
    f.rule_unusual_time_behavior,
    f.is_iforest_outlier,
    f.anomaly_score,
    f.total_signal_count,
    f.is_fraud_flagged,
    f.risk_tier,
    f.primary_rule,
    f.is_fraud_actual,
    CASE WHEN f.is_fraud_actual = 1 THEN 'Actual Fraud' ELSE 'Legitimate' END AS actual_fraud_status,
    CASE WHEN f.is_fraud_flagged = 1 THEN 'Flagged' ELSE 'Not Flagged' END AS flagged_status,
    f.eval_outcome
FROM fact_transactions f
JOIN dim_date d ON f.date_key = d.date_key
JOIN dim_time t ON f.time_key = t.time_key
JOIN dim_cardholder c ON f.card_id = c.card_id
JOIN dim_merchant m ON f.merchant_id = m.merchant_id;

-- 2. Daily KPI Summary View (Pre-aggregated for fast executive trend visuals)
CREATE OR REPLACE VIEW vw_pbi_daily_fraud_kpis AS
SELECT
    d.full_date AS transaction_date,
    d.year_month,
    COUNT(*) AS total_transactions,
    SUM(f.is_fraud_actual) AS actual_fraud_tx,
    SUM(f.is_fraud_flagged) AS flagged_tx,
    SUM(CASE WHEN f.is_fraud_flagged = 1 AND f.is_fraud_actual = 1 THEN 1 ELSE 0 END) AS true_positives,
    SUM(CASE WHEN f.is_fraud_flagged = 1 AND f.is_fraud_actual = 0 THEN 1 ELSE 0 END) AS false_positives,
    SUM(CASE WHEN f.is_fraud_flagged = 0 AND f.is_fraud_actual = 1 THEN 1 ELSE 0 END) AS false_negatives,
    ROUND(SUM(f.amount), 2) AS total_amount_usd,
    ROUND(SUM(CASE WHEN f.is_fraud_actual = 1 THEN f.amount ELSE 0 END), 2) AS actual_fraud_amount_usd
FROM fact_transactions f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.full_date, d.year_month;

-- 3. Rule-Wise Performance View (Power BI Detection Rule Analysis Page)
CREATE OR REPLACE VIEW vw_pbi_rule_performance AS
SELECT
    r.rule_id,
    r.rule_code,
    r.rule_name,
    r.rule_type,
    r.severity,
    COUNT(b.transaction_id) AS flagged_transactions,
    SUM(CASE WHEN f.is_fraud_actual = 1 THEN 1 ELSE 0 END) AS true_positives,
    SUM(CASE WHEN f.is_fraud_actual = 0 THEN 1 ELSE 0 END) AS false_positives,
    ROUND(
        SUM(CASE WHEN f.is_fraud_actual = 1 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(b.transaction_id), 0),
        4
    ) AS precision_ratio,
    ROUND(
        SUM(CASE WHEN f.is_fraud_actual = 1 THEN 1 ELSE 0 END)
        / NULLIF((SELECT SUM(is_fraud_actual) FROM fact_transactions), 0),
        4
    ) AS recall_ratio,
    ROUND(SUM(f.amount), 2) AS flagged_volume_usd
FROM dim_detection_rule r
LEFT JOIN bridge_transaction_rule_hits b ON r.rule_id = b.rule_id
LEFT JOIN fact_transactions f ON b.transaction_id = f.transaction_id
GROUP BY r.rule_id, r.rule_code, r.rule_name, r.rule_type, r.severity;

-- 4. Hourly & Midnight-Crossing Trend View
CREATE OR REPLACE VIEW vw_pbi_hourly_midnight_pattern AS
SELECT
    t.hour_24,
    t.time_band,
    t.is_late_night,
    COUNT(*) AS total_transactions,
    SUM(f.is_fraud_actual) AS actual_fraud_tx,
    SUM(f.is_fraud_flagged) AS flagged_tx,
    SUM(f.crosses_midnight_60m) AS midnight_crossing_tx,
    ROUND(AVG(f.is_fraud_actual) * 100, 3) AS actual_fraud_rate_pct,
    ROUND(AVG(f.amount), 2) AS avg_amount_usd
FROM fact_transactions f
JOIN dim_time t ON f.time_key = t.time_key
GROUP BY t.hour_24, t.time_band, t.is_late_night;

-- 5. Cardholder Risk Profile View (Drill-down Investigation Target)
CREATE OR REPLACE VIEW vw_pbi_cardholder_risk_summary AS
SELECT
    c.card_id,
    c.first_name || ' ' || c.last_name AS cardholder_name,
    c.city,
    c.state,
    c.job,
    COUNT(*) AS total_tx,
    ROUND(SUM(f.amount), 2) AS total_spend_usd,
    ROUND(AVG(f.amount), 2) AS avg_spend_usd,
    SUM(f.is_fraud_actual) AS actual_fraud_tx,
    SUM(f.is_fraud_flagged) AS flagged_tx,
    MAX(f.anomaly_score) AS max_anomaly_score
FROM dim_cardholder c
JOIN fact_transactions f ON c.card_id = f.card_id
GROUP BY c.card_id, c.first_name, c.last_name, c.city, c.state, c.job;
