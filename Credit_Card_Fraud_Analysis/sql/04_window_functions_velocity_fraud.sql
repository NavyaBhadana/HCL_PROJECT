-- =============================================================================
-- File: 04_window_functions_velocity_fraud.sql
-- Purpose: Oracle Window Functions (LAG, LEAD, COUNT OVER, RANGE INTERVAL)
--          for Velocity & Midnight-Boundary Fraud Detection
-- =============================================================================

-- 1. Cardholder Transaction Sequence with LAG / LEAD & Midnight-Safe Time Gaps
WITH tx_sequence AS (
    SELECT
        f.transaction_id,
        f.card_id,
        f.merchant_id,
        f.trans_timestamp,
        f.amount,
        f.is_fraud_actual,
        LAG(f.trans_timestamp) OVER (
            PARTITION BY f.card_id
            ORDER BY f.trans_timestamp, f.transaction_id
        ) AS prev_timestamp,
        LEAD(f.trans_timestamp) OVER (
            PARTITION BY f.card_id
            ORDER BY f.trans_timestamp, f.transaction_id
        ) AS next_timestamp,
        LAG(f.amount) OVER (
            PARTITION BY f.card_id
            ORDER BY f.trans_timestamp, f.transaction_id
        ) AS prev_amount,
        COUNT(*) OVER (
            PARTITION BY f.card_id
            ORDER BY f.trans_timestamp
            RANGE BETWEEN INTERVAL '1' HOUR PRECEDING AND CURRENT ROW
        ) AS sql_tx_count_1h,
        SUM(f.amount) OVER (
            PARTITION BY f.card_id
            ORDER BY f.trans_timestamp
            RANGE BETWEEN INTERVAL '1' HOUR PRECEDING AND CURRENT ROW
        ) AS sql_spend_1h,
        AVG(f.amount) OVER (PARTITION BY f.card_id) AS card_avg_amount,
        STDDEV(f.amount) OVER (PARTITION BY f.card_id) AS card_stddev_amount
    FROM fact_transactions f
)
SELECT
    transaction_id,
    card_id,
    trans_timestamp,
    prev_timestamp,
    ROUND((CAST(trans_timestamp AS DATE) - CAST(prev_timestamp AS DATE)) * 1440, 2) AS mins_since_prev,
    ROUND((CAST(next_timestamp AS DATE) - CAST(trans_timestamp AS DATE)) * 1440, 2) AS mins_to_next,
    amount,
    prev_amount,
    sql_tx_count_1h,
    ROUND(sql_spend_1h, 2) AS sql_spend_1h,
    ROUND((amount - card_avg_amount) / NULLIF(card_stddev_amount, 0), 2) AS sql_amt_zscore,
    is_fraud_actual
FROM tx_sequence
WHERE prev_timestamp IS NOT NULL
  AND (CAST(trans_timestamp AS DATE) - CAST(prev_timestamp AS DATE)) * 1440 <= 10
  AND amount >= 100
ORDER BY trans_timestamp DESC
FETCH FIRST 100 ROWS ONLY;

-- 2. Midnight Time-Boundary Edge-Case Detection (22:00-23:59 -> 00:00-02:59 within 60 mins)
--    Using continuous TIMESTAMP arithmetic prevents negative intervals or split-date blindness.
WITH midnight_crossings AS (
    SELECT
        f.transaction_id,
        f.card_id,
        f.trans_timestamp,
        LAG(f.trans_timestamp) OVER (
            PARTITION BY f.card_id
            ORDER BY f.trans_timestamp, f.transaction_id
        ) AS prev_timestamp,
        f.amount,
        f.is_fraud_actual,
        f.is_fraud_flagged
    FROM fact_transactions f
)
SELECT
    COUNT(*) AS cross_midnight_60m_pairs,
    SUM(is_fraud_actual) AS actual_fraud_in_crossings,
    SUM(is_fraud_flagged) AS flagged_in_crossings,
    ROUND(AVG(is_fraud_actual) * 100, 2) AS crossing_fraud_rate_pct,
    ROUND(
        SUM(CASE WHEN is_fraud_actual = 1 AND is_fraud_flagged = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(is_fraud_actual), 0) * 100,
        2
    ) AS crossing_recall_pct
FROM midnight_crossings
WHERE prev_timestamp IS NOT NULL
  AND TRUNC(trans_timestamp) > TRUNC(prev_timestamp)
  AND EXTRACT(HOUR FROM prev_timestamp) >= 22
  AND EXTRACT(HOUR FROM trans_timestamp) <= 2
  AND (CAST(trans_timestamp AS DATE) - CAST(prev_timestamp AS DATE)) * 1440 <= 60;

-- 3. Velocity Burst Summary by Sliding 1-Hour Transaction Count Bucket
WITH velocity_windows AS (
    SELECT
        f.transaction_id,
        f.amount,
        f.is_fraud_actual,
        COUNT(*) OVER (
            PARTITION BY f.card_id
            ORDER BY f.trans_timestamp
            RANGE BETWEEN INTERVAL '1' HOUR PRECEDING AND CURRENT ROW
        ) AS tx_in_last_1h
    FROM fact_transactions f
)
SELECT
    CASE
        WHEN tx_in_last_1h = 1 THEN '1 tx / 1h'
        WHEN tx_in_last_1h = 2 THEN '2 txs / 1h'
        WHEN tx_in_last_1h = 3 THEN '3 txs / 1h'
        ELSE '4+ txs / 1h'
    END AS velocity_bucket,
    COUNT(*) AS total_tx,
    SUM(is_fraud_actual) AS actual_fraud_tx,
    ROUND(AVG(is_fraud_actual) * 100, 3) AS fraud_rate_pct,
    ROUND(AVG(amount), 2) AS avg_amount_usd
FROM velocity_windows
GROUP BY
    CASE
        WHEN tx_in_last_1h = 1 THEN '1 tx / 1h'
        WHEN tx_in_last_1h = 2 THEN '2 txs / 1h'
        WHEN tx_in_last_1h = 3 THEN '3 txs / 1h'
        ELSE '4+ txs / 1h'
    END
ORDER BY velocity_bucket;
