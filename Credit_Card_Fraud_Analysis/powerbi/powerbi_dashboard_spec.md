# Power BI Dashboard Architecture & Implementation Guide

## 1. Data Source Integration

Power BI Desktop can connect to **either** the Oracle Database views (`sql/06_powerbi_views.sql`) **or** the generated Star Schema CSV exports in `dataset/processed/`:

| Power BI Table | Source File / Oracle Object | Role in Model |
|---|---|---|
| `fact_transactions` | `dataset/processed/fact_transactions.csv` or `FACT_TRANSACTIONS` | Core Transaction Fact (1,048,575 rows) |
| `dim_cardholder` | `dataset/processed/dim_cardholder.csv` or `DIM_CARDHOLDER` | Cardholder Geography & Demographics (965 rows) |
| `dim_merchant` | `dataset/processed/dim_merchant.csv` or `DIM_MERCHANT` | Merchant & Category Hierarchy (693 rows) |
| `dim_date` | `dataset/processed/dim_date.csv` or `DIM_DATE` | Calendar Date Table (Marked as Date Table) |
| `dim_time` | `dataset/processed/dim_time.csv` or `DIM_TIME` | 1,440 Minute Time-of-Day Table |
| `dim_detection_rule` | `dataset/processed/dim_detection_rule.csv` or `DIM_DETECTION_RULE` | 4 Rule & ML Definitions |
| `bridge_transaction_rule_hits` | `dataset/processed/bridge_transaction_rule_hits.csv` or `BRIDGE_TRANSACTION_RULE_HITS` | Many-to-Many Rule Hit Bridge |

### Relationship Configuration
- `dim_cardholder[card_id]` **(1)** -> `fact_transactions[card_id]` **(*)** (Single cross-filter)
- `dim_merchant[merchant_id]` **(1)** -> `fact_transactions[merchant_id]` **(*)** (Single cross-filter)
- `dim_date[date_key]` **(1)** -> `fact_transactions[date_key]` **(*)** (Single cross-filter)
- `dim_time[time_key]` **(1)** -> `fact_transactions[time_key]` **(*)** (Single cross-filter)
- `fact_transactions[transaction_id]` **(1)** <-> `bridge_transaction_rule_hits[transaction_id]` **(*)** (Both directions, or keep single-direction and use `[Rule Flagged Transactions]` / `[Rule True Positives]` DAX measures)
- `dim_detection_rule[rule_id]` **(1)** -> `bridge_transaction_rule_hits[rule_id]` **(*)** (Single cross-filter)

---

## 2. Dashboard Pages & Visual Layout

### Page 1: Executive Fraud Overview (Matches `screenshots/06_powerbi_executive_dashboard_preview.png`)
- **Top KPI Cards (6 Cards):**
  1. `Total Transactions` (`1,048,575`)
  2. `Total Actual Fraud Transactions` (`6,006`)
  3. `Total Flagged Transactions` (`13,262`)
  4. `Fraud Detection Rate (Recall)` (`65.6%`)
  5. `Precision` (`29.7%`)
  6. `False Positive Rate (FPR)` (`0.89%`)
- **Global Slicers Panel (Left/Top):**
  - `dim_date[full_date]` (Date Range Between slicer)
  - `fact_transactions[amount]` (Numeric Range slider + Amount Band)
  - `fact_transactions[is_fraud_actual]` / `eval_outcome` (Fraud Status slicer)
  - `dim_detection_rule[rule_name]` (Detection Rule slicer)
  - `dim_merchant[category]` (Merchant Category dropdown)
- **Visuals:**
  - **Line & Clustered Column Chart:** Monthly `Actual Fraud` vs `Flagged Transactions` (`dim_date[year_month]`) with drill-down to `full_date`.
  - **Clustered Bar Chart:** Rule-wise Flagged vs Confirmed Fraud (`dim_detection_rule[rule_name]` vs `[Rule Flagged Transactions]` & `[Rule True Positives]`).
  - **Combo Bar/Line Chart:** Fraud Trends by Time (`dim_time[hour_24]`), highlighting the `22:00–03:59` midnight peak, with drill-down from `time_band` -> `hour_24`.
  - **Horizontal Bar Chart:** Transaction Amount Analysis (`Average Transaction Amount ($)` by `eval_outcome` and `category`).

### Page 2: Detection Rule & Model Evaluation Deep-Dive
- **Matrix Visual (Confusion Matrix):** Rows = `Actual Fraud Status` (`Actual Fraud`, `Legitimate`), Columns = `Flagged Status` (`Flagged`, `Not Flagged`), Values = `Total Transactions`, `Total Spend ($)`.
- **Scatter Plot:** Cardholder / Rule Precision vs Recall tradeoff (`R1`, `R2`, `R3`, `Isolation Forest`, `Combined Hybrid`).
- **KPI Strip:** `F1 Score` (`0.409`), `Prevented Fraud Amount ($)`, `Missed Fraud Loss ($)`.

### Page 3: Temporal Velocity & Cardholder Investigation (Drill-Through)
- **Midnight Boundary Spotlight Card:** `Midnight Crossing Bursts (60m)` (`2,752`) and `Midnight Crossing Frauds` (`104`, `3.78%` fraud rate).
- **US Filled Map:** Fraud rate and fraud exposure by `dim_cardholder[state]`.
- **Detail Investigation Table (Drill-Through Enabled on `card_id`):** `trans_num`, `trans_timestamp`, `cardholder_name`, `merchant_name`, `category`, `amount`, `mins_since_prev_tx`, `tx_count_1h`, `anomaly_score`, `primary_rule`, `eval_outcome`.
