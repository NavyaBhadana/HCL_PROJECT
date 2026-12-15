"""Rule-based fraud detection engine, Isolation Forest outlier model, and combined scoring."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler

from config import (
    BRIDGE_RULE_HITS_CSV,
    CLEANED_TRANSACTIONS_CSV,
    CROSS_MIDNIGHT_MIN_AMOUNT,
    DIM_RULE_CSV,
    FACT_TRANSACTIONS_CSV,
    HIGH_RISK_CATEGORIES,
    HIGH_VALUE_MEDIAN_MULTIPLIER,
    HIGH_VALUE_MIN_AMOUNT,
    HIGH_VALUE_Z_THRESHOLD,
    IFOREST_CONTAMINATION,
    IFOREST_MAX_SAMPLES,
    IFOREST_N_ESTIMATORS,
    IFOREST_RANDOM_STATE,
    LATE_NIGHT_HOURS,
    PROCESSED_DIR,
    UNUSUAL_NIGHT_MIN_AMOUNT,
    VELOCITY_1H_COUNT_THRESHOLD,
    VELOCITY_MIN_AMOUNT,
    VELOCITY_WINDOW_MINUTES,
)
from data_cleaning import clean_and_engineer_features


def apply_rule_based_detection(df: pd.DataFrame) -> pd.DataFrame:
    """Apply three domain-grounded fraud detection rules and explainable hit flags."""
    out = df.copy()

    # Rule 1: High-value unusual transactions relative to cardholder & category baseline
    out["rule_high_value"] = (
        (out["amount"] >= HIGH_VALUE_MIN_AMOUNT)
        & (
            (out["amt_zscore_card"] >= HIGH_VALUE_Z_THRESHOLD)
            | (out["amt_ratio_card_median"] >= HIGH_VALUE_MEDIAN_MULTIPLIER)
            | (out["amount"] >= out["cat_p99_amt"])
        )
    ).astype(np.int8)

    # Rule 2: Multiple transactions within a short time interval (midnight-safe epoch diffs)
    out["rule_velocity_burst"] = (
        (out["amount"] >= VELOCITY_MIN_AMOUNT)
        & (
            (
                out["mins_since_prev_tx"].notnull()
                & (out["mins_since_prev_tx"] <= VELOCITY_WINDOW_MINUTES)
            )
            | (out["tx_count_1h"] >= VELOCITY_1H_COUNT_THRESHOLD)
        )
    ).astype(np.int8)

    # Rule 3: Unusual late-night / cross-midnight behavioral & high-risk category pattern
    out["is_late_night"] = out["trans_hour"].isin(LATE_NIGHT_HOURS).astype(np.int8)
    out["is_high_risk_category"] = out["category"].isin(HIGH_RISK_CATEGORIES).astype(np.int8)

    out["rule_unusual_time_behavior"] = (
        (
            (out["is_late_night"] == 1)
            & (out["is_high_risk_category"] == 1)
            & (out["amount"] >= UNUSUAL_NIGHT_MIN_AMOUNT)
        )
        | (
            (out["crosses_midnight_60m"] == 1)
            & (out["amount"] >= CROSS_MIDNIGHT_MIN_AMOUNT)
        )
    ).astype(np.int8)

    out["rule_hit_count"] = (
        out["rule_high_value"]
        + out["rule_velocity_burst"]
        + out["rule_unusual_time_behavior"]
    ).astype(np.int8)

    return out


def apply_isolation_forest(df: pd.DataFrame) -> pd.DataFrame:
    """Fit Isolation Forest on scaled behavioral features tailored for imbalanced fraud."""
    out = df.copy()
    out["mins_since_prev_tx_filled"] = out["mins_since_prev_tx"].fillna(1440.0).clip(upper=1440.0)

    feature_cols = [
        "log_amount",
        "amt_zscore_card",
        "amt_ratio_cat_median",
        "hour_sin",
        "hour_cos",
        "mins_since_prev_tx_filled",
        "tx_count_1h",
        "distance_km",
        "is_late_night",
        "is_high_risk_category",
    ]

    scaler = RobustScaler()
    x_scaled = scaler.fit_transform(out[feature_cols].to_numpy(dtype=np.float64))

    iso = IsolationForest(
        n_estimators=IFOREST_N_ESTIMATORS,
        contamination=IFOREST_CONTAMINATION,
        max_samples=min(IFOREST_MAX_SAMPLES, len(out)),
        random_state=IFOREST_RANDOM_STATE,
        n_jobs=1,
    )
    preds = iso.fit_predict(x_scaled)
    # Negate decision_function so higher score = stronger anomaly
    anomaly_scores = -iso.decision_function(x_scaled)

    out["is_iforest_outlier"] = (preds == -1).astype(np.int8)
    out["anomaly_score"] = np.round(anomaly_scores, 6)
    return out


def build_combined_flags_and_export(df: pd.DataFrame) -> pd.DataFrame:
    """Combine rule signals and Isolation Forest into final flags, risk tiers, and Star Schema tables."""
    out = df.copy()
    out["total_signal_count"] = (
        out["rule_hit_count"] + out["is_iforest_outlier"]
    ).astype(np.int8)

    # Combined flag: high-confidence Rule 3 OR multi-signal corroboration (2+ rules or rule + Isolation Forest)
    out["is_fraud_flagged"] = (
        (out["rule_unusual_time_behavior"] == 1)
        | (out["rule_hit_count"] >= 2)
        | ((out["is_iforest_outlier"] == 1) & (out["rule_hit_count"] >= 1))
    ).astype(np.int8)

    out["risk_tier"] = np.select(
        [
            out["total_signal_count"] >= 3,
            out["is_fraud_flagged"] == 1,
            out["total_signal_count"] == 1,
        ],
        ["Critical", "High", "Medium"],
        default="Low",
    )

    # Primary triggered rule label for concise reporting
    out["primary_rule"] = np.select(
        [
            out["rule_unusual_time_behavior"] == 1,
            out["rule_high_value"] == 1,
            out["rule_velocity_burst"] == 1,
            out["is_iforest_outlier"] == 1,
        ],
        [
            "R3_UNUSUAL_TIME_BEHAVIOR",
            "R1_HIGH_VALUE",
            "R2_VELOCITY_BURST",
            "ML_IFOREST",
        ],
        default="NONE",
    )

    # Evaluation outcome category per transaction (useful in Power BI & SQL)
    out["eval_outcome"] = np.select(
        [
            (out["is_fraud_flagged"] == 1) & (out["is_fraud_actual"] == 1),
            (out["is_fraud_flagged"] == 1) & (out["is_fraud_actual"] == 0),
            (out["is_fraud_flagged"] == 0) & (out["is_fraud_actual"] == 1),
        ],
        ["True Positive", "False Positive", "False Negative"],
        default="True Negative",
    )

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    # Save full scored dataset
    out.to_csv(CLEANED_TRANSACTIONS_CSV, index=False)

    # Save normalized Star Schema fact table
    fact_cols = [
        "transaction_id",
        "trans_num",
        "card_id",
        "merchant_id",
        "date_key",
        "time_key",
        "trans_timestamp",
        "epoch_seconds",
        "amount",
        "distance_km",
        "cardholder_age",
        "mins_since_prev_tx",
        "mins_to_next_tx",
        "tx_count_1h",
        "tx_count_24h",
        "amt_zscore_card",
        "crosses_midnight_60m",
        "is_near_duplicate",
        "rule_high_value",
        "rule_velocity_burst",
        "rule_unusual_time_behavior",
        "is_iforest_outlier",
        "anomaly_score",
        "rule_hit_count",
        "total_signal_count",
        "is_fraud_flagged",
        "risk_tier",
        "primary_rule",
        "is_fraud_actual",
        "eval_outcome",
    ]
    fact_df = out[fact_cols].copy()
    fact_df["trans_timestamp"] = fact_df["trans_timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    fact_df.to_csv(FACT_TRANSACTIONS_CSV, index=False)

    # Save dim_detection_rule
    dim_rule = pd.DataFrame(
        [
            {
                "rule_id": 1,
                "rule_code": "R1_HIGH_VALUE",
                "rule_name": "High-Value Unusual Transaction",
                "rule_type": "Rule-Based",
                "severity": "High",
                "rule_description": "Amount >= $250 and (>=3 sigma above card mean OR >=5x card median OR >=99th category pct).",
            },
            {
                "rule_id": 2,
                "rule_code": "R2_VELOCITY_BURST",
                "rule_name": "Short-Interval Velocity Burst",
                "rule_type": "Rule-Based",
                "severity": "High",
                "rule_description": "Amount >= $100 and (<=10 min since prior card tx OR >=3 card txs in sliding 1h window).",
            },
            {
                "rule_id": 3,
                "rule_code": "R3_UNUSUAL_TIME_BEHAVIOR",
                "rule_name": "Late-Night & Cross-Midnight Behavior",
                "rule_type": "Rule-Based",
                "severity": "Critical",
                "rule_description": "Late-night (22:00-03:59) high-risk category spend >= $250 OR cross-midnight 60m burst >= $150.",
            },
            {
                "rule_id": 4,
                "rule_code": "ML_IFOREST",
                "rule_name": "Isolation Forest Anomaly",
                "rule_type": "Machine Learning",
                "severity": "Medium",
                "rule_description": "Unsupervised Isolation Forest outlier on RobustScaled amount, velocity, distance, and cyclical time.",
            },
        ]
    )
    dim_rule.to_csv(DIM_RULE_CSV, index=False)

    # Save bridge_transaction_rule_hits (for Power BI multi-rule slicing)
    rule_col_map = [
        ("rule_high_value", 1),
        ("rule_velocity_burst", 2),
        ("rule_unusual_time_behavior", 3),
        ("is_iforest_outlier", 4),
    ]
    bridge_parts = []
    for col_name, r_id in rule_col_map:
        hit_ids = out.loc[out[col_name] == 1, "transaction_id"]
        bridge_parts.append(pd.DataFrame({"transaction_id": hit_ids, "rule_id": r_id}))
    bridge_df = pd.concat(bridge_parts, ignore_index=True).sort_values(["transaction_id", "rule_id"])
    bridge_df.to_csv(BRIDGE_RULE_HITS_CSV, index=False)

    return out


def run_detection_pipeline() -> pd.DataFrame:
    """Execute cleaning, rule detection, Isolation Forest, and Star Schema export."""
    df_clean = clean_and_engineer_features()
    df_rules = apply_rule_based_detection(df_clean)
    df_ml = apply_isolation_forest(df_rules)
    df_final = build_combined_flags_and_export(df_ml)
    return df_final


if __name__ == "__main__":
    scored = run_detection_pipeline()
    print(f"Scored transactions: {len(scored):,}")
    print(f"Actual fraud: {scored['is_fraud_actual'].sum():,}")
    print(f"Combined flagged: {scored['is_fraud_flagged'].sum():,}")
