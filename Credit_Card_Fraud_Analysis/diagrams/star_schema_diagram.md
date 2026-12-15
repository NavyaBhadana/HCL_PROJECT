# Star Schema Diagram — Fraud Analytics Data Warehouse

## Dimensional Modeling Design

- **Fact Table Grain:** One row per credit card transaction (`transaction_id`, 1,048,575 rows).
- **Conformed Dimensions:** `DIM_CARDHOLDER`, `DIM_MERCHANT`, `DIM_DATE`, `DIM_TIME`.
- **Multi-Valued Rule Bridge:** `BRIDGE_TRANSACTION_RULE_HITS` connects `FACT_TRANSACTIONS` to `DIM_DETECTION_RULE` so BI slicers accurately filter by individual detection rules without double-counting fact transaction totals.

```mermaid
flowchart TB
    DC["<b>DIM_CARDHOLDER</b><br/>PK: card_id<br/>cc_num_masked_float, first_name, last_name,<br/>gender, dob, job, city, state, zip, city_pop,<br/>home_lat, home_long"]
    DM["<b>DIM_MERCHANT</b><br/>PK: merchant_id<br/>merchant, merchant_name, category,<br/>merch_lat, merch_long"]
    DD["<b>DIM_DATE</b><br/>PK: date_key (YYYYMMDD)<br/>full_date, year, quarter, month, month_name,<br/>year_month, day_of_week, day_name, is_weekend"]
    DT["<b>DIM_TIME</b><br/>PK: time_key (HHMM)<br/>hour_24, minute_of_hour, time_hhmm,<br/>time_band, is_late_night"]

    FT["<b>FACT_TRANSACTIONS</b><br/>PK: transaction_id | UK: trans_num<br/>FK: card_id, merchant_id, date_key, time_key<br/>-------------------------------------------<br/>Measures: amount, distance_km, mins_since_prev_tx,<br/>tx_count_1h, tx_count_24h, amt_zscore_card, anomaly_score<br/>Flags: rule_high_value, rule_velocity_burst,<br/>rule_unusual_time_behavior, is_iforest_outlier,<br/>crosses_midnight_60m, is_near_duplicate,<br/>is_fraud_flagged, is_fraud_actual, eval_outcome"]

    BR["<b>BRIDGE_TRANSACTION_RULE_HITS</b><br/>PK/FK: transaction_id<br/>PK/FK: rule_id"]
    DR["<b>DIM_DETECTION_RULE</b><br/>PK: rule_id | UK: rule_code<br/>rule_name, rule_type, severity,<br/>rule_description"]

    DC -->|"1 : N"| FT
    DM -->|"1 : N"| FT
    DD -->|"1 : N"| FT
    DT -->|"1 : N"| FT
    FT -->|"1 : N"| BR
    DR -->|"1 : N"| BR

    style FT fill:#1E3A8A,color:#FFFFFF,stroke:#0F172A,stroke-width:2px
    style DC fill:#DBEAFE,color:#1E293B,stroke:#2563EB
    style DM fill:#DBEAFE,color:#1E293B,stroke:#2563EB
    style DD fill:#DBEAFE,color:#1E293B,stroke:#2563EB
    style DT fill:#DBEAFE,color:#1E293B,stroke:#2563EB
    style BR fill:#FEF3C7,color:#1E293B,stroke:#D97706
    style DR fill:#FDE68A,color:#1E293B,stroke:#D97706
```
