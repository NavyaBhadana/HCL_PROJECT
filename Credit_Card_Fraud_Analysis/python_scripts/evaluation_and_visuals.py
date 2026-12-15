"""Imbalance-aware fraud model evaluation and publication-grade visualization suite."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)

from config import CLEANED_TRANSACTIONS_CSV, REPORTS_DIR, SCREENSHOTS_DIR


def compute_binary_metrics(y_true: np.ndarray, y_pred: np.ndarray, name: str) -> dict[str, Any]:
    """Compute confusion matrix and imbalance-aware classification metrics."""
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    precision = float(precision_score(y_true, y_pred, zero_division=0))
    recall = float(recall_score(y_true, y_pred, zero_division=0))
    f1 = float(f1_score(y_true, y_pred, zero_division=0))
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    flagged = int(tp + fp)
    flag_rate = float(flagged / len(y_true) * 100.0)
    lift = float(precision / max(float(y_true.mean()), 1e-9))

    return {
        "detector": name,
        "flagged_count": flagged,
        "flag_rate_pct": round(flag_rate, 4),
        "tp": int(tp),
        "fp": int(fp),
        "fn": int(fn),
        "tn": int(tn),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "false_positive_rate": round(fpr, 6),
        "lift_over_baseline": round(lift, 2),
    }


def evaluate_models(df: pd.DataFrame, reports_dir: Path = REPORTS_DIR) -> dict[str, Any]:
    """Evaluate individual rules, Isolation Forest, and combined hybrid detector."""
    y_true = df["is_fraud_actual"].to_numpy(dtype=np.int8)

    detectors = [
        ("R1: High-Value Unusual Tx", df["rule_high_value"].to_numpy(dtype=np.int8)),
        ("R2: Short-Interval Velocity", df["rule_velocity_burst"].to_numpy(dtype=np.int8)),
        ("R3: Late-Night / Midnight Behavior", df["rule_unusual_time_behavior"].to_numpy(dtype=np.int8)),
        ("ML: Isolation Forest", df["is_iforest_outlier"].to_numpy(dtype=np.int8)),
        ("Combined Hybrid Fraud Flag", df["is_fraud_flagged"].to_numpy(dtype=np.int8)),
    ]

    results = [compute_binary_metrics(y_true, preds, label) for label, preds in detectors]

    # Continuous ranking scores for threshold-free imbalance evaluation
    iforest_scores = df["anomaly_score"].to_numpy(dtype=np.float64)
    norm_iforest = (iforest_scores - iforest_scores.min()) / max(
        iforest_scores.max() - iforest_scores.min(), 1e-9
    )
    hybrid_score = (
        df["rule_unusual_time_behavior"].to_numpy() * 2.0
        + df["rule_high_value"].to_numpy() * 1.0
        + df["rule_velocity_burst"].to_numpy() * 1.0
        + norm_iforest
    )

    iforest_roc_auc = float(roc_auc_score(y_true, iforest_scores))
    iforest_pr_auc = float(average_precision_score(y_true, iforest_scores))
    hybrid_roc_auc = float(roc_auc_score(y_true, hybrid_score))
    hybrid_pr_auc = float(average_precision_score(y_true, hybrid_score))
    baseline_pr_auc = float(y_true.mean())

    midnight_df = df[df["crosses_midnight_60m"] == 1]
    midnight_stats = {
        "cross_midnight_60m_total": int(len(midnight_df)),
        "cross_midnight_60m_actual_fraud": int(midnight_df["is_fraud_actual"].sum()),
        "cross_midnight_60m_flagged": int(midnight_df["is_fraud_flagged"].sum()),
        "cross_midnight_60m_recall": round(
            float(
                midnight_df.loc[midnight_df["is_fraud_actual"] == 1, "is_fraud_flagged"].mean()
            )
            if midnight_df["is_fraud_actual"].sum() > 0
            else 0.0,
            4,
        ),
    }

    summary = {
        "total_transactions": int(len(df)),
        "total_actual_fraud": int(y_true.sum()),
        "baseline_fraud_rate": round(baseline_pr_auc, 6),
        "detector_metrics": results,
        "ranking_metrics": {
            "isolation_forest_roc_auc": round(iforest_roc_auc, 4),
            "isolation_forest_pr_auc": round(iforest_pr_auc, 4),
            "hybrid_score_roc_auc": round(hybrid_roc_auc, 4),
            "hybrid_score_pr_auc": round(hybrid_pr_auc, 4),
            "random_baseline_pr_auc": round(baseline_pr_auc, 6),
        },
        "midnight_boundary_evaluation": midnight_stats,
    }

    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "model_evaluation_metrics.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


def generate_visualizations(
    df: pd.DataFrame,
    eval_summary: dict[str, Any],
    out_dir: Path = SCREENSHOTS_DIR,
) -> None:
    """Create crisp analytical charts and an executive dashboard preview from real data."""
    out_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", context="notebook")

    # 1. Class Imbalance & Log-Amount Distribution
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    counts = df["is_fraud_actual"].value_counts().sort_index()
    bars = axes[0].bar(
        ["Legitimate (0)", "Actual Fraud (1)"],
        counts.values,
        color=["#2B5B84", "#D9483B"],
        width=0.55,
    )
    axes[0].set_yscale("log")
    axes[0].set_title("Extreme Class Imbalance (Log Scale)", fontweight="bold")
    axes[0].set_ylabel("Transaction Count (Log Scale)")
    for bar, val in zip(bars, counts.values):
        pct = val / len(df) * 100
        axes[0].text(
            bar.get_x() + bar.get_width() / 2,
            val * 1.15,
            f"{val:,}\n({pct:.2f}%)",
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
        )

    legit_amt = df.loc[df["is_fraud_actual"] == 0, "amount"].clip(upper=2000)
    fraud_amt = df.loc[df["is_fraud_actual"] == 1, "amount"].clip(upper=2000)
    axes[1].hist(legit_amt, bins=50, density=True, alpha=0.55, color="#2B5B84", label="Legitimate")
    axes[1].hist(fraud_amt, bins=50, density=True, alpha=0.65, color="#D9483B", label="Actual Fraud")
    axes[1].axvline(250, color="#111111", linestyle="--", linewidth=1.4, label="Rule Threshold ($250)")
    axes[1].set_title("Transaction Amount Density (Clipped at $2,000)", fontweight="bold")
    axes[1].set_xlabel("Transaction Amount ($)")
    axes[1].set_ylabel("Probability Density")
    axes[1].legend()
    plt.tight_layout()
    plt.savefig(out_dir / "01_class_imbalance_and_amount_dist.png", dpi=160)
    plt.close()

    # 2. Hourly Fraud Trend Across Midnight Boundary (ordered 12:00 -> 23:00 -> 00:00 -> 11:00)
    hour_order = list(range(12, 24)) + list(range(0, 12))
    hourly = (
        df.groupby("trans_hour")
        .agg(
            total_tx=("transaction_id", "count"),
            actual_fraud=("is_fraud_actual", "sum"),
            flagged=("is_fraud_flagged", "sum"),
        )
        .reindex(hour_order)
    )
    hourly["fraud_rate_pct"] = hourly["actual_fraud"] / hourly["total_tx"] * 100.0
    x_labels = [f"{h:02d}:00" for h in hour_order]

    fig, ax1 = plt.subplots(figsize=(13, 5))
    x_pos = np.arange(len(hour_order))
    ax1.bar(x_pos - 0.18, hourly["actual_fraud"], width=0.36, color="#D9483B", label="Actual Fraud Count")
    ax1.bar(x_pos + 0.18, hourly["flagged"], width=0.36, color="#F2A900", label="Flagged Count")
    ax1.axvline(11.5, color="#1F2937", linestyle="--", linewidth=1.8)
    ax1.text(11.65, hourly["flagged"].max() * 0.92, "Midnight Boundary (00:00)", fontsize=10, fontweight="bold")
    ax1.set_xticks(x_pos)
    ax1.set_xticklabels(x_labels, rotation=45)
    ax1.set_ylabel("Fraud / Flagged Transaction Count")
    ax1.set_title("Fraud Volume & Rate Centered Across the Midnight Boundary (12:00 -> 11:00)", fontweight="bold")

    ax2 = ax1.twinx()
    ax2.plot(x_pos, hourly["fraud_rate_pct"], color="#1D4ED8", marker="o", linewidth=2.2, label="Actual Fraud Rate (%)")
    ax2.set_ylabel("Actual Fraud Rate (%)", color="#1D4ED8")
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left")
    plt.tight_layout()
    plt.savefig(out_dir / "02_hourly_fraud_and_midnight_boundary.png", dpi=160)
    plt.close()

    # 3. Category Fraud Risk Profile
    cat_df = (
        df.groupby("category")
        .agg(total=("transaction_id", "count"), frauds=("is_fraud_actual", "sum"))
        .assign(fraud_pct=lambda x: x["frauds"] / x["total"] * 100.0)
        .sort_values("fraud_pct", ascending=True)
    )
    fig, ax = plt.subplots(figsize=(11, 6))
    colors = ["#D9483B" if v >= 0.7 else "#2B5B84" for v in cat_df["fraud_pct"]]
    bars = ax.barh(cat_df.index, cat_df["fraud_pct"], color=colors)
    ax.set_title("Actual Fraud Rate (%) by Merchant Category", fontweight="bold")
    ax.set_xlabel("Fraud Rate (%)")
    for bar, (_, row) in zip(bars, cat_df.iterrows()):
        ax.text(
            bar.get_width() + 0.03,
            bar.get_y() + bar.get_height() / 2,
            f"{row['fraud_pct']:.2f}% ({int(row['frauds']):,} frauds)",
            va="center",
            fontsize=9,
        )
    ax.set_xlim(0, cat_df["fraud_pct"].max() * 1.28)
    plt.tight_layout()
    plt.savefig(out_dir / "03_category_fraud_risk_profile.png", dpi=160)
    plt.close()

    # 4. Model Evaluation: Confusion Matrix & Precision-Recall Curve
    hybrid_metrics = next(
        m for m in eval_summary["detector_metrics"] if m["detector"] == "Combined Hybrid Fraud Flag"
    )
    cm = np.array([[hybrid_metrics["tn"], hybrid_metrics["fp"]], [hybrid_metrics["fn"], hybrid_metrics["tp"]]])

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    sns.heatmap(
        cm,
        annot=True,
        fmt=",",
        cmap="Blues",
        xticklabels=["Predicted Legit", "Predicted Fraud"],
        yticklabels=["Actual Legit", "Actual Fraud"],
        ax=axes[0],
        cbar=False,
        annot_kws={"size": 12, "weight": "bold"},
    )
    axes[0].set_title(
        f"Combined Hybrid Confusion Matrix\n(Precision={hybrid_metrics['precision']:.1%}, Recall={hybrid_metrics['recall']:.1%}, F1={hybrid_metrics['f1_score']:.3f})",
        fontweight="bold",
    )

    y_true = df["is_fraud_actual"].to_numpy()
    iforest_scores = df["anomaly_score"].to_numpy()
    norm_iso = (iforest_scores - iforest_scores.min()) / max(iforest_scores.max() - iforest_scores.min(), 1e-9)
    hybrid_score = (
        df["rule_unusual_time_behavior"].to_numpy() * 2.0
        + df["rule_high_value"].to_numpy() * 1.0
        + df["rule_velocity_burst"].to_numpy() * 1.0
        + norm_iso
    )
    p_iso, r_iso, _ = precision_recall_curve(y_true, iforest_scores)
    p_hyb, r_hyb, _ = precision_recall_curve(y_true, hybrid_score)

    rm = eval_summary["ranking_metrics"]
    axes[1].plot(r_hyb, p_hyb, color="#D9483B", linewidth=2.2, label=f"Hybrid Score (PR-AUC = {rm['hybrid_score_pr_auc']:.3f})")
    axes[1].plot(r_iso, p_iso, color="#2B5B84", linewidth=2.0, label=f"Isolation Forest (PR-AUC = {rm['isolation_forest_pr_auc']:.3f})")
    axes[1].axhline(rm["random_baseline_pr_auc"], color="#6B7280", linestyle="--", label=f"Random Baseline ({rm['random_baseline_pr_auc']:.4f})")
    axes[1].set_title("Precision-Recall Curve (Imbalanced Fraud Evaluation)", fontweight="bold")
    axes[1].set_xlabel("Recall (Fraud Detection Rate)")
    axes[1].set_ylabel("Precision")
    axes[1].legend(loc="upper right")
    plt.tight_layout()
    plt.savefig(out_dir / "04_model_evaluation_confusion_pr_curve.png", dpi=160)
    plt.close()

    # 5. Rule & Model Performance Comparison
    perf_df = pd.DataFrame(eval_summary["detector_metrics"])
    short_names = [
        "R1:\nHigh Value",
        "R2:\nVelocity",
        "R3:\nNight/Midnight",
        "ML:\nIso Forest",
        "Combined\nHybrid",
    ]
    x = np.arange(len(perf_df))
    w = 0.25
    fig, ax = plt.subplots(figsize=(12, 5.5))
    ax.bar(x - w, perf_df["precision"] * 100, width=w, color="#2B5B84", label="Precision (%)")
    ax.bar(x, perf_df["recall"] * 100, width=w, color="#D9483B", label="Recall (%)")
    ax.bar(x + w, perf_df["f1_score"] * 100, width=w, color="#10B981", label="F1 Score (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(short_names, fontweight="bold")
    ax.set_ylabel("Score (%)")
    ax.set_title("Detector Comparison: Precision vs. Recall vs. F1 Score", fontweight="bold")
    ax.legend()
    for i, row in perf_df.iterrows():
        ax.text(i - w, row["precision"] * 100 + 1, f"{row['precision']*100:.1f}%", ha="center", fontsize=8)
        ax.text(i, row["recall"] * 100 + 1, f"{row['recall']*100:.1f}%", ha="center", fontsize=8)
        ax.text(i + w, row["f1_score"] * 100 + 1, f"{row['f1_score']*100:.1f}%", ha="center", fontsize=8)
    ax.set_ylim(0, max((perf_df[["precision", "recall", "f1_score"]].max().max() * 100) + 12, 75))
    plt.tight_layout()
    plt.savefig(out_dir / "05_rule_performance_comparison.png", dpi=160)
    plt.close()

    # 6. Power BI Executive Dashboard Preview (rendered directly from actual pipeline data)
    fig = plt.figure(figsize=(16, 9.5), facecolor="#F3F4F6")
    gs = gridspec.GridSpec(3, 4, figure=fig, height_ratios=[0.75, 1.55, 1.55], hspace=0.45, wspace=0.48)
    fig.suptitle(
        "Credit Card Transaction & Fraud Pattern Analysis — Executive Dashboard Preview",
        fontsize=17,
        fontweight="bold",
        color="#111827",
        y=0.97,
    )

    kpis = [
        ("Total Transactions", f"{eval_summary['total_transactions']:,}", "#1E3A8A"),
        ("Actual Fraud Tx", f"{eval_summary['total_actual_fraud']:,} ({eval_summary['baseline_fraud_rate']*100:.2f}%)", "#B91C1C"),
        ("Flagged Tx (Hybrid)", f"{hybrid_metrics['flagged_count']:,} (TP: {hybrid_metrics['tp']:,})", "#D97706"),
        (
            "Recall / Precision / FPR",
            f"{hybrid_metrics['recall']*100:.1f}% | {hybrid_metrics['precision']*100:.1f}% | {hybrid_metrics['false_positive_rate']*100:.2f}%",
            "#047857",
        ),
    ]
    for col_idx, (title, value, color) in enumerate(kpis):
        ax_k = fig.add_subplot(gs[0, col_idx])
        ax_k.set_facecolor("white")
        for spine in ax_k.spines.values():
            spine.set_edgecolor("#D1D5DB")
        ax_k.set_xticks([])
        ax_k.set_yticks([])
        ax_k.text(0.06, 0.70, title, fontsize=10, color="#6B7280", fontweight="bold")
        ax_k.text(0.06, 0.25, value, fontsize=13.5, color=color, fontweight="bold")

    # Panel 2A: Monthly Actual vs Flagged Fraud Trend
    ax_m = fig.add_subplot(gs[1, :2])
    df["year_month"] = df["trans_timestamp"].dt.strftime("%Y-%m")
    monthly = df.groupby("year_month").agg(
        actual=("is_fraud_actual", "sum"),
        flagged=("is_fraud_flagged", "sum"),
    )
    mx = np.arange(len(monthly))
    ax_m.plot(mx, monthly["actual"], marker="o", color="#DC2626", linewidth=2.2, label="Actual Fraud")
    ax_m.plot(mx, monthly["flagged"], marker="s", color="#2563EB", linewidth=2.0, label="Flagged Fraud")
    ax_m.set_xticks(mx)
    ax_m.set_xticklabels(monthly.index, rotation=35, fontsize=8.5)
    ax_m.set_title("Monthly Actual vs. Flagged Fraud Trend", fontweight="bold")
    ax_m.legend(fontsize=9)

    # Panel 2B: Rule-wise Flagged & TP Breakdown
    ax_r = fig.add_subplot(gs[1, 2:])
    rule_only = perf_df.iloc[:4]
    rx = np.arange(len(rule_only))
    ax_r.bar(rx - 0.18, rule_only["flagged_count"], width=0.36, color="#60A5FA", label="Total Flagged")
    ax_r.bar(rx + 0.18, rule_only["tp"], width=0.36, color="#DC2626", label="True Positives")
    ax_r.set_xticks(rx)
    ax_r.set_xticklabels(["R1 High Val", "R2 Velocity", "R3 Night/Mid", "ML IsoForest"], fontsize=9)
    ax_r.set_title("Rule-wise Flagged vs. Confirmed Fraud (TP)", fontweight="bold")
    ax_r.legend(fontsize=9)

    # Panel 3A: Hourly Fraud Rate Pattern
    ax_h = fig.add_subplot(gs[2, :2])
    ax_h.bar(np.arange(24), df.groupby("trans_hour")["is_fraud_actual"].mean() * 100, color="#DC2626", alpha=0.85)
    ax_h.set_xticks(np.arange(0, 24, 2))
    ax_h.set_xticklabels([f"{h:02d}:00" for h in range(0, 24, 2)], fontsize=8.5)
    ax_h.set_title("Fraud Rate (%) by Hour of Day (Midnight Peak)", fontweight="bold")
    ax_h.set_ylabel("Fraud %")

    # Panel 3B: Evaluation Outcome Breakdown (TP / FP / FN) & Amount Mean
    ax_o = fig.add_subplot(gs[2, 2:])
    amt_comp = df.groupby("eval_outcome")["amount"].mean().reindex(["True Positive", "False Negative", "False Positive", "True Negative"])
    ax_o.barh(amt_comp.index, amt_comp.values, color=["#059669", "#F59E0B", "#EF4444", "#3B82F6"])
    ax_o.set_title("Average Transaction Amount ($) by Outcome", fontweight="bold")
    ax_o.set_xlabel("Avg Amount ($)")
    for i, v in enumerate(amt_comp.values):
        ax_o.text(v + 8, i, f"${v:,.2f}", va="center", fontsize=9)
    ax_o.set_xlim(0, amt_comp.max() * 1.22)

    plt.savefig(out_dir / "06_powerbi_executive_dashboard_preview.png", dpi=160, bbox_inches="tight")
    plt.close()


if __name__ == "__main__":
    scored_df = pd.read_csv(CLEANED_TRANSACTIONS_CSV, parse_dates=["trans_timestamp"])
    summary = evaluate_models(scored_df)
    generate_visualizations(scored_df, summary)
    print(json.dumps(summary, indent=2))
