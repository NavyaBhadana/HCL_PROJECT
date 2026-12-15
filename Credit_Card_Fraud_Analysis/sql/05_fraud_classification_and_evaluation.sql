-- =============================================================================
-- File: 05_fraud_classification_and_evaluation.sql
-- Purpose: Oracle SQL Rule Classification Engine & Confusion Matrix Evaluation
-- =============================================================================

-- 1. Recompute Rule-Based Classification Directly Inside Oracle SQL & Evaluate
WITH card_cat_baselines AS (
    SELECT
        f.transaction_id,
        f.card_id,
        f.merchant_id,
        f.trans_timestamp,
        f.amount,
        f.is_iforest_outlier,
        f.is_fraud_actual,
        m.category,
        EXTRACT(HOUR FROM f.trans_timestamp) AS tx_hour,
        LAG(f.trans_timestamp) OVER (
            PARTITION BY f.card_id
            ORDER BY f.trans_timestamp, f.transaction_id
        ) AS prev_timestamp,
        COUNT(*) OVER (
            PARTITION BY f.card_id
            ORDER BY f.trans_timestamp
            RANGE BETWEEN INTERVAL '1' HOUR PRECEDING AND CURRENT ROW
        ) AS tx_count_1h,
        AVG(f.amount) OVER (PARTITION BY f.card_id) AS card_avg_amt,
        STDDEV(f.amount) OVER (PARTITION BY f.card_id) AS card_std_amt,
        MEDIAN(f.amount) OVER (PARTITION BY f.card_id) AS card_med_amt,
        PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY f.amount) OVER (PARTITION BY m.category) AS cat_p99_amt
    FROM fact_transactions f
    JOIN dim_merchant m ON f.merchant_id = m.merchant_id
),
rule_scored AS (
    SELECT
        transaction_id,
        is_fraud_actual,
        is_iforest_outlier,
        CASE
            WHEN amount >= 250
             AND (
                 (amount - card_avg_amt) / NULLIF(card_std_amt, 0) >= 3.0
                 OR amount >= 5.0 * GREATEST(card_med_amt, 1)
                 OR amount >= cat_p99_amt
             )
            THEN 1 ELSE 0
        END AS sql_rule_high_value,
        CASE
            WHEN amount >= 100
             AND (
                 (prev_timestamp IS NOT NULL
                  AND (CAST(trans_timestamp AS DATE) - CAST(prev_timestamp AS DATE)) * 1440 <= 10)
                 OR tx_count_1h >= 3
             )
            THEN 1 ELSE 0
        END AS sql_rule_velocity,
        CASE
            WHEN (
                tx_hour IN (22, 23, 0, 1, 2, 3)
                AND category IN ('shopping_net', 'misc_net', 'grocery_pos', 'shopping_pos')
                AND amount >= 250
            ) OR (
                prev_timestamp IS NOT NULL
                AND TRUNC(trans_timestamp) > TRUNC(prev_timestamp)
                AND EXTRACT(HOUR FROM prev_timestamp) >= 22
                AND tx_hour <= 2
                AND (CAST(trans_timestamp AS DATE) - CAST(prev_timestamp AS DATE)) * 1440 <= 60
                AND amount >= 150
            )
            THEN 1 ELSE 0
        END AS sql_rule_unusual_time
    FROM card_cat_baselines
),
combined_flags AS (
    SELECT
        transaction_id,
        is_fraud_actual,
        sql_rule_high_value,
        sql_rule_velocity,
        sql_rule_unusual_time,
        is_iforest_outlier,
        (sql_rule_high_value + sql_rule_velocity + sql_rule_unusual_time) AS rule_hits,
        CASE
            WHEN sql_rule_unusual_time = 1
              OR (sql_rule_high_value + sql_rule_velocity + sql_rule_unusual_time) >= 2
              OR (is_iforest_outlier = 1 AND (sql_rule_high_value + sql_rule_velocity + sql_rule_unusual_time) >= 1)
            THEN 1 ELSE 0
        END AS sql_combined_flag
    FROM rule_scored
)
SELECT
    COUNT(*) AS total_transactions,
    SUM(is_fraud_actual) AS actual_fraud,
    SUM(sql_combined_flag) AS flagged_transactions,
    SUM(CASE WHEN sql_combined_flag = 1 AND is_fraud_actual = 1 THEN 1 ELSE 0 END) AS true_positives,
    SUM(CASE WHEN sql_combined_flag = 1 AND is_fraud_actual = 0 THEN 1 ELSE 0 END) AS false_positives,
    SUM(CASE WHEN sql_combined_flag = 0 AND is_fraud_actual = 1 THEN 1 ELSE 0 END) AS false_negatives,
    SUM(CASE WHEN sql_combined_flag = 0 AND is_fraud_actual = 0 THEN 1 ELSE 0 END) AS true_negatives,
    ROUND(
        SUM(CASE WHEN sql_combined_flag = 1 AND is_fraud_actual = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(sql_combined_flag), 0),
        4
    ) AS precision_score,
    ROUND(
        SUM(CASE WHEN sql_combined_flag = 1 AND is_fraud_actual = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(is_fraud_actual), 0),
        4
    ) AS recall_score,
    ROUND(
        SUM(CASE WHEN sql_combined_flag = 1 AND is_fraud_actual = 0 THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN is_fraud_actual = 0 THEN 1 ELSE 0 END), 0),
        6
    ) AS false_positive_rate
FROM combined_flags;

-- 2. Rule-by-Rule Evaluation Breakdown from Persisted Fact & Bridge Tables
SELECT
    r.rule_code,
    r.rule_name,
    r.rule_type,
    COUNT(b.transaction_id) AS flagged_transactions,
    SUM(CASE WHEN f.is_fraud_actual = 1 THEN 1 ELSE 0 END) AS true_positives,
    SUM(CASE WHEN f.is_fraud_actual = 0 THEN 1 ELSE 0 END) AS false_positives,
    ROUND(
        SUM(CASE WHEN f.is_fraud_actual = 1 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(b.transaction_id), 0) * 100,
        2
    ) AS precision_pct
FROM dim_detection_rule r
LEFT JOIN bridge_transaction_rule_hits b ON r.rule_id = b.rule_id
LEFT JOIN fact_transactions f ON b.transaction_id = f.transaction_id
GROUP BY r.rule_id, r.rule_code, r.rule_name, r.rule_type
ORDER BY r.rule_id;
