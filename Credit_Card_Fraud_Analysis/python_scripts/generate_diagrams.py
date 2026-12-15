"""Render publication-grade ER Diagram and Star Schema PNGs in diagrams/."""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as patches

from config import DIAGRAMS_DIR


def _draw_entity_box(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    lines: list[str],
    header_color: str,
    body_color: str,
) -> None:
    """Draw a clean database table card with header and attribute list."""
    header_h = 0.55
    rect_body = patches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.04,rounding_size=0.12",
        linewidth=1.6,
        edgecolor="#1E293B",
        facecolor=body_color,
    )
    ax.add_patch(rect_body)

    rect_hdr = patches.FancyBboxPatch(
        (x, y + h - header_h),
        w,
        header_h,
        boxstyle="round,pad=0.04,rounding_size=0.10",
        linewidth=1.4,
        edgecolor="#1E293B",
        facecolor=header_color,
    )
    ax.add_patch(rect_hdr)

    ax.text(
        x + w / 2,
        y + h - header_h / 2,
        title,
        ha="center",
        va="center",
        fontsize=10.5,
        fontweight="bold",
        color="white",
    )

    body_text = "\n".join(lines)
    ax.text(
        x + 0.16,
        y + h - header_h - 0.16,
        body_text,
        ha="left",
        va="top",
        fontsize=8.2,
        family="monospace",
        color="#0F172A",
        linespacing=1.32,
    )


def render_star_schema(out_path: Path) -> None:
    """Render the Credit Card Fraud Star Schema architecture diagram."""
    fig, ax = plt.subplots(figsize=(16, 10.5), facecolor="#F8FAFC")
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 10.5)
    ax.axis("off")

    ax.text(
        8.0,
        10.1,
        "Star Schema Data Warehouse Design — Credit Card Fraud Analysis",
        ha="center",
        va="center",
        fontsize=16,
        fontweight="bold",
        color="#0F172A",
    )

    # Center Fact Table
    _draw_entity_box(
        ax,
        5.1,
        3.0,
        5.8,
        4.4,
        "FACT_TRANSACTIONS (Grain: 1 Tx)",
        [
            "PK  transaction_id       NUMBER(12)",
            "UK  trans_num            VARCHAR2(64)",
            "FK  card_id              -> DIM_CARDHOLDER",
            "FK  merchant_id          -> DIM_MERCHANT",
            "FK  date_key             -> DIM_DATE",
            "FK  time_key             -> DIM_TIME",
            "------------------------------------------",
            "    trans_timestamp      TIMESTAMP(0)",
            "    amount               NUMBER(12,2)",
            "    distance_km          NUMBER(10,3)",
            "    mins_since_prev_tx   NUMBER(12,2)",
            "    tx_count_1h / 24h    NUMBER(6)",
            "    crosses_midnight_60m NUMBER(1)",
            "    rule_high_value      NUMBER(1)",
            "    rule_velocity_burst  NUMBER(1)",
            "    rule_unusual_time    NUMBER(1)",
            "    is_iforest_outlier   NUMBER(1)",
            "    anomaly_score        NUMBER(10,6)",
            "    is_fraud_flagged     NUMBER(1)",
            "    is_fraud_actual      NUMBER(1)",
        ],
        header_color="#1E3A8A",
        body_color="#EFF6FF",
    )

    # Left Top: DIM_CARDHOLDER
    _draw_entity_box(
        ax,
        0.4,
        6.2,
        4.0,
        3.2,
        "DIM_CARDHOLDER (965 Rows)",
        [
            "PK  card_id          NUMBER(10)",
            "    cc_num_masked    NUMBER(22,2)",
            "    first_name       VARCHAR2(80)",
            "    last_name        VARCHAR2(80)",
            "    gender           CHAR(1)",
            "    dob              DATE",
            "    job              VARCHAR2(150)",
            "    city / state     VARCHAR2",
            "    zip / city_pop   NUMBER",
            "    home_lat / long  NUMBER(10,6)",
        ],
        header_color="#0F766E",
        body_color="#F0FDFA",
    )

    # Left Bottom: DIM_MERCHANT
    _draw_entity_box(
        ax,
        0.4,
        1.2,
        4.0,
        2.7,
        "DIM_MERCHANT (693 Rows)",
        [
            "PK  merchant_id      NUMBER(10)",
            "UK  merchant         VARCHAR2(200)",
            "    merchant_name    VARCHAR2(200)",
            "    category         VARCHAR2(60)",
            "    merch_lat        NUMBER(10,6)",
            "    merch_long       NUMBER(10,6)",
        ],
        header_color="#0F766E",
        body_color="#F0FDFA",
    )

    # Right Top: DIM_DATE
    _draw_entity_box(
        ax,
        11.6,
        6.4,
        4.0,
        3.0,
        "DIM_DATE (435 Days)",
        [
            "PK  date_key         NUMBER(8)",
            "UK  full_date        DATE",
            "    year / quarter   NUMBER",
            "    month / name     NUMBER/VARCHAR2",
            "    year_month       CHAR(7)",
            "    day_of_week      NUMBER(1)",
            "    day_name         VARCHAR2(15)",
            "    is_weekend       NUMBER(1)",
        ],
        header_color="#0F766E",
        body_color="#F0FDFA",
    )

    # Right Middle: DIM_TIME
    _draw_entity_box(
        ax,
        11.6,
        3.3,
        4.0,
        2.5,
        "DIM_TIME (1,440 Mins)",
        [
            "PK  time_key         NUMBER(4)",
            "    hour_24          NUMBER(2)",
            "    minute_of_hour   NUMBER(2)",
            "    time_hhmm        CHAR(5)",
            "    time_band        VARCHAR2(30)",
            "    is_late_night    NUMBER(1)",
        ],
        header_color="#0F766E",
        body_color="#F0FDFA",
    )

    # Bottom Center/Right: Bridge + DIM_DETECTION_RULE
    _draw_entity_box(
        ax,
        5.5,
        0.4,
        4.4,
        1.8,
        "BRIDGE_TRANSACTION_RULE_HITS",
        [
            "PK,FK  transaction_id  -> FACT_TRANSACTIONS",
            "PK,FK  rule_id         -> DIM_DETECTION_RULE",
            "Resolves N:M multi-rule hits for Power BI",
        ],
        header_color="#B45309",
        body_color="#FFFBEB",
    )

    _draw_entity_box(
        ax,
        11.6,
        0.4,
        4.0,
        2.3,
        "DIM_DETECTION_RULE (4 Rules)",
        [
            "PK  rule_id          NUMBER(5)",
            "UK  rule_code        VARCHAR2(40)",
            "    rule_name        VARCHAR2(100)",
            "    rule_type        VARCHAR2(30)",
            "    severity         VARCHAR2(20)",
        ],
        header_color="#B45309",
        body_color="#FFFBEB",
    )

    # Connectors (1:N relationships)
    arrow_kw = dict(arrowstyle="-|>", lw=1.8, color="#334155")
    ax.annotate("", xy=(5.1, 6.2), xytext=(4.4, 7.6), arrowprops=arrow_kw)
    ax.annotate("", xy=(5.1, 3.8), xytext=(4.4, 2.6), arrowprops=arrow_kw)
    ax.annotate("", xy=(10.9, 6.4), xytext=(11.6, 7.6), arrowprops=arrow_kw)
    ax.annotate("", xy=(10.9, 4.6), xytext=(11.6, 4.6), arrowprops=arrow_kw)
    ax.annotate("", xy=(7.7, 2.2), xytext=(7.7, 3.0), arrowprops=arrow_kw)
    ax.annotate("", xy=(9.9, 1.3), xytext=(11.6, 1.3), arrowprops=arrow_kw)

    ax.text(4.65, 7.15, "1:N", fontsize=9, fontweight="bold", color="#334155")
    ax.text(4.65, 3.35, "1:N", fontsize=9, fontweight="bold", color="#334155")
    ax.text(11.05, 7.15, "1:N", fontsize=9, fontweight="bold", color="#334155")
    ax.text(11.05, 4.8, "1:N", fontsize=9, fontweight="bold", color="#334155")
    ax.text(7.9, 2.55, "1:N", fontsize=9, fontweight="bold", color="#334155")
    ax.text(10.6, 1.5, "N:1", fontsize=9, fontweight="bold", color="#334155")

    plt.tight_layout()
    plt.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close()


def render_er_diagram(out_path: Path) -> None:
    """Render the normalized Entity-Relationship (ER) diagram."""
    fig, ax = plt.subplots(figsize=(15.5, 9.5), facecolor="#FFFFFF")
    ax.set_xlim(0, 15.5)
    ax.set_ylim(0, 9.5)
    ax.axis("off")

    ax.text(
        7.75,
        9.1,
        "Entity-Relationship (ER) Diagram — Credit Card Transaction & Fraud Database",
        ha="center",
        va="center",
        fontsize=15.5,
        fontweight="bold",
        color="#0F172A",
    )

    _draw_entity_box(
        ax,
        0.5,
        5.5,
        4.1,
        2.9,
        "CARDHOLDER (DIM_CARDHOLDER)",
        [
            "PK  card_id         [NUMBER]",
            "    cc_num_masked   [NUMBER]",
            "    first_name      [VARCHAR2]",
            "    last_name       [VARCHAR2]",
            "    gender / dob    [CHAR/DATE]",
            "    city / state    [VARCHAR2]",
            "    home_lat / long [NUMBER]",
        ],
        header_color="#1D4ED8",
        body_color="#EFF6FF",
    )

    _draw_entity_box(
        ax,
        0.5,
        1.2,
        4.1,
        2.6,
        "MERCHANT (DIM_MERCHANT)",
        [
            "PK  merchant_id     [NUMBER]",
            "UK  merchant        [VARCHAR2]",
            "    merchant_name   [VARCHAR2]",
            "    category        [VARCHAR2]",
            "    merch_lat/long  [NUMBER]",
        ],
        header_color="#1D4ED8",
        body_color="#EFF6FF",
    )

    _draw_entity_box(
        ax,
        5.7,
        2.7,
        4.4,
        4.3,
        "TRANSACTION (FACT_TRANSACTIONS)",
        [
            "PK  transaction_id     [NUMBER]",
            "UK  trans_num          [VARCHAR2]",
            "FK  card_id            [NUMBER]",
            "FK  merchant_id        [NUMBER]",
            "FK  date_key           [NUMBER]",
            "FK  time_key           [NUMBER]",
            "    trans_timestamp    [TIMESTAMP]",
            "    amount             [NUMBER]",
            "    mins_since_prev_tx [NUMBER]",
            "    tx_count_1h        [NUMBER]",
            "    crosses_midnight   [NUMBER]",
            "    anomaly_score      [NUMBER]",
            "    is_fraud_flagged   [NUMBER]",
            "    is_fraud_actual    [NUMBER]",
        ],
        header_color="#0F172A",
        body_color="#F8FAFC",
    )

    _draw_entity_box(
        ax,
        11.1,
        6.0,
        3.9,
        2.4,
        "CALENDAR & TIME (DIM_DATE / TIME)",
        [
            "PK  date_key (YYYYMMDD)",
            "    full_date, year_month, is_weekend",
            "PK  time_key (HHMM)",
            "    hour_24, time_band, is_late_night",
        ],
        header_color="#1D4ED8",
        body_color="#EFF6FF",
    )

    _draw_entity_box(
        ax,
        11.1,
        3.2,
        3.9,
        2.0,
        "RULE_HIT (BRIDGE)",
        [
            "PK,FK transaction_id",
            "PK,FK rule_id",
            "Associative join table (N:M)",
        ],
        header_color="#D97706",
        body_color="#FFFBEB",
    )

    _draw_entity_box(
        ax,
        11.1,
        0.7,
        3.9,
        2.0,
        "DETECTION_RULE (DIM)",
        [
            "PK  rule_id",
            "UK  rule_code (R1, R2, R3, ML)",
            "    rule_name, rule_type, severity",
        ],
        header_color="#047857",
        body_color="#ECFDF5",
    )

    line_kw = dict(lw=1.8, color="#475569")
    ax.plot([4.6, 5.7], [6.8, 5.5], **line_kw)
    ax.text(4.85, 6.45, "1       0..N", fontsize=8.5, fontweight="bold", color="#334155")

    ax.plot([4.6, 5.7], [2.5, 3.8], **line_kw)
    ax.text(4.85, 2.85, "1       0..N", fontsize=8.5, fontweight="bold", color="#334155")

    ax.plot([10.1, 11.1], [5.8, 7.0], **line_kw)
    ax.text(10.2, 6.55, "0..N     1", fontsize=8.5, fontweight="bold", color="#334155")

    ax.plot([10.1, 11.1], [4.2, 4.2], **line_kw)
    ax.text(10.2, 4.4, "1      0..N", fontsize=8.5, fontweight="bold", color="#334155")

    ax.plot([13.0, 13.0], [2.7, 3.2], **line_kw)
    ax.text(13.15, 2.9, "1 : 0..N", fontsize=8.5, fontweight="bold", color="#334155")

    plt.tight_layout()
    plt.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close()


if __name__ == "__main__":
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)
    render_er_diagram(DIAGRAMS_DIR / "er_diagram.png")
    render_star_schema(DIAGRAMS_DIR / "star_schema_diagram.png")
    print("Saved er_diagram.png and star_schema_diagram.png")
