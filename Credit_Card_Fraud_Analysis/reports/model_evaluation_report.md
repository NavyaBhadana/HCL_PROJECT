# Model Evaluation Report — Imbalance-Aware Fraud Detection

**Dataset:** `fraudTrain.csv` (`1,048,575` transactions | `6,006` actual frauds | `0.5728%` positive class | `173.59 : 1` imbalance ratio)

---

## 1. Why Imbalance-Aware Metrics Matter

With a **0.5728%** fraud prevalence, a trivial classifier that predicts *Legitimate* for every transaction achieves **99.43% accuracy** while catching **0%** of fraud. Therefore, evaluation focuses on:
- **True Positives (TP), False Positives (FP), False Negatives (FN), True Negatives (TN)**
- **Precision** ($\frac{TP}{TP + FP}$) — alert quality and analyst investigation efficiency
- **Recall / Fraud Detection Rate** ($\frac{TP}{TP + FN}$) — share of real fraud intercepted
- **F1 Score** — harmonic mean of Precision and Recall
- **False Positive Rate (FPR)** ($\frac{FP}{FP + TN}$) — customer friction rate on legitimate transactions
- **PR-AUC (Average Precision)** — area under the Precision-Recall curve compared against the random baseline (`0.005728`)
- **Lift over Baseline** — `Precision / 0.005728`

---

## 2. Detector-by-Detector Comparison

| Detector | Flagged | Flag Rate | TP | FP | FN | TN | Precision | Recall | F1 Score | FPR | Lift |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **R1: High-Value Unusual Tx** | 29,685 | 2.8310% | 4,076 | 25,609 | 1,930 | 1,016,960 | 13.73% | 67.87% | 0.2284 | 2.4563% | 23.97x |
| **R2: Short-Interval Velocity** | 9,364 | 0.8930% | 1,070 | 8,294 | 4,936 | 1,034,275 | 11.43% | 17.82% | 0.1392 | 0.7955% | 19.95x |
| **R3: Late-Night / Midnight Behavior** | 7,283 | 0.6946% | 3,542 | 3,741 | 2,464 | 1,038,828 | **48.63%** | 58.97% | **0.5331** | **0.3588%** | **84.91x** |
| **ML: Isolation Forest** | 8,389 | 0.8000% | 2,125 | 6,264 | 3,881 | 1,036,305 | 25.33% | 35.38% | 0.2952 | 0.6008% | 44.22x |
| **Combined Hybrid Fraud Flag** | **13,262** | **1.2648%** | **3,939** | **9,323** | **2,067** | **1,033,246** | **29.70%** | **65.58%** | **0.4089** | **0.8942%** | **51.86x** |

---

## 3. Threshold-Free Ranking Metrics (ROC-AUC & PR-AUC)

| Continuous Risk Score | ROC-AUC | PR-AUC | Random PR Baseline | PR-AUC Gain vs. Random |
|---|---:|---:|---:|---:|
| **Isolation Forest Anomaly Score** | 0.9155 | 0.1444 | 0.005728 | 25.2x |
| **Combined Hybrid Risk Score** | **0.9280** | **0.4322** | 0.005728 | **75.5x** |

---

## 4. Midnight Time-Boundary Evaluation

Using continuous epoch timestamps rather than calendar-date partitions or naive clock subtraction:
- **Consecutive Cross-Midnight Bursts (`<= 60 min`, `22:xx–23:xx` -> `00:xx–02:xx`):** `2,752` transactions
- **Actual Fraud Cases in Cross-Midnight Bursts:** `104` (`3.78%` fraud rate — **6.6x** higher than overall baseline)
- **Flagged by Hybrid Engine:** `354` transactions
- **Cross-Midnight Fraud Recall:** **75.96%**
