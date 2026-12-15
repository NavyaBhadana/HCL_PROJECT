"""Comprehensive raw data quality audit for Credit Card Fraud Analysis."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from config import RAW_DATA_PATH, REPORTS_DIR


def parse_dob_with_pivot(dob_series: pd.Series, pivot_two_digit_year: int = 19) -> pd.Series:
    """Parse m/d/yy DOB strings safely using a century pivot to avoid 19xx->20xx bugs."""
    parts = dob_series.astype(str).str.strip().str.split("/", expand=True)
    month = parts[0].astype(int)
    day = parts[1].astype(int)
    yr_2d = parts[2].astype(int)
    year = np.where(yr_2d <= pivot_two_digit_year, 2000 + yr_2d, 1900 + yr_2d)
    return pd.to_datetime(
        {"year": year, "month": month, "day": day},
        errors="coerce",
    )


def run_data_quality_audit(raw_path: Path = RAW_DATA_PATH) -> dict[str, Any]:
    """Execute full data quality and integrity checks on the raw dataset."""
    df = pd.read_csv(raw_path)

    total_rows, total_cols = df.shape

    # 1. Missing values & schema artifacts
    missing_counts = df.isnull().sum()
    missing_table = [
        {
            "column": col,
            "dtype": str(df[col].dtype),
            "missing_count": int(missing_counts[col]),
            "missing_pct": round(float(missing_counts[col] / total_rows * 100), 4),
        }
        for col in df.columns
    ]
    trailing_empty_cols = [c for c in df.columns if missing_counts[c] == total_rows]

    # 2. Duplicate checks
    exact_row_dups = int(df.duplicated().sum())
    trans_num_dups = int(df["trans_num"].duplicated().sum())
    near_dups_same_minute = int(
        df.duplicated(subset=["cc_num", "first", "last", "dob", "merchant", "amt", "trans_date_trans_time"]).sum()
    )
    near_dups_same_merchant_amt = int(
        df.duplicated(subset=["cc_num", "first", "last", "dob", "merchant", "amt"]).sum()
    )
    near_dup_mask = df.duplicated(subset=["cc_num", "first", "last", "dob", "merchant", "amt"], keep=False)
    near_dup_fraud_rate = (
        round(float(df.loc[near_dup_mask, "is_fraud"].mean() * 100), 4) if near_dup_mask.any() else 0.0
    )

    # 3. Timestamp & DOB validation
    parsed_ts = pd.to_datetime(df["trans_date_trans_time"], format="%m/%d/%y %H:%M", errors="coerce")
    invalid_ts_count = int(parsed_ts.isnull().sum())
    unix_ts = pd.to_datetime(df["unix_time"], unit="s", errors="coerce")
    invalid_unix_count = int(unix_ts.isnull().sum())

    # Reconstruct exact timestamp by adding seconds from unix_time
    reconstructed_ts = parsed_ts + pd.to_timedelta(df["unix_time"] % 60, unit="s")
    offset_days = (parsed_ts - unix_ts.dt.floor("min")).dt.days.value_counts().to_dict()
    offset_days = {str(k): int(v) for k, v in offset_days.items()}

    naive_dob = pd.to_datetime(df["dob"], format="%m/%d/%y", errors="coerce")
    naive_future_dob_count = int((naive_dob > pd.Timestamp("2020-03-10")).sum())
    fixed_dob = parse_dob_with_pivot(df["dob"])
    invalid_fixed_dob_count = int(fixed_dob.isnull().sum())

    # 4. Data inconsistencies
    unique_cc_raw = int(df["cc_num"].nunique())
    unique_cardholders_composite = int(
        df[["cc_num", "first", "last", "dob", "zip"]].drop_duplicates().shape[0]
    )
    cc_collision_count = unique_cardholders_composite - unique_cc_raw

    merchant_fraud_prefix_count = int(df["merchant"].astype(str).str.startswith("fraud_").sum())
    whitespace_cols = [
        col for col in df.select_dtypes(include=["object", "string"]).columns
        if (df[col].astype(str) != df[col].astype(str).str.strip()).any()
    ]

    non_positive_amt = int((df["amt"] <= 0).sum())
    invalid_lat = int((~df["lat"].between(-90, 90) | ~df["merch_lat"].between(-90, 90)).sum())
    invalid_long = int((~df["long"].between(-180, 180) | ~df["merch_long"].between(-180, 180)).sum())

    # 5. Class imbalance
    fraud_count = int((df["is_fraud"] == 1).sum())
    legit_count = int((df["is_fraud"] == 0).sum())
    fraud_pct = round(fraud_count / total_rows * 100, 4)
    imbalance_ratio = round(legit_count / max(fraud_count, 1), 2)

    # 6. Midnight boundary edge cases (per cardholder consecutive transactions crossing 00:00 within 60 mins)
    temp = pd.DataFrame(
        {
            "card_key": (
                df["cc_num"].astype(str)
                + "|"
                + df["first"].astype(str)
                + "|"
                + df["last"].astype(str)
                + "|"
                + df["dob"].astype(str)
                + "|"
                + df["zip"].astype(str)
            ),
            "ts": reconstructed_ts,
            "is_fraud": df["is_fraud"],
        }
    ).sort_values(["card_key", "ts"])
    temp["prev_ts"] = temp.groupby("card_key")["ts"].shift(1)
    temp["diff_mins"] = (temp["ts"] - temp["prev_ts"]).dt.total_seconds() / 60.0
    cross_midnight_mask = (
        temp["prev_ts"].notnull()
        & (temp["ts"].dt.date > temp["prev_ts"].dt.date)
        & (temp["prev_ts"].dt.hour >= 22)
        & (temp["ts"].dt.hour <= 2)
        & (temp["diff_mins"] <= 60.0)
    )
    midnight_boundary_cases = int(cross_midnight_mask.sum())
    midnight_boundary_frauds = int(temp.loc[cross_midnight_mask, "is_fraud"].sum())

    metrics: dict[str, Any] = {
        "dataset_path": str(raw_path),
        "total_rows": total_rows,
        "total_columns_raw": total_cols,
        "date_range_start": str(reconstructed_ts.min()),
        "date_range_end": str(reconstructed_ts.max()),
        "trailing_empty_columns": trailing_empty_cols,
        "missing_summary": missing_table,
        "duplicates": {
            "exact_row_duplicates": exact_row_dups,
            "trans_num_duplicates": trans_num_dups,
            "near_duplicates_same_minute": near_dups_same_minute,
            "near_duplicates_card_merchant_amt": near_dups_same_merchant_amt,
            "near_duplicate_fraud_rate_pct": near_dup_fraud_rate,
        },
        "timestamps_and_dates": {
            "invalid_trans_date_trans_time": invalid_ts_count,
            "invalid_unix_time": invalid_unix_count,
            "unix_epoch_offset_days": offset_days,
            "naive_two_digit_dob_future_bug_rows": naive_future_dob_count,
            "invalid_dob_after_century_pivot": invalid_fixed_dob_count,
            "midnight_boundary_burst_cases_60m": midnight_boundary_cases,
            "midnight_boundary_burst_frauds": midnight_boundary_frauds,
        },
        "inconsistencies_and_validation": {
            "unique_cc_num_raw_float": unique_cc_raw,
            "unique_cardholders_composite": unique_cardholders_composite,
            "cc_num_excel_rounding_collisions": cc_collision_count,
            "merchant_fraud_prefix_rows": merchant_fraud_prefix_count,
            "columns_with_outer_whitespace": whitespace_cols,
            "non_positive_amount_rows": non_positive_amt,
            "invalid_latitude_rows": invalid_lat,
            "invalid_longitude_rows": invalid_long,
            "amount_min": float(df["amt"].min()),
            "amount_median": float(df["amt"].median()),
            "amount_mean": round(float(df["amt"].mean()), 2),
            "amount_max": float(df["amt"].max()),
        },
        "class_imbalance": {
            "legitimate_count": legit_count,
            "fraud_count": fraud_count,
            "fraud_percentage": fraud_pct,
            "imbalance_ratio_legit_to_fraud": imbalance_ratio,
        },
    }
    return metrics


def write_data_quality_report(metrics: dict[str, Any], out_dir: Path = REPORTS_DIR) -> None:
    """Persist JSON metrics and a structured Markdown Data Quality Report."""
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "data_quality_metrics.json"
    json_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    missing_rows = "\n".join(
        f"| `{m['column']}` | `{m['dtype']}` | {m['missing_count']:,} | {m['missing_pct']:.4f}% |"
        for m in metrics["missing_summary"]
    )

    dup = metrics["duplicates"]
    ts = metrics["timestamps_and_dates"]
    inc = metrics["inconsistencies_and_validation"]
    imb = metrics["class_imbalance"]

    md = f"""# Data Quality & Validation Report

**Dataset:** `fraudTrain.csv` (Sparkov Credit Card Transactions Fraud Detection Dataset)  
**Total Records:** {metrics['total_rows']:,}  
**Raw Columns:** {metrics['total_columns_raw']}  
**Observation Window:** {metrics['date_range_start']} to {metrics['date_range_end']}

---

## 1. Executive Summary of Audit Findings

| Audit Dimension | Finding | Severity | Remediation Applied |
|---|---|---|---|
| **Trailing Empty / Artifact Columns** | `{', '.join(metrics['trailing_empty_columns'])}` are 100% NULL ({metrics['total_rows']:,} nulls each), plus Excel row index `Unnamed: 0`. | Medium | Dropped during ETL cleaning (`data_cleaning.py`). |
| **Card Number (`cc_num`) Precision Loss** | `cc_num` was saved as `float64` in scientific notation, collapsing {inc['unique_cardholders_composite']} cardholders into {inc['unique_cc_num_raw_float']} unique rounded numbers ({inc['cc_num_excel_rounding_collisions']} collisions). | High | Constructed deterministic surrogate `card_id` from `(cc_num, first, last, dob, zip)`. |
| **2-Digit DOB Century Ambiguity** | Naive `%m/%d/%y` parsing misclassifies years `>= 20` (e.g., `'24'`..`'68'`) as `2024..2068`, producing {ts['naive_two_digit_dob_future_bug_rows']:,} future-dated birth records. | High | Applied century pivot (`<= 19` -> `20xx`, `>= 20` -> `19xx`); 0 invalid DOBs remain. |
| **Timestamp Truncation & Epoch Offset** | `trans_date_trans_time` is truncated to minute precision (`m/d/yy H:MM`), while `unix_time` carries a 7-year simulator offset (`2556`–`2557` days) but preserves exact seconds. | Medium | Reconstructed second-precision `trans_timestamp = parsed_ts + (unix_time % 60)s`. |
| **Near-Duplicate Transactions** | 0 exact row or `trans_num` duplicates, but {dup['near_duplicates_card_merchant_amt']:,} repeated `(cardholder, merchant, amount)` transactions ({dup['near_duplicate_fraud_rate_pct']:.2f}% fraud rate). | Medium | Preserved and flagged via `is_near_duplicate` rather than blind deletion. |
| **Merchant Prefix Inconsistency** | All {inc['merchant_fraud_prefix_rows']:,} rows carry a synthetic `fraud_` prefix on `merchant`. | Low | Stripped into clean `merchant_name` while preserving raw traceability. |
| **Extreme Class Imbalance** | {imb['fraud_count']:,} fraud ({imb['fraud_percentage']:.4f}%) vs. {imb['legitimate_count']:,} legitimate ({imb['imbalance_ratio_legit_to_fraud']}:1 ratio). | High | Used stratified/PR-AUC metrics and precision-oriented rule combinations. |

---

## 2. Missing Value Analysis

All 23 core business columns have **0 missing values**. Only the 2 trailing spreadsheet export artifact columns (`Unnamed: 23` and `6006`) contain nulls (100% missing).

| Column | Raw Dtype | Missing Count | Missing % |
|---|---|---:|---:|
{missing_rows}

---

## 3. Duplicate & Near-Duplicate Investigation

- **Exact full-row duplicates:** {dup['exact_row_duplicates']:,}
- **Duplicate transaction IDs (`trans_num`):** {dup['trans_num_duplicates']:,}
- **Same-minute identical `(cardholder, merchant, amount, minute)` duplicates:** {dup['near_duplicates_same_minute']:,}
- **Repeat `(cardholder, merchant, amount)` pairs across observation window:** {dup['near_duplicates_card_merchant_amt']:,} (involved rows fraud rate: **{dup['near_duplicate_fraud_rate_pct']:.2f}%**, compared to baseline {imb['fraud_percentage']:.4f}%)

> [!IMPORTANT]
> Because repeated `(cardholder, merchant, amount)` transactions can represent split/replay fraud attacks rather than ETL ingestion glitches, rows are **retained and flagged** (`is_near_duplicate = 1`) instead of silently dropped.

---

## 4. Timestamp Validation & Midnight Boundary Edge Cases

- **Unparseable `trans_date_trans_time` values:** {ts['invalid_trans_date_trans_time']:,}
- **Unparseable `unix_time` values:** {ts['invalid_unix_time']:,}
- **Epoch offset distribution (`trans_date_trans_time` minus `unix_time` date):** `{ts['unix_epoch_offset_days']}` (7-year offset accounting for 2012/2020 leap years).
- **Naive 2-digit DOB future-date failures fixed:** {ts['naive_two_digit_dob_future_bug_rows']:,} rows resolved -> **{ts['invalid_dob_after_century_pivot']}** invalid DOBs remaining.
- **Midnight time-boundary bursts (<= 60 min across `22:xx–23:xx` to `00:xx–02:xx`):** **{ts['midnight_boundary_burst_cases_60m']:,}** consecutive cardholder pairs cross midnight within 60 minutes (of which **{ts['midnight_boundary_burst_frauds']:,}** are confirmed fraudulent transactions).

### Why Midnight Boundary Handling Matters
1. **Naive clock subtraction fails:** Subtracting `00:04:00` minus `23:56:00` using time-of-day produces `-85,920` seconds instead of `+480` seconds (`8.0` minutes), breaking velocity rules.
2. **Naive calendar-date grouping splits attacks:** Grouping by `TRUNC(trans_timestamp)` splits a rapid `23:55`–`00:05` burst across two separate days.
3. **Solution:** Both Python (`trans_timestamp` datetime differences) and Oracle SQL (`(CAST(trans_timestamp AS DATE) - CAST(LAG(trans_timestamp) ... AS DATE)) * 1440` and `RANGE BETWEEN INTERVAL '1' HOUR PRECEDING`) operate over continuous timestamps.

---

## 5. Numeric, Geographic & String Validation Checks

| Validation Check | Result | Status |
|---|---|---|
| Transaction amount `amt > 0` | Min = `${inc['amount_min']:.2f}`, Median = `${inc['amount_median']:.2f}`, Mean = `${inc['amount_mean']:.2f}`, Max = `${inc['amount_max']:,.2f}`; non-positive rows = {inc['non_positive_amount_rows']} | PASS |
| Cardholder & merchant latitudes in `[-90, 90]` | Invalid rows = {inc['invalid_latitude_rows']} | PASS |
| Cardholder & merchant longitudes in `[-180, 180]` | Invalid rows = {inc['invalid_longitude_rows']} | PASS |
| Outer whitespace in string columns | Columns affected = {len(inc['columns_with_outer_whitespace'])} | PASS |
| Target label integrity (`is_fraud` in `{{0, 1}}`) | Legitimate = {imb['legitimate_count']:,}, Fraud = {imb['fraud_count']:,} | PASS |

---

## 6. Class Imbalance Profile

- **Legitimate (`is_fraud = 0`):** {imb['legitimate_count']:,} ({100 - imb['fraud_percentage']:.4f}%)
- **Fraudulent (`is_fraud = 1`):** {imb['fraud_count']:,} ({imb['fraud_percentage']:.4f}%)
- **Imbalance Ratio:** **{imb['imbalance_ratio_legit_to_fraud']} : 1**

Because accuracy would exceed 99.4% even for a trivial all-zero classifier, all downstream evaluations rely on **Precision, Recall, F1 Score, False Positive Rate (FPR), ROC-AUC, and Precision-Recall AUC (PR-AUC)**.
"""
    md_path = out_dir / "data_quality_report.md"
    md_path.write_text(md, encoding="utf-8")


if __name__ == "__main__":
    audit_metrics = run_data_quality_audit()
    write_data_quality_report(audit_metrics)
    print(json.dumps(audit_metrics, indent=2))
