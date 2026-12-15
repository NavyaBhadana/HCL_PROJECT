"""End-to-end executable runner for the Credit Card Fraud Analysis pipeline."""

from __future__ import annotations

import json
import time

from data_quality import run_data_quality_audit, write_data_quality_report
from evaluation_and_visuals import evaluate_models, generate_visualizations
from fraud_detection import run_detection_pipeline


def main() -> None:
    t_start = time.perf_counter()
    print("[1/4] Running raw data quality audit...", flush=True)
    audit_metrics = run_data_quality_audit()
    write_data_quality_report(audit_metrics)
    print(f"      Done in {time.perf_counter() - t_start:.1f}s", flush=True)

    t2 = time.perf_counter()
    print("[2/4] Cleaning dataset, fixing midnight/DOB edge cases, and scoring rules + Isolation Forest...", flush=True)
    scored_df = run_detection_pipeline()
    print(f"      Done in {time.perf_counter() - t2:.1f}s", flush=True)

    t3 = time.perf_counter()
    print("[3/4] Computing imbalance-aware evaluation metrics...", flush=True)
    eval_summary = evaluate_models(scored_df)
    print(f"      Done in {time.perf_counter() - t3:.1f}s", flush=True)

    t4 = time.perf_counter()
    print("[4/4] Generating portfolio visualizations...", flush=True)
    generate_visualizations(scored_df, eval_summary)
    print(f"      Done in {time.perf_counter() - t4:.1f}s", flush=True)

    print(f"\nPipeline completed successfully in {time.perf_counter() - t_start:.1f}s!", flush=True)
    print(json.dumps(eval_summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
