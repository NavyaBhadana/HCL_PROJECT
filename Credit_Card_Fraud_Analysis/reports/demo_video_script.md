# Project Demonstration Video Script (5-Minute Walkthrough)

**Title:** Credit Card Transaction and Fraud Pattern Analysis — End-to-End Analytics Portfolio Project  
**Target Duration:** ~4:30 – 5:00 minutes

---

### [0:00 – 0:40] Introduction & Business Problem
> "Hi, I'm presenting my end-to-end data analytics project: **Credit Card Transaction and Fraud Pattern Analysis**, built using **Python, Scikit-learn, Oracle SQL, and Power BI**.  
> Payment fraud operates in a needle-in-a-haystack environment: in this dataset of **1,048,575 credit card transactions**, only **6,006** — or **0.57%** — are fraudulent, creating a **173-to-1 class imbalance**. Our goal was to audit the raw data, engineer midnight-safe behavioral features, combine interpretable business rules with Isolation Forest anomaly detection, model a Star Schema in Oracle SQL, and visualize actionable KPIs in Power BI."

### [0:40 – 1:35] Data Quality Audit & Edge-Case Engineering
*(Show `reports/data_quality_report.md` and `notebooks/credit_card_fraud_analysis.ipynb`)*
> "Before modeling, our Python data quality script uncovered several real-world ingestion issues in `fraudTrain.csv`:
> 1. Two 100%-empty spreadsheet artifact columns (`Unnamed: 23` and `6006`) and rounded `cc_num` scientific-notation floats that caused **22 cardholder collisions** — resolved by creating a deterministic composite `card_id` across all **965** cardholders.
> 2. A two-digit DOB century ambiguity affecting **358,189 rows**, fixed with a century-pivot parser.
> 3. **312 near-duplicate** `(cardholder, merchant, amount)` transactions, flagged via `is_near_duplicate` rather than blindly dropped.
> 4. **Midnight time-boundary edge cases:** naive clock subtraction fails when a burst runs from `23:55` to `00:05`. Using continuous epoch timestamps, we identified **2,752 cross-midnight bursts** within 60 minutes — which carry a **3.78% fraud rate**, over **6.6x** the baseline."

### [1:35 – 2:45] Python Pattern Analysis, Rules & Isolation Forest
*(Show `screenshots/02_hourly_fraud_and_midnight_boundary.png` and `screenshots/04_model_evaluation_confusion_pr_curve.png`)*
> "Exploratory analysis revealed two strong behavioral signatures: first, **84.73% of all fraud** occurs between **22:00 and 03:59**, where fraud rates jump up to **2.82%**; second, fraudulent transactions average **$530.57** versus **$67.63** for legitimate spend.  
> We built three transparent rules — **High-Value Spend**, **Short-Interval Velocity**, and **Late-Night/Midnight Behavior** — plus an **Isolation Forest** model calibrated for extreme imbalance (`contamination = 0.008`).  
> Combining high-confidence late-night signals with multi-signal corroboration achieved **65.58% Recall** (`3,939` frauds caught), **29.70% Precision** (**51.86x** lift over random), a **0.89% False Positive Rate**, and raised **PR-AUC** from `0.144` to **`0.432`**."

### [2:45 – 3:45] Database Design & Oracle SQL Implementation
*(Show `diagrams/star_schema_diagram.png` and `sql/04_window_functions_velocity_fraud.sql`)*
> "For enterprise warehousing, I designed an ER model and a 7-table **Star Schema** centered on `FACT_TRANSACTIONS` with dimensions for Cardholder, Merchant, Date, Time, Detection Rules, and a Bridge table for multi-rule hits.  
> In Oracle SQL, we implemented `LAG`, `LEAD`, and `COUNT(*) OVER (PARTITION BY card_id ORDER BY trans_timestamp RANGE BETWEEN INTERVAL '1' HOUR PRECEDING AND CURRENT ROW)` for midnight-safe velocity detection, SQL-level rule classification, and Power BI reporting views."

### [3:45 – 4:40] Power BI Executive Dashboard & Evaluation
*(Show `screenshots/06_powerbi_executive_dashboard_preview.png` and `powerbi/dax_measures.dax`)*
> "Finally, the Power BI layer exposes 20+ DAX measures — including Recall, Precision, F1, FPR, Prevented Fraud Amount, and Rule-wise TP — with interactive slicers for Date, Amount, Fraud Status, and Detection Rule, plus drill-through down to individual cardholder transactions. Thank you for watching!"
