# Data Quality & Validation Report

**Dataset:** `fraudTrain.csv` (Sparkov Credit Card Transactions Fraud Detection Dataset)  
**Total Records:** 1,048,575  
**Raw Columns:** 25  
**Observation Window:** 2019-01-01 00:00:18 to 2020-03-10 16:08:50

---

## 1. Executive Summary of Audit Findings

| Audit Dimension | Finding | Severity | Remediation Applied |
|---|---|---|---|
| **Trailing Empty / Artifact Columns** | `Unnamed: 23, 6006` are 100% NULL (1,048,575 nulls each), plus Excel row index `Unnamed: 0`. | Medium | Dropped during ETL cleaning (`data_cleaning.py`). |
| **Card Number (`cc_num`) Precision Loss** | `cc_num` was saved as `float64` in scientific notation, collapsing 965 cardholders into 943 unique rounded numbers (22 collisions). | High | Constructed deterministic surrogate `card_id` from `(cc_num, first, last, dob, zip)`. |
| **2-Digit DOB Century Ambiguity** | Naive `%m/%d/%y` parsing misclassifies years `>= 20` (e.g., `'24'`..`'68'`) as `2024..2068`, producing 358,189 future-dated birth records. | High | Applied century pivot (`<= 19` -> `20xx`, `>= 20` -> `19xx`); 0 invalid DOBs remain. |
| **Timestamp Truncation & Epoch Offset** | `trans_date_trans_time` is truncated to minute precision (`m/d/yy H:MM`), while `unix_time` carries a 7-year simulator offset (`2556`–`2557` days) but preserves exact seconds. | Medium | Reconstructed second-precision `trans_timestamp = parsed_ts + (unix_time % 60)s`. |
| **Near-Duplicate Transactions** | 0 exact row or `trans_num` duplicates, but 312 repeated `(cardholder, merchant, amount)` transactions (0.00% fraud rate). | Medium | Preserved and flagged via `is_near_duplicate` rather than blind deletion. |
| **Merchant Prefix Inconsistency** | All 1,048,575 rows carry a synthetic `fraud_` prefix on `merchant`. | Low | Stripped into clean `merchant_name` while preserving raw traceability. |
| **Extreme Class Imbalance** | 6,006 fraud (0.5728%) vs. 1,042,569 legitimate (173.59:1 ratio). | High | Used stratified/PR-AUC metrics and precision-oriented rule combinations. |

---

## 2. Missing Value Analysis

All 23 core business columns have **0 missing values**. Only the 2 trailing spreadsheet export artifact columns (`Unnamed: 23` and `6006`) contain nulls (100% missing).

| Column | Raw Dtype | Missing Count | Missing % |
|---|---|---:|---:|
| `Unnamed: 0` | `int64` | 0 | 0.0000% |
| `trans_date_trans_time` | `str` | 0 | 0.0000% |
| `cc_num` | `float64` | 0 | 0.0000% |
| `merchant` | `str` | 0 | 0.0000% |
| `category` | `str` | 0 | 0.0000% |
| `amt` | `float64` | 0 | 0.0000% |
| `first` | `str` | 0 | 0.0000% |
| `last` | `str` | 0 | 0.0000% |
| `gender` | `str` | 0 | 0.0000% |
| `street` | `str` | 0 | 0.0000% |
| `city` | `str` | 0 | 0.0000% |
| `state` | `str` | 0 | 0.0000% |
| `zip` | `int64` | 0 | 0.0000% |
| `lat` | `float64` | 0 | 0.0000% |
| `long` | `float64` | 0 | 0.0000% |
| `city_pop` | `int64` | 0 | 0.0000% |
| `job` | `str` | 0 | 0.0000% |
| `dob` | `str` | 0 | 0.0000% |
| `trans_num` | `str` | 0 | 0.0000% |
| `unix_time` | `int64` | 0 | 0.0000% |
| `merch_lat` | `float64` | 0 | 0.0000% |
| `merch_long` | `float64` | 0 | 0.0000% |
| `is_fraud` | `int64` | 0 | 0.0000% |
| `Unnamed: 23` | `float64` | 1,048,575 | 100.0000% |
| `6006` | `float64` | 1,048,575 | 100.0000% |

---

## 3. Duplicate & Near-Duplicate Investigation

- **Exact full-row duplicates:** 0
- **Duplicate transaction IDs (`trans_num`):** 0
- **Same-minute identical `(cardholder, merchant, amount, minute)` duplicates:** 0
- **Repeat `(cardholder, merchant, amount)` pairs across observation window:** 312 (involved rows fraud rate: **0.00%**, compared to baseline 0.5728%)

> [!IMPORTANT]
> Because repeated `(cardholder, merchant, amount)` transactions can represent split/replay fraud attacks rather than ETL ingestion glitches, rows are **retained and flagged** (`is_near_duplicate = 1`) instead of silently dropped.

---

## 4. Timestamp Validation & Midnight Boundary Edge Cases

- **Unparseable `trans_date_trans_time` values:** 0
- **Unparseable `unix_time` values:** 0
- **Epoch offset distribution (`trans_date_trans_time` minus `unix_time` date):** `{'2556': 924311, '2557': 124264}` (7-year offset accounting for 2012/2020 leap years).
- **Naive 2-digit DOB future-date failures fixed:** 358,189 rows resolved -> **0** invalid DOBs remaining.
- **Midnight time-boundary bursts (<= 60 min across `22:xx–23:xx` to `00:xx–02:xx`):** **2,752** consecutive cardholder pairs cross midnight within 60 minutes (of which **104** are confirmed fraudulent transactions).

### Why Midnight Boundary Handling Matters
1. **Naive clock subtraction fails:** Subtracting `00:04:00` minus `23:56:00` using time-of-day produces `-85,920` seconds instead of `+480` seconds (`8.0` minutes), breaking velocity rules.
2. **Naive calendar-date grouping splits attacks:** Grouping by `TRUNC(trans_timestamp)` splits a rapid `23:55`–`00:05` burst across two separate days.
3. **Solution:** Both Python (`trans_timestamp` datetime differences) and Oracle SQL (`(CAST(trans_timestamp AS DATE) - CAST(LAG(trans_timestamp) ... AS DATE)) * 1440` and `RANGE BETWEEN INTERVAL '1' HOUR PRECEDING`) operate over continuous timestamps.

---

## 5. Numeric, Geographic & String Validation Checks

| Validation Check | Result | Status |
|---|---|---|
| Transaction amount `amt > 0` | Min = `$1.00`, Median = `$47.45`, Mean = `$70.28`, Max = `$28,948.90`; non-positive rows = 0 | PASS |
| Cardholder & merchant latitudes in `[-90, 90]` | Invalid rows = 0 | PASS |
| Cardholder & merchant longitudes in `[-180, 180]` | Invalid rows = 0 | PASS |
| Outer whitespace in string columns | Columns affected = 0 | PASS |
| Target label integrity (`is_fraud` in `{0, 1}`) | Legitimate = 1,042,569, Fraud = 6,006 | PASS |

---

## 6. Class Imbalance Profile

- **Legitimate (`is_fraud = 0`):** 1,042,569 (99.4272%)
- **Fraudulent (`is_fraud = 1`):** 6,006 (0.5728%)
- **Imbalance Ratio:** **173.59 : 1**

Because accuracy would exceed 99.4% even for a trivial all-zero classifier, all downstream evaluations rely on **Precision, Recall, F1 Score, False Positive Rate (FPR), ROC-AUC, and Precision-Recall AUC (PR-AUC)**.
