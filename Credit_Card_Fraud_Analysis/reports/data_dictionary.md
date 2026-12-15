# Data Dictionary — Credit Card Fraud Star Schema

## 1. Fact Table: `FACT_TRANSACTIONS` (1,048,575 rows)

| Column | Oracle Type | Description | Source / Derivation |
|---|---|---|---|
| `transaction_id` | `NUMBER(12)` | Surrogate Primary Key (`1..1,048,575`) | Generated chronologically per card |
| `trans_num` | `VARCHAR2(64)` | Unique source transaction hash (Degenerate Key) | Raw `trans_num` |
| `card_id` | `NUMBER(10)` | Foreign Key -> `DIM_CARDHOLDER.card_id` | Surrogate from `(cc_num, first, last, dob, zip)` |
| `merchant_id` | `NUMBER(10)` | Foreign Key -> `DIM_MERCHANT.merchant_id` | Surrogate from `merchant` |
| `date_key` | `NUMBER(8)` | Foreign Key -> `DIM_DATE.date_key` (`YYYYMMDD`) | Derived from `trans_timestamp` |
| `time_key` | `NUMBER(4)` | Foreign Key -> `DIM_TIME.time_key` (`HHMM`) | Derived from `trans_timestamp` |
| `trans_timestamp` | `TIMESTAMP(0)` | Reconstructed second-precision timestamp | `trans_date_trans_time + (unix_time % 60)s` |
| `epoch_seconds` | `NUMBER(14)` | Continuous Unix epoch seconds | `trans_timestamp - 1970-01-01` |
| `amount` | `NUMBER(12,2)` | Transaction value in USD (`$1.00`–`$28,948.90`) | Raw `amt` |
| `distance_km` | `NUMBER(10,3)` | Haversine distance (km) from cardholder home to merchant | Derived from `(lat, long, merch_lat, merch_long)` |
| `cardholder_age` | `NUMBER(5,1)` | Cardholder age (years) on transaction date | `(trans_timestamp - dob_date) / 365.25` |
| `mins_since_prev_tx` | `NUMBER(12,2)` | Minutes elapsed since prior transaction on same card | Continuous timestamp diff (`NULL` on first tx) |
| `mins_to_next_tx` | `NUMBER(12,2)` | Minutes until next transaction on same card | Continuous timestamp diff (`NULL` on last tx) |
| `tx_count_1h` | `NUMBER(6)` | Trailing 1-hour transaction count for `card_id` | Midnight-safe sliding 3,600s window |
| `tx_count_24h` | `NUMBER(6)` | Trailing 24-hour transaction count for `card_id` | Midnight-safe sliding 86,400s window |
| `amt_zscore_card` | `NUMBER(10,4)` | Standardized amount relative to cardholder mean/std | `(amount - card_avg) / card_std` |
| `crosses_midnight_60m` | `NUMBER(1)` | `1` if `prev_tx` >= 22:00 Day D & `curr_tx` <= 02:59 Day D+1 within 60m | Midnight boundary edge-case indicator |
| `is_near_duplicate` | `NUMBER(1)` | `1` if `(card_id, merchant_id, amount)` repeats in dataset | Repeat-pattern flag (312 rows) |
| `rule_high_value` | `NUMBER(1)` | Rule 1 flag (`R1_HIGH_VALUE`) | High-value card/category outlier |
| `rule_velocity_burst` | `NUMBER(1)` | Rule 2 flag (`R2_VELOCITY_BURST`) | Short-interval burst (`<=10m` or `>=3 tx/1h`) |
| `rule_unusual_time_behavior` | `NUMBER(1)` | Rule 3 flag (`R3_UNUSUAL_TIME_BEHAVIOR`) | Late-night high-risk / cross-midnight burst |
| `is_iforest_outlier` | `NUMBER(1)` | Isolation Forest outlier prediction (`1` = anomaly) | `contamination = 0.008` |
| `anomaly_score` | `NUMBER(10,6)` | Negated Isolation Forest decision score | Higher = stronger statistical anomaly |
| `rule_hit_count` | `NUMBER(2)` | Sum of triggered rules (`0..3`) | `rule_high_value + rule_velocity + rule_unusual` |
| `total_signal_count` | `NUMBER(2)` | Sum of rules + Isolation Forest (`0..4`) | `rule_hit_count + is_iforest_outlier` |
| `is_fraud_flagged` | `NUMBER(1)` | Combined hybrid fraud flag (`0` / `1`) | `R3 == 1` or `rule_hit_count >= 2` or `(ML == 1 & rule >= 1)` |
| `risk_tier` | `VARCHAR2(20)` | Analyst triage tier (`Low`, `Medium`, `High`, `Critical`) | Derived from `total_signal_count` & `is_fraud_flagged` |
| `primary_rule` | `VARCHAR2(40)` | Highest-priority triggered detector code | Priority: `R3 > R1 > R2 > ML > NONE` |
| `is_fraud_actual` | `NUMBER(1)` | Ground-truth fraud label (`0` = Legit, `1` = Fraud) | Preserved from raw `is_fraud` |
| `eval_outcome` | `VARCHAR2(20)` | Confusion matrix class (`True Positive`, `False Positive`, `False Negative`, `True Negative`) | Comparison of `is_fraud_flagged` vs `is_fraud_actual` |

---

## 2. Dimension & Bridge Tables

- **`DIM_CARDHOLDER` (965 rows):** `card_id (PK)`, `cc_num_masked_float`, `first_name`, `last_name`, `gender`, `dob`, `job`, `street`, `city`, `state`, `zip`, `city_pop`, `home_lat`, `home_long`.
- **`DIM_MERCHANT` (693 rows):** `merchant_id (PK)`, `merchant (UK)`, `merchant_name`, `category` (14 values), `merch_lat`, `merch_long`.
- **`DIM_DATE` (435 rows):** `date_key (PK)`, `full_date (UK)`, `year`, `quarter`, `month`, `month_name`, `year_month`, `day_of_month`, `day_of_week`, `day_name`, `is_weekend`.
- **`DIM_TIME` (1,440 rows):** `time_key (PK)`, `hour_24`, `minute_of_hour`, `time_hhmm`, `time_band`, `is_late_night`.
- **`DIM_DETECTION_RULE` (4 rows):** `rule_id (PK)`, `rule_code (UK)`, `rule_name`, `rule_type`, `severity`, `rule_description`.
- **`BRIDGE_TRANSACTION_RULE_HITS`:** `transaction_id (PK, FK)`, `rule_id (PK, FK)`.
