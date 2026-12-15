"""Data cleaning, timestamp reconstruction, midnight-safe velocity features, and Star Schema export."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from config import (
    DIM_CARDHOLDER_CSV,
    DIM_DATE_CSV,
    DIM_MERCHANT_CSV,
    DIM_TIME_CSV,
    PROCESSED_DIR,
    RAW_DATA_PATH,
)
from data_quality import parse_dob_with_pivot


def haversine_km(
    lat1: pd.Series | np.ndarray,
    lon1: pd.Series | np.ndarray,
    lat2: pd.Series | np.ndarray,
    lon2: pd.Series | np.ndarray,
) -> np.ndarray:
    """Calculate great-circle distance in kilometers between two lat/long coordinates."""
    r_earth = 6371.0
    lat1_rad, lon1_rad, lat2_rad, lon2_rad = map(np.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(dlon / 2.0) ** 2
    return 2.0 * r_earth * np.arcsin(np.sqrt(a))


def compute_rolling_tx_counts(df: pd.DataFrame, window_seconds: int) -> np.ndarray:
    """Compute inclusive trailing transaction count per card_id within window_seconds (midnight-safe)."""
    counts = np.ones(len(df), dtype=np.int32)
    epoch = df["epoch_seconds"].to_numpy()
    card_ids = df["card_id"].to_numpy()

    # DataFrame must already be sorted by ['card_id', 'epoch_seconds']
    _, start_idx, group_sizes = np.unique(card_ids, return_index=True, return_counts=True)
    order = np.argsort(start_idx)
    for idx in order:
        s = start_idx[idx]
        e = s + group_sizes[idx]
        ts_slice = epoch[s:e]
        left_bounds = np.searchsorted(ts_slice, ts_slice - window_seconds, side="left")
        counts[s:e] = np.arange(group_sizes[idx], dtype=np.int32) - left_bounds + 1
    return counts


def assign_time_band(hour: int) -> str:
    """Map 24-hour value to descriptive banking time band."""
    if 0 <= hour <= 3:
        return "Post-Midnight (00-03)"
    if 4 <= hour <= 7:
        return "Early Morning (04-07)"
    if 8 <= hour <= 11:
        return "Morning (08-11)"
    if 12 <= hour <= 16:
        return "Afternoon (12-16)"
    if 17 <= hour <= 21:
        return "Evening (17-21)"
    return "Late Night (22-23)"


def clean_and_engineer_features(raw_path: Path = RAW_DATA_PATH) -> pd.DataFrame:
    """Load raw CSV, clean anomalies, engineer temporal/velocity/behavioral features, and export dimensions."""
    df = pd.read_csv(raw_path)

    # 1. Drop Excel index & 100%-empty trailing columns
    drop_cols = [c for c in ["Unnamed: 0", "Unnamed: 23", "6006"] if c in df.columns]
    df = df.drop(columns=drop_cols)

    # 2. Trim string columns & normalize merchant prefix
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].astype(str).str.strip()

    df["merchant_name"] = df["merchant"].str.removeprefix("fraud_").str.strip()

    # 3. Reconstruct second-precision timestamp (minute from string + exact seconds from unix_time)
    parsed_min = pd.to_datetime(df["trans_date_trans_time"], format="%m/%d/%y %H:%M")
    df["trans_timestamp"] = parsed_min + pd.to_timedelta(df["unix_time"] % 60, unit="s")
    df["epoch_seconds"] = (
        (df["trans_timestamp"] - pd.Timestamp("1970-01-01")).dt.total_seconds().astype(np.int64)
    )

    # 4. Fix 2-digit DOB century ambiguity and compute cardholder age
    df["dob_date"] = parse_dob_with_pivot(df["dob"])
    df["cardholder_age"] = (
        (df["trans_timestamp"] - df["dob_date"]).dt.days / 365.25
    ).round(1)

    # 5. Build deterministic surrogate card_id (resolving cc_num float precision collisions)
    card_cols = ["cc_num", "first", "last", "dob_date", "zip"]
    df["card_natural_key"] = (
        df["cc_num"].astype(str)
        + "|"
        + df["first"]
        + "|"
        + df["last"]
        + "|"
        + df["dob_date"].dt.strftime("%Y-%m-%d")
        + "|"
        + df["zip"].astype(str)
    )
    unique_cards = (
        df[
            [
                "card_natural_key",
                "cc_num",
                "first",
                "last",
                "gender",
                "dob_date",
                "job",
                "street",
                "city",
                "state",
                "zip",
                "city_pop",
                "lat",
                "long",
            ]
        ]
        .drop_duplicates(subset=["card_natural_key"])
        .sort_values("card_natural_key")
        .reset_index(drop=True)
    )
    unique_cards["card_id"] = np.arange(1, len(unique_cards) + 1, dtype=np.int32)
    card_map = dict(zip(unique_cards["card_natural_key"], unique_cards["card_id"]))
    df["card_id"] = df["card_natural_key"].map(card_map).astype(np.int32)

    # 6. Build deterministic surrogate merchant_id
    unique_merchants = (
        df[["merchant", "merchant_name", "category"]]
        .drop_duplicates(subset=["merchant"])
        .sort_values("merchant")
        .reset_index(drop=True)
    )
    unique_merchants["merchant_id"] = np.arange(1, len(unique_merchants) + 1, dtype=np.int32)
    merch_map = dict(zip(unique_merchants["merchant"], unique_merchants["merchant_id"]))
    df["merchant_id"] = df["merchant"].map(merch_map).astype(np.int32)

    # 7. Standardize amount column & compute geographic distance
    df = df.rename(columns={"amt": "amount", "is_fraud": "is_fraud_actual"})
    df["distance_km"] = np.round(
        haversine_km(df["lat"], df["long"], df["merch_lat"], df["merch_long"]),
        3,
    )

    # 8. Flag near-duplicates (repeat card + merchant + exact amount) without removing fraud signal
    df["is_near_duplicate"] = df.duplicated(
        subset=["card_id", "merchant_id", "amount"], keep=False
    ).astype(np.int8)

    # 9. Sort chronologically per card_id for midnight-safe window & lag calculations
    df = df.sort_values(["card_id", "epoch_seconds", "trans_num"]).reset_index(drop=True)
    df["transaction_id"] = np.arange(1, len(df) + 1, dtype=np.int32)

    prev_ts = df.groupby("card_id")["trans_timestamp"].shift(1)
    next_ts = df.groupby("card_id")["trans_timestamp"].shift(-1)

    df["mins_since_prev_tx"] = np.round(
        (df["trans_timestamp"] - prev_ts).dt.total_seconds() / 60.0, 2
    )
    df["mins_to_next_tx"] = np.round(
        (next_ts - df["trans_timestamp"]).dt.total_seconds() / 60.0, 2
    )

    # Explicit midnight time-boundary crossing flag (prev tx >= 22:00 Day D, curr tx <= 02:59 Day D+1, <= 60 min)
    df["crosses_midnight_60m"] = (
        prev_ts.notnull()
        & (df["trans_timestamp"].dt.floor("D") > prev_ts.dt.floor("D"))
        & (prev_ts.dt.hour >= 22)
        & (df["trans_timestamp"].dt.hour <= 2)
        & (df["mins_since_prev_tx"] <= 60.0)
    ).astype(np.int8)

    # Continuous sliding window transaction counts (1h and 24h)
    df["tx_count_1h"] = compute_rolling_tx_counts(df, window_seconds=3600)
    df["tx_count_24h"] = compute_rolling_tx_counts(df, window_seconds=86400)

    # 10. Calendar & time keys + cyclical hour encoding
    df["date_key"] = df["trans_timestamp"].dt.strftime("%Y%m%d").astype(np.int32)
    df["trans_hour"] = df["trans_timestamp"].dt.hour.astype(np.int8)
    df["trans_minute"] = df["trans_timestamp"].dt.minute.astype(np.int8)
    df["time_key"] = (df["trans_hour"].astype(np.int32) * 100 + df["trans_minute"].astype(np.int32))
    df["hour_sin"] = np.round(np.sin(2.0 * np.pi * df["trans_hour"] / 24.0), 6)
    df["hour_cos"] = np.round(np.cos(2.0 * np.pi * df["trans_hour"] / 24.0), 6)

    # 11. Cardholder & category statistical baselines (for anomaly scoring)
    card_stats = df.groupby("card_id")["amount"].agg(
        card_avg_amt="mean",
        card_std_amt="std",
        card_median_amt="median",
        card_tx_count="count",
    )
    card_stats["card_std_amt"] = card_stats["card_std_amt"].fillna(0.0)
    df = df.merge(card_stats, on="card_id", how="left")

    cat_stats = df.groupby("category")["amount"].agg(
        cat_median_amt="median",
        cat_p95_amt=lambda s: float(np.percentile(s, 95)),
        cat_p99_amt=lambda s: float(np.percentile(s, 99)),
    )
    df = df.merge(cat_stats, on="category", how="left")

    df["amt_zscore_card"] = np.round(
        np.where(
            df["card_std_amt"] > 1e-6,
            (df["amount"] - df["card_avg_amt"]) / df["card_std_amt"],
            0.0,
        ),
        4,
    )
    df["amt_ratio_card_median"] = np.round(
        df["amount"] / np.maximum(df["card_median_amt"], 1.0), 4
    )
    df["amt_ratio_cat_median"] = np.round(
        df["amount"] / np.maximum(df["cat_median_amt"], 1.0), 4
    )
    df["log_amount"] = np.round(np.log1p(df["amount"]), 6)

    # 12. Export Star Schema Dimension Tables
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    dim_cardholder = unique_cards.rename(
        columns={
            "cc_num": "cc_num_masked_float",
            "first": "first_name",
            "last": "last_name",
            "dob_date": "dob",
            "lat": "home_lat",
            "long": "home_long",
        }
    )[
        [
            "card_id",
            "cc_num_masked_float",
            "first_name",
            "last_name",
            "gender",
            "dob",
            "job",
            "street",
            "city",
            "state",
            "zip",
            "city_pop",
            "home_lat",
            "home_long",
        ]
    ]
    dim_cardholder["dob"] = dim_cardholder["dob"].dt.strftime("%Y-%m-%d")
    dim_cardholder.to_csv(DIM_CARDHOLDER_CSV, index=False)

    # Include average merchant coordinates in dim_merchant
    merch_coords = (
        df.groupby("merchant_id")[["merch_lat", "merch_long"]]
        .mean()
        .round(6)
        .reset_index()
    )
    dim_merchant = unique_merchants.merge(merch_coords, on="merchant_id", how="left")[
        ["merchant_id", "merchant", "merchant_name", "category", "merch_lat", "merch_long"]
    ]
    dim_merchant.to_csv(DIM_MERCHANT_CSV, index=False)

    # dim_date
    dates = pd.DataFrame({"full_date": df["trans_timestamp"].dt.floor("D").unique()}).sort_values("full_date")
    dates["date_key"] = dates["full_date"].dt.strftime("%Y%m%d").astype(int)
    dates["year"] = dates["full_date"].dt.year
    dates["quarter"] = dates["full_date"].dt.quarter
    dates["month"] = dates["full_date"].dt.month
    dates["month_name"] = dates["full_date"].dt.strftime("%B")
    dates["year_month"] = dates["full_date"].dt.strftime("%Y-%m")
    dates["day_of_month"] = dates["full_date"].dt.day
    dates["day_of_week"] = dates["full_date"].dt.dayofweek + 1  # 1=Mon .. 7=Sun
    dates["day_name"] = dates["full_date"].dt.strftime("%A")
    dates["is_weekend"] = (dates["day_of_week"] >= 6).astype(int)
    dates["full_date"] = dates["full_date"].dt.strftime("%Y-%m-%d")
    dates[
        [
            "date_key",
            "full_date",
            "year",
            "quarter",
            "month",
            "month_name",
            "year_month",
            "day_of_month",
            "day_of_week",
            "day_name",
            "is_weekend",
        ]
    ].to_csv(DIM_DATE_CSV, index=False)

    # dim_time (all 1,440 minutes of a 24h day for complete Power BI / Oracle FK integrity)
    mins = np.arange(1440)
    hours = mins // 60
    minutes = mins % 60
    dim_time = pd.DataFrame(
        {
            "time_key": hours * 100 + minutes,
            "hour_24": hours,
            "minute_of_hour": minutes,
            "time_hhmm": [f"{h:02d}:{m:02d}" for h, m in zip(hours, minutes)],
            "time_band": [assign_time_band(int(h)) for h in hours],
            "is_late_night": [1 if int(h) in {22, 23, 0, 1, 2, 3} else 0 for h in hours],
        }
    )
    dim_time.to_csv(DIM_TIME_CSV, index=False)

    return df


if __name__ == "__main__":
    cleaned = clean_and_engineer_features()
    print(f"Cleaned & engineered shape: {cleaned.shape}")
    print(f"Midnight-crossing 60m pairs: {cleaned['crosses_midnight_60m'].sum():,}")
    print(f"Near-duplicate rows flagged: {cleaned['is_near_duplicate'].sum():,}")
