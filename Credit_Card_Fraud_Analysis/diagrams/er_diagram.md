# Entity-Relationship (ER) Diagram — Credit Card Transaction & Fraud System

## Conceptual & Logical Entity-Relationship Model

The normalized operational-to-analytical schema resolves raw data anomalies (such as rounded `cc_num` float collisions and synthetic `fraud_` merchant prefixes) into clean master entities with enforced primary and foreign key relationships.

```mermaid
erDiagram
    DIM_CARDHOLDER ||--o{ FACT_TRANSACTIONS : "executes"
    DIM_MERCHANT ||--o{ FACT_TRANSACTIONS : "receives"
    DIM_DATE ||--o{ FACT_TRANSACTIONS : "occurs_on"
    DIM_TIME ||--o{ FACT_TRANSACTIONS : "occurs_at"
    FACT_TRANSACTIONS ||--o{ BRIDGE_TRANSACTION_RULE_HITS : "triggers"
    DIM_DETECTION_RULE ||--o{ BRIDGE_TRANSACTION_RULE_HITS : "classifies"

    DIM_CARDHOLDER {
        NUMBER card_id PK "Surrogate Cardholder Key (1..965)"
        NUMBER cc_num_masked_float "Raw rounded card identifier"
        VARCHAR2 first_name "Cardholder first name"
        VARCHAR2 last_name "Cardholder last name"
        CHAR gender "M or F"
        DATE dob "Century-pivot validated birth date"
        VARCHAR2 job "Occupation"
        VARCHAR2 street "Home street address"
        VARCHAR2 city "Home city"
        CHAR state "2-letter US state code"
        NUMBER zip "5-digit postal code"
        NUMBER city_pop "City population"
        NUMBER home_lat "Cardholder latitude"
        NUMBER home_long "Cardholder longitude"
    }

    DIM_MERCHANT {
        NUMBER merchant_id PK "Surrogate Merchant Key (1..693)"
        VARCHAR2 merchant "Raw source merchant identifier"
        VARCHAR2 merchant_name "Cleaned merchant name (prefix stripped)"
        VARCHAR2 category "Merchant category (14 categories)"
        NUMBER merch_lat "Mean merchant latitude"
        NUMBER merch_long "Mean merchant longitude"
    }

    DIM_DATE {
        NUMBER date_key PK "YYYYMMDD integer surrogate key"
        DATE full_date "Calendar date"
        NUMBER year "Calendar year (2019-2020)"
        NUMBER quarter "Quarter (1-4)"
        NUMBER month "Month number (1-12)"
        VARCHAR2 month_name "Full month name"
        VARCHAR2 year_month "YYYY-MM label"
        NUMBER day_of_month "Day (1-31)"
        NUMBER day_of_week "ISO weekday (1=Mon..7=Sun)"
        VARCHAR2 day_name "Weekday name"
        NUMBER is_weekend "1 if Sat/Sun else 0"
    }

    DIM_TIME {
        NUMBER time_key PK "HHMM integer key (0..2359)"
        NUMBER hour_24 "Hour of day (0-23)"
        NUMBER minute_of_hour "Minute (0-59)"
        VARCHAR2 time_hhmm "Formatted HH:MM"
        VARCHAR2 time_band "6 banking time bands"
        NUMBER is_late_night "1 if 22:00-03:59 else 0"
    }

    DIM_DETECTION_RULE {
        NUMBER rule_id PK "Surrogate Rule Key (1..4)"
        VARCHAR2 rule_code UK "R1_HIGH_VALUE, R2_VELOCITY_BURST, etc."
        VARCHAR2 rule_name "Human-readable rule title"
        VARCHAR2 rule_type "Rule-Based or Machine Learning"
        VARCHAR2 severity "Critical, High, or Medium"
        VARCHAR2 rule_description "Business logic summary"
    }

    FACT_TRANSACTIONS {
        NUMBER transaction_id PK "Surrogate Transaction Key"
        VARCHAR2 trans_num UK "Degenerate source transaction hash"
        NUMBER card_id FK "References DIM_CARDHOLDER"
        NUMBER merchant_id FK "References DIM_MERCHANT"
        NUMBER date_key FK "References DIM_DATE"
        NUMBER time_key FK "References DIM_TIME"
        TIMESTAMP trans_timestamp "Reconstructed second-precision timestamp"
        NUMBER epoch_seconds "Unix epoch seconds"
        NUMBER amount "Transaction amount in USD"
        NUMBER distance_km "Haversine home-to-merchant km"
        NUMBER cardholder_age "Age at transaction date"
        NUMBER mins_since_prev_tx "Minutes since prior card tx (midnight-safe)"
        NUMBER mins_to_next_tx "Minutes until next card tx"
        NUMBER tx_count_1h "Sliding 1-hour card tx count"
        NUMBER tx_count_24h "Sliding 24-hour card tx count"
        NUMBER amt_zscore_card "Cardholder amount Z-score"
        NUMBER crosses_midnight_60m "1 if burst crosses 00:00 within 60m"
        NUMBER is_near_duplicate "1 if repeat card+merchant+amount"
        NUMBER rule_high_value "Rule 1 binary flag"
        NUMBER rule_velocity_burst "Rule 2 binary flag"
        NUMBER rule_unusual_time_behavior "Rule 3 binary flag"
        NUMBER is_iforest_outlier "Isolation Forest outlier flag"
        NUMBER anomaly_score "Continuous Isolation Forest score"
        NUMBER rule_hit_count "Count of rules triggered (0-3)"
        NUMBER total_signal_count "Rules + ML signals (0-4)"
        NUMBER is_fraud_flagged "Combined hybrid fraud prediction (0/1)"
        VARCHAR2 risk_tier "Low, Medium, High, Critical"
        VARCHAR2 primary_rule "Highest-priority triggered rule"
        NUMBER is_fraud_actual "Ground-truth fraud label (0/1)"
        VARCHAR2 eval_outcome "TP, FP, FN, or TN"
    }

    BRIDGE_TRANSACTION_RULE_HITS {
        NUMBER transaction_id PK,FK "References FACT_TRANSACTIONS"
        NUMBER rule_id PK,FK "References DIM_DETECTION_RULE"
    }
```

## Cardinality & Integrity Summary

1. **`DIM_CARDHOLDER (1) ---> (0..N) FACT_TRANSACTIONS`**: Enforces per-cardholder spending baselines and velocity partitioning across 965 unique cardholders.
2. **`DIM_MERCHANT (1) ---> (0..N) FACT_TRANSACTIONS`**: Maps 693 merchants across 14 merchant categories.
3. **`DIM_DATE (1) ---> (0..N) FACT_TRANSACTIONS`** & **`DIM_TIME (1) ---> (0..N) FACT_TRANSACTIONS`**: Separates calendar date from intra-day minute granularity (`1,440` time keys) to support Power BI date slicing and midnight-window time-band analysis.
4. **`FACT_TRANSACTIONS (1) <---> (0..N) BRIDGE_TRANSACTION_RULE_HITS (0..N) <---> (1) DIM_DETECTION_RULE`**: Resolves the many-to-many relationship when multiple rules and Isolation Forest flag the same transaction simultaneously.
