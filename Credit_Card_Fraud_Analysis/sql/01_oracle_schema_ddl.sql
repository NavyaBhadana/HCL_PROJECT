-- =============================================================================
-- File: 01_oracle_schema_ddl.sql
-- Purpose: Oracle Database DDL for Credit Card Fraud Star Schema
-- Compatibility: Oracle Database 19c / 21c / 23ai
-- =============================================================================

-- Clean teardown (ignore ORA-00942 if tables do not yet exist)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE bridge_transaction_rule_hits CASCADE CONSTRAINTS PURGE';
EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE fact_transactions CASCADE CONSTRAINTS PURGE';
EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE dim_detection_rule CASCADE CONSTRAINTS PURGE';
EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE dim_time CASCADE CONSTRAINTS PURGE';
EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE dim_date CASCADE CONSTRAINTS PURGE';
EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE dim_merchant CASCADE CONSTRAINTS PURGE';
EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE dim_cardholder CASCADE CONSTRAINTS PURGE';
EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

-- -----------------------------------------------------------------------------
-- 1. Dimension: Cardholder
-- -----------------------------------------------------------------------------
CREATE TABLE dim_cardholder (
    card_id              NUMBER(10)      NOT NULL,
    cc_num_masked_float  NUMBER(22, 2)   NOT NULL,
    first_name           VARCHAR2(80)    NOT NULL,
    last_name            VARCHAR2(80)    NOT NULL,
    gender               CHAR(1)         NOT NULL,
    dob                  DATE            NOT NULL,
    job                  VARCHAR2(150),
    street               VARCHAR2(200),
    city                 VARCHAR2(100),
    state                CHAR(2),
    zip                  VARCHAR2(10),
    city_pop             NUMBER(12),
    home_lat             NUMBER(10, 6),
    home_long            NUMBER(10, 6),
    CONSTRAINT pk_dim_cardholder PRIMARY KEY (card_id),
    CONSTRAINT chk_cardholder_gender CHECK (gender IN ('M', 'F'))
);

-- -----------------------------------------------------------------------------
-- 2. Dimension: Merchant
-- -----------------------------------------------------------------------------
CREATE TABLE dim_merchant (
    merchant_id          NUMBER(10)      NOT NULL,
    merchant             VARCHAR2(200)   NOT NULL,
    merchant_name        VARCHAR2(200)   NOT NULL,
    category             VARCHAR2(60)    NOT NULL,
    merch_lat            NUMBER(10, 6),
    merch_long           NUMBER(10, 6),
    CONSTRAINT pk_dim_merchant PRIMARY KEY (merchant_id),
    CONSTRAINT uq_dim_merchant_raw UNIQUE (merchant)
);

-- -----------------------------------------------------------------------------
-- 3. Dimension: Calendar Date
-- -----------------------------------------------------------------------------
CREATE TABLE dim_date (
    date_key             NUMBER(8)       NOT NULL,
    full_date            DATE            NOT NULL,
    year                 NUMBER(4)       NOT NULL,
    quarter              NUMBER(1)       NOT NULL,
    month                NUMBER(2)       NOT NULL,
    month_name           VARCHAR2(20)    NOT NULL,
    year_month           CHAR(7)         NOT NULL,
    day_of_month         NUMBER(2)       NOT NULL,
    day_of_week          NUMBER(1)       NOT NULL,
    day_name             VARCHAR2(15)    NOT NULL,
    is_weekend           NUMBER(1)       NOT NULL,
    CONSTRAINT pk_dim_date PRIMARY KEY (date_key),
    CONSTRAINT uq_dim_date_full UNIQUE (full_date),
    CONSTRAINT chk_dim_date_weekend CHECK (is_weekend IN (0, 1))
);

-- -----------------------------------------------------------------------------
-- 4. Dimension: Intra-Day Time (Minute Grain: 0000 to 2359)
-- -----------------------------------------------------------------------------
CREATE TABLE dim_time (
    time_key             NUMBER(4)       NOT NULL,
    hour_24              NUMBER(2)       NOT NULL,
    minute_of_hour       NUMBER(2)       NOT NULL,
    time_hhmm            CHAR(5)         NOT NULL,
    time_band            VARCHAR2(30)    NOT NULL,
    is_late_night        NUMBER(1)       NOT NULL,
    CONSTRAINT pk_dim_time PRIMARY KEY (time_key),
    CONSTRAINT chk_dim_time_hour CHECK (hour_24 BETWEEN 0 AND 23),
    CONSTRAINT chk_dim_time_min CHECK (minute_of_hour BETWEEN 0 AND 59),
    CONSTRAINT chk_dim_time_night CHECK (is_late_night IN (0, 1))
);

-- -----------------------------------------------------------------------------
-- 5. Dimension: Fraud Detection Rules & Models
-- -----------------------------------------------------------------------------
CREATE TABLE dim_detection_rule (
    rule_id              NUMBER(5)       NOT NULL,
    rule_code            VARCHAR2(40)    NOT NULL,
    rule_name            VARCHAR2(100)   NOT NULL,
    rule_type            VARCHAR2(30)    NOT NULL,
    severity             VARCHAR2(20)    NOT NULL,
    rule_description     VARCHAR2(500),
    CONSTRAINT pk_dim_detection_rule PRIMARY KEY (rule_id),
    CONSTRAINT uq_dim_rule_code UNIQUE (rule_code)
);

-- -----------------------------------------------------------------------------
-- 6. Fact: Credit Card Transactions
-- -----------------------------------------------------------------------------
CREATE TABLE fact_transactions (
    transaction_id              NUMBER(12)      NOT NULL,
    trans_num                   VARCHAR2(64)    NOT NULL,
    card_id                     NUMBER(10)      NOT NULL,
    merchant_id                 NUMBER(10)      NOT NULL,
    date_key                    NUMBER(8)       NOT NULL,
    time_key                    NUMBER(4)       NOT NULL,
    trans_timestamp             TIMESTAMP(0)    NOT NULL,
    epoch_seconds               NUMBER(14)      NOT NULL,
    amount                      NUMBER(12, 2)   NOT NULL,
    distance_km                 NUMBER(10, 3),
    cardholder_age              NUMBER(5, 1),
    mins_since_prev_tx          NUMBER(12, 2),
    mins_to_next_tx             NUMBER(12, 2),
    tx_count_1h                 NUMBER(6)       NOT NULL,
    tx_count_24h                NUMBER(6)       NOT NULL,
    amt_zscore_card             NUMBER(10, 4),
    crosses_midnight_60m        NUMBER(1)       NOT NULL,
    is_near_duplicate           NUMBER(1)       NOT NULL,
    rule_high_value             NUMBER(1)       NOT NULL,
    rule_velocity_burst         NUMBER(1)       NOT NULL,
    rule_unusual_time_behavior  NUMBER(1)       NOT NULL,
    is_iforest_outlier          NUMBER(1)       NOT NULL,
    anomaly_score               NUMBER(10, 6),
    rule_hit_count              NUMBER(2)       NOT NULL,
    total_signal_count          NUMBER(2)       NOT NULL,
    is_fraud_flagged            NUMBER(1)       NOT NULL,
    risk_tier                   VARCHAR2(20)    NOT NULL,
    primary_rule                VARCHAR2(40)    NOT NULL,
    is_fraud_actual             NUMBER(1)       NOT NULL,
    eval_outcome                VARCHAR2(20)    NOT NULL,
    CONSTRAINT pk_fact_transactions PRIMARY KEY (transaction_id),
    CONSTRAINT uq_fact_trans_num UNIQUE (trans_num),
    CONSTRAINT fk_fact_cardholder FOREIGN KEY (card_id) REFERENCES dim_cardholder (card_id),
    CONSTRAINT fk_fact_merchant FOREIGN KEY (merchant_id) REFERENCES dim_merchant (merchant_id),
    CONSTRAINT fk_fact_date FOREIGN KEY (date_key) REFERENCES dim_date (date_key),
    CONSTRAINT fk_fact_time FOREIGN KEY (time_key) REFERENCES dim_time (time_key),
    CONSTRAINT chk_fact_amount CHECK (amount > 0),
    CONSTRAINT chk_fact_fraud_actual CHECK (is_fraud_actual IN (0, 1)),
    CONSTRAINT chk_fact_fraud_flagged CHECK (is_fraud_flagged IN (0, 1))
);

-- -----------------------------------------------------------------------------
-- 7. Bridge: Many-to-Many Transaction to Detection Rule Hits
-- -----------------------------------------------------------------------------
CREATE TABLE bridge_transaction_rule_hits (
    transaction_id       NUMBER(12)      NOT NULL,
    rule_id              NUMBER(5)       NOT NULL,
    CONSTRAINT pk_bridge_tx_rule PRIMARY KEY (transaction_id, rule_id),
    CONSTRAINT fk_bridge_tx FOREIGN KEY (transaction_id) REFERENCES fact_transactions (transaction_id),
    CONSTRAINT fk_bridge_rule FOREIGN KEY (rule_id) REFERENCES dim_detection_rule (rule_id)
);

-- Performance indexes for window partitioning, Power BI slicers, and joins
CREATE INDEX idx_fact_card_ts ON fact_transactions (card_id, trans_timestamp);
CREATE INDEX idx_fact_date_time ON fact_transactions (date_key, time_key);
CREATE INDEX idx_fact_merchant ON fact_transactions (merchant_id);
CREATE INDEX idx_fact_fraud_flags ON fact_transactions (is_fraud_actual, is_fraud_flagged);
CREATE INDEX idx_bridge_rule ON bridge_transaction_rule_hits (rule_id);
