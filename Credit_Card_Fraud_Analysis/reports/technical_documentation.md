# Technical Documentation — Credit Card Transaction & Fraud Pattern Analysis

## 1. Problem Statement
Payment processors and issuing banks process millions of daily card authorizations where fewer than 1% are fraudulent. Unchecked fraud drives direct chargeback losses, while overly aggressive rules trigger false declines that frustrate legitimate cardholders. This project builds an end-to-end analytics platform combining **Python data engineering & Isolation Forest anomaly detection**, **Oracle SQL analytical window processing**, and **Power BI KPI monitoring** to identify suspicious transactions accurately and transparently.

## 2. Project Objectives
1. Audit raw credit card transaction feeds for missingness, duplicate records, formatting truncation, 2-digit year ambiguity, and class imbalance.
2. Engineer continuous-timestamp velocity features that cleanly handle **midnight time-boundary crossings** (`23:xx` to `00:xx`).
3. Implement three explainable rule-based detectors alongside an unsupervised **Isolation Forest** model.
4. Design a normalized **ER model** and **Star Schema** deployed in **Oracle SQL** with `LAG`, `LEAD`, `COUNT OVER`, and Power BI integration views.
5. Evaluate detection performance using **imbalance-aware metrics** (`Precision`, `Recall`, `F1`, `FPR`, `ROC-AUC`, `PR-AUC`) against preserved ground-truth labels.

## 3. KPI Definitions

| KPI | Mathematical Definition | Target Interpretation |
|---|---|---|
| **Total Transactions** | $\text{COUNT}(\text{transaction\_id})$ | Total card volume processed (`1,048,575`) |
| **Total Actual Fraud** | $\sum \text{is\_fraud\_actual}$ | Ground-truth confirmed fraud count (`6,006`) |
| **Total Flagged Transactions** | $\sum \text{is\_fraud\_flagged}$ | Analyst alert queue volume (`13,262`) |
| **Fraud Detection Rate (Recall)** | $\frac{TP}{TP + FN}$ | Share of real fraud caught (`65.58%`) |
| **Precision** | $\frac{TP}{TP + FP}$ | Share of flagged alerts that are true fraud (`29.70%`) |
| **F1 Score** | $\frac{2 \times \text{Precision} \times \text{Recall}}{\text{Precision} + \text{Recall}}$ | Balanced precision-recall score (`0.4089`) |
| **False Positive Rate (FPR)** | $\frac{FP}{FP + TN}$ | Share of legitimate spend falsely flagged (`0.89%`) |
| **PR-AUC** | Area under Precision-Recall curve | Ranking quality under `173.59:1` imbalance (`0.4322` vs `0.0057` baseline) |

## 4. Methodology & Architecture

1. **Data Audit (`python_scripts/data_quality.py`):** Identified and documented Excel export artifact columns (`Unnamed: 23`, `6006`), `cc_num` float rounding collisions (22 cardholders affected), 2-digit DOB century ambiguity (`358,189` rows), 7-year `unix_time` simulator offset, and `312` repeat `(card, merchant, amount)` near-duplicates.
2. **Data Cleaning & Midnight-Safe Feature Engineering (`python_scripts/data_cleaning.py`):** Reconstructed second-level `trans_timestamp`, resolved unique cardholders via composite `card_id`, calculated Haversine `distance_km`, and computed continuous epoch-based `mins_since_prev_tx`, `tx_count_1h`, `tx_count_24h`, and `crosses_midnight_60m`.
3. **Hybrid Detection Engine (`python_scripts/fraud_detection.py`):**
   - **Rule 1 (`R1_HIGH_VALUE`):** `amount >= $250` and (`amt_zscore_card >= 3.0` or `amt_ratio_card_median >= 5.0` or `amount >= cat_p99_amt`).
   - **Rule 2 (`R2_VELOCITY_BURST`):** `amount >= $100` and (`mins_since_prev_tx <= 10` or `tx_count_1h >= 3`).
   - **Rule 3 (`R3_UNUSUAL_TIME_BEHAVIOR`):** (`trans_hour in {22,23,0,1,2,3}` and `category in {shopping_net, misc_net, grocery_pos, shopping_pos}` and `amount >= $250`) OR (`crosses_midnight_60m == 1` and `amount >= $150`).
   - **Isolation Forest (`ML_IFOREST`):** `100` trees, `max_samples=16384`, `contamination=0.008` on `RobustScaler`-transformed behavioral/cyclical features.
   - **Combined Flag:** `R3 == 1` OR `rule_hit_count >= 2` OR `(ML_IFOREST == 1 AND rule_hit_count >= 1)`.
4. **Oracle Data Warehouse (`sql/`):** Star Schema DDL (`01`), SQL*Loader templates (`02`), EDA queries (`03`), Window Function velocity queries (`04`), SQL rule scoring (`05`), and Power BI views (`06`).
5. **Power BI Layer (`powerbi/`):** Star Schema relationships with bridge table `BRIDGE_TRANSACTION_RULE_HITS`, 20+ DAX measures, interactive slicers (Date, Amount, Fraud Status, Detection Rule), and drill-down hierarchies.

## 5. Key Findings & Insights
- **Severe Nocturnal Fraud Concentration:** Hours `22:00–03:59` account for **84.73%** (`5,089 / 6,006`) of all fraud, with hourly fraud rates peaking at **2.82%** (`22:00`) and **2.79%** (`23:00`) versus **0.08%–0.14%** during daytime hours.
- **Category Exposure:** `shopping_net` (`1.74%`), `misc_net` (`1.45%`), `grocery_pos` (`1.40%`), and `shopping_pos` (`0.70%`) generate **69.5%** of all fraudulent transactions.
- **Spend Divergence:** Fraudulent transactions average **\$530.57** (vs. **\$67.63** legitimate average, 99th percentile \$485.83).
- **Midnight Crossing Vulnerability:** Consecutive card transactions crossing midnight within 60 minutes show a **3.78%** fraud rate (6.6x baseline); continuous timestamp windowing achieves **75.96%** recall on these boundary cases.
- **Hybrid Synergy:** Combining business rules with Isolation Forest improves PR-AUC from **0.1444** (ML alone) to **0.4322** (**75.5x** random baseline) while keeping alert rate to **1.26%** (`13,262` alerts) and FPR at **0.89%**.

## 6. Limitations & Future Scope
- **Simulated Data Origin:** Although Sparkov realistically models temporal, spending, and geographic patterns, production bank deployments require validation on live EMV/3DS authorization logs.
- **Static Global Baselines:** Cardholder mean/std (`amt_zscore_card`) uses full-window aggregates; a real-time streaming deployment should compute strictly causal trailing 30/90-day baselines (`ROWS/RANGE PRECEDING` excluding current row) to avoid future leakage.
- **Future Enhancements:** Add supervised gradient-boosted trees (`XGBoost`/`LightGBM` with `scale_pos_weight` or focal loss) trained strictly on rolling time splits, graph-based merchant-device link analysis, and real-time Kafka/Flink scoring APIs.
