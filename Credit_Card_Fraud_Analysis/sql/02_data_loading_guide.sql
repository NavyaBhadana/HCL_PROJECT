-- =============================================================================
-- File: 02_data_loading_guide.sql
-- Purpose: Oracle Data Loading Instructions (SQL*Loader, External Tables, GUI)
-- =============================================================================
-- Load order MUST respect Foreign Key dependencies:
--   1. dim_cardholder.csv
--   2. dim_merchant.csv
--   3. dim_date.csv
--   4. dim_time.csv
--   5. dim_detection_rule.csv
--   6. fact_transactions.csv
--   7. bridge_transaction_rule_hits.csv
-- =============================================================================

-- -----------------------------------------------------------------------------
-- OPTION A: Oracle SQL*Loader Control File (.ctl) Templates
-- Run from OS shell after creating schema via 01_oracle_schema_ddl.sql:
--   sqlldr userid=fraud_user/password@ORCLPDB1 control=dim_cardholder.ctl direct=true
-- -----------------------------------------------------------------------------

/*
-- [1] dim_cardholder.ctl
OPTIONS (SKIP=1, DIRECT=TRUE)
LOAD DATA
INFILE 'dataset/processed/dim_cardholder.csv'
INTO TABLE dim_cardholder
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    card_id, cc_num_masked_float, first_name, last_name, gender,
    dob DATE "YYYY-MM-DD",
    job, street, city, state, zip, city_pop, home_lat, home_long
)

-- [2] dim_merchant.ctl
OPTIONS (SKIP=1, DIRECT=TRUE)
LOAD DATA
INFILE 'dataset/processed/dim_merchant.csv'
INTO TABLE dim_merchant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    merchant_id, merchant, merchant_name, category, merch_lat, merch_long
)

-- [3] dim_date.ctl
OPTIONS (SKIP=1, DIRECT=TRUE)
LOAD DATA
INFILE 'dataset/processed/dim_date.csv'
INTO TABLE dim_date
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    date_key, full_date DATE "YYYY-MM-DD",
    year, quarter, month, month_name, year_month,
    day_of_month, day_of_week, day_name, is_weekend
)

-- [4] dim_time.ctl
OPTIONS (SKIP=1, DIRECT=TRUE)
LOAD DATA
INFILE 'dataset/processed/dim_time.csv'
INTO TABLE dim_time
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    time_key, hour_24, minute_of_hour, time_hhmm, time_band, is_late_night
)

-- [5] dim_detection_rule.ctl
OPTIONS (SKIP=1, DIRECT=TRUE)
LOAD DATA
INFILE 'dataset/processed/dim_detection_rule.csv'
INTO TABLE dim_detection_rule
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    rule_id, rule_code, rule_name, rule_type, severity, rule_description
)

-- [6] fact_transactions.ctl
OPTIONS (SKIP=1, DIRECT=TRUE)
LOAD DATA
INFILE 'dataset/processed/fact_transactions.csv'
INTO TABLE fact_transactions
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    transaction_id, trans_num, card_id, merchant_id, date_key, time_key,
    trans_timestamp TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
    epoch_seconds, amount, distance_km, cardholder_age,
    mins_since_prev_tx, mins_to_next_tx, tx_count_1h, tx_count_24h,
    amt_zscore_card, crosses_midnight_60m, is_near_duplicate,
    rule_high_value, rule_velocity_burst, rule_unusual_time_behavior,
    is_iforest_outlier, anomaly_score, rule_hit_count, total_signal_count,
    is_fraud_flagged, risk_tier, primary_rule, is_fraud_actual, eval_outcome
)

-- [7] bridge_transaction_rule_hits.ctl
OPTIONS (SKIP=1, DIRECT=TRUE)
LOAD DATA
INFILE 'dataset/processed/bridge_transaction_rule_hits.csv'
INTO TABLE bridge_transaction_rule_hits
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
(
    transaction_id, rule_id
)
*/

-- -----------------------------------------------------------------------------
-- OPTION B: Oracle External Table Directory Setup (DBA Privilege Required)
-- -----------------------------------------------------------------------------
-- CREATE OR REPLACE DIRECTORY fraud_data_dir AS '/opt/oracle/fraud_data/processed';
-- GRANT READ, WRITE ON DIRECTORY fraud_data_dir TO fraud_user;

-- -----------------------------------------------------------------------------
-- Post-Load Verification Queries (Run immediately after loading)
-- -----------------------------------------------------------------------------
SELECT 'dim_cardholder' AS table_name, COUNT(*) AS row_count FROM dim_cardholder
UNION ALL
SELECT 'dim_merchant', COUNT(*) FROM dim_merchant
UNION ALL
SELECT 'dim_date', COUNT(*) FROM dim_date
UNION ALL
SELECT 'dim_time', COUNT(*) FROM dim_time
UNION ALL
SELECT 'dim_detection_rule', COUNT(*) FROM dim_detection_rule
UNION ALL
SELECT 'fact_transactions', COUNT(*) FROM fact_transactions
UNION ALL
SELECT 'bridge_transaction_rule_hits', COUNT(*) FROM bridge_transaction_rule_hits;
