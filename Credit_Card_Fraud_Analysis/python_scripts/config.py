"""Central configuration for the Credit Card Fraud Analysis pipeline."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DATA_PATH = BASE_DIR / "dataset" / "raw" / "fraudTrain.csv"
PROCESSED_DIR = BASE_DIR / "dataset" / "processed"
REPORTS_DIR = BASE_DIR / "reports"
SCREENSHOTS_DIR = BASE_DIR / "screenshots"
DIAGRAMS_DIR = BASE_DIR / "diagrams"

# Processed output files (Star Schema + Analytical Flat Table for Power BI / Oracle SQL)
CLEANED_TRANSACTIONS_CSV = PROCESSED_DIR / "transactions_scored.csv"
DIM_CARDHOLDER_CSV = PROCESSED_DIR / "dim_cardholder.csv"
DIM_MERCHANT_CSV = PROCESSED_DIR / "dim_merchant.csv"
DIM_DATE_CSV = PROCESSED_DIR / "dim_date.csv"
DIM_TIME_CSV = PROCESSED_DIR / "dim_time.csv"
DIM_RULE_CSV = PROCESSED_DIR / "dim_detection_rule.csv"
FACT_TRANSACTIONS_CSV = PROCESSED_DIR / "fact_transactions.csv"
BRIDGE_RULE_HITS_CSV = PROCESSED_DIR / "bridge_transaction_rule_hits.csv"

# Rule 1: High-value unusual transactions (cardholder & category baseline)
HIGH_VALUE_Z_THRESHOLD = 3.0
HIGH_VALUE_MEDIAN_MULTIPLIER = 5.0
HIGH_VALUE_MIN_AMOUNT = 250.0

# Rule 2: Short-interval velocity bursts (midnight-safe continuous timestamps)
VELOCITY_WINDOW_MINUTES = 10.0
VELOCITY_1H_COUNT_THRESHOLD = 3
VELOCITY_MIN_AMOUNT = 100.0

# Rule 3: Unusual late-night / cross-midnight high-risk behavior
LATE_NIGHT_HOURS = {22, 23, 0, 1, 2, 3}
HIGH_RISK_CATEGORIES = {"shopping_net", "misc_net", "grocery_pos", "shopping_pos"}
UNUSUAL_NIGHT_MIN_AMOUNT = 250.0
CROSS_MIDNIGHT_MIN_AMOUNT = 150.0

# Isolation Forest parameters
IFOREST_CONTAMINATION = 0.008
IFOREST_N_ESTIMATORS = 100
IFOREST_MAX_SAMPLES = 16384
IFOREST_RANDOM_STATE = 42
