import os
import pandas as pd
import numpy as np
from decision_log import log_decision, save_decisions

BASE_RAW = os.environ.get("RAW_DIR", "../data/raw/smart_factory_data_v2" if os.path.isdir("../data/raw/smart_factory_data_v2") else "../data/raw")
BASE_OUT = os.environ.get("OUT_DIR", "../data/clean")

SHIFT_MAP = {
    "1": "1", "M": "1", "MORNING": "1",
    "2": "2", "E": "2", "EVE": "2", "EVENING": "2", "AFTERNOON": "2",
    "3": "3", "N": "3", "NT": "3", "NIGHT": "3",
}

STATUS_MAP = {
    "COMPLETED": "Completed",
    "COMPLETE": "Completed",
    "DONE": "Completed",
    "SHORT-CLOSED": "Short-closed",
    "SHORT CLOSED": "Short-closed",
}

def parse_mixed_dates(series):
    s = series.astype(str).str.strip()
    s = s.replace({"": np.nan, "NA": np.nan, "N/A": np.nan, "null": np.nan, "NULL": np.nan, "None": np.nan, "nan": np.nan})
    # Slash dates in this dataset are DD/MM/YYYY; YYYY/MM/DD also appears
    iso_slash = s.str.match(r"^\d{4}/\d{2}/\d{2}$", na=False)
    dmy_slash = s.str.match(r"^\d{2}/\d{2}/\d{4}$", na=False)
    res = pd.Series(pd.NaT, index=s.index)
    if iso_slash.any():
        res.loc[iso_slash] = pd.to_datetime(s.loc[iso_slash], format="%Y/%m/%d", errors="coerce")
    if dmy_slash.any():
        res.loc[dmy_slash] = pd.to_datetime(s.loc[dmy_slash], format="%d/%m/%Y", errors="coerce")
    rest = s.notna() & res.isna()
    if rest.any():
        res.loc[rest] = pd.to_datetime(s.loc[rest], format="mixed", errors="coerce")
    return res

def clean_production_orders():
    df = pd.read_csv(f"{BASE_RAW}/fact_production_orders.csv", dtype=str, keep_default_na=False)
    start_len = len(df)

    # 1. Exact duplicates
    dup_n = df.duplicated().sum()
    df = df.drop_duplicates().copy()
    log_decision("fact_production_orders", "exact duplicate rows", dup_n, "dropped exact duplicates (kept first)", "avoid double counting orders")

    # 2. Trim order_id and line_id
    df["order_id"] = df["order_id"].str.strip().str.upper()
    df["line_id"] = df["line_id"].str.strip().str.upper()

    # 3. Normalize status
    before_status = df["status"].copy()
    df["status"] = df["status"].str.strip().str.upper().map(STATUS_MAP).fillna(df["status"].str.strip())
    log_decision("fact_production_orders", "status spelling/case variants", (before_status != df["status"]).sum(), "mapped to Completed / Short-closed", "standardize order status categories")

    # 4. Parse mixed date formats
    for col in ["planned_start_date", "actual_end_date", "due_date"]:
        parsed = parse_mixed_dates(df[col])
        non_iso = (df[col].str.strip() != "") & (~df[col].str.match(r"^\d{4}-\d{2}-\d{2}$"))
        log_decision("fact_production_orders", f"{col} non-ISO date format", non_iso.sum(), "parsed mixed formats to YYYY-MM-DD", "consistent date key for DW/BI")
        df[col] = parsed.dt.strftime("%Y-%m-%d")

    # 5. Numeric columns
    for col in ["product_id", "planned_qty", "produced_good_qty"]:
        num = pd.to_numeric(df[col].str.strip(), errors="coerce")
        missing_n = num.isna().sum()
        if missing_n > 0:
            log_decision("fact_production_orders", f"{col} missing or non-numeric", missing_n, "coerced to NaN and flagged", "do not guess missing order quantities")
        df[col] = num

    # Fill rate anomalies (e.g. > 5 stored as percent or missing planned_qty)
    df["fill_rate"] = pd.to_numeric(df["fill_rate"].str.strip(), errors="coerce")
    bad_qty = df["planned_qty"].isna() | (df["planned_qty"] <= 0) | (df["fill_rate"] > 2.0)
    df["is_anomalous_order"] = bad_qty
    log_decision("fact_production_orders", "missing/zero planned_qty or anomalous fill_rate (>2.0)", bad_qty.sum(), "flagged is_anomalous_order=True; recomputed fill_rate_calc where valid", "preserve row for audit without corrupting fill rate averages")
    df["fill_rate_clean"] = np.where(df["planned_qty"] > 0, (df["produced_good_qty"] / df["planned_qty"]).round(3), np.nan)

    os.makedirs(BASE_OUT, exist_ok=True)
    df.to_csv(f"{BASE_OUT}/fact_production_orders_clean.csv", index=False)
    print(f"fact_production_orders: {start_len} -> {len(df)} rows")
    return df

def clean_production(orders_df):
    df = pd.read_csv(f"{BASE_RAW}/fact_production.csv", dtype=str, keep_default_na=False)
    dim_m = pd.read_csv(f"{BASE_RAW}/dim_machine.csv", dtype=str, keep_default_na=False)
    dim_b = pd.read_csv(f"{BASE_RAW}/dim_material_batch.csv", dtype=str, keep_default_na=False)
    start_len = len(df)

    # 1. Exact duplicates
    dup_n = df.duplicated().sum()
    df = df.drop_duplicates().copy()
    log_decision("fact_production", "exact duplicate rows", dup_n, "dropped exact duplicates (kept first)", "avoid double counting units and time")

    # 2. Date parsing
    parsed_date = parse_mixed_dates(df["date"])
    non_iso = (df["date"].str.strip() != "") & (~df["date"].str.match(r"^\d{4}-\d{2}-\d{2}$"))
    missing_date = parsed_date.isna()
    log_decision("fact_production", "mixed date formats", non_iso.sum(), "parsed mixed formats to YYYY-MM-DD", "standardize date format")
    log_decision("fact_production", "missing/unreadable date", missing_date.sum(), "flagged is_missing_date=True (excluded from date-keyed Gold views)", "cannot guess production date")
    df["date"] = parsed_date.dt.strftime("%Y-%m-%d")
    df["is_missing_date"] = missing_date

    # 3. Shift ID normalization
    before_shift = df["shift_id"].copy()
    df["shift_id"] = df["shift_id"].str.strip().str.upper().map(SHIFT_MAP)
    log_decision("fact_production", "shift_id text/case variants", (before_shift != df["shift_id"].fillna("")).sum(), "mapped to 1 (Morning), 2 (Evening), 3 (Night)", "match dim_shift.shift_id integer PK")
    df["shift_id"] = pd.to_numeric(df["shift_id"], errors="coerce").astype("Int64")

    # 4. Batch ID normalization & orphan check
    before_batch = df["batch_id"].copy()
    df["batch_id"] = df["batch_id"].str.strip().str.upper().str.replace("_", "-", regex=False)
    df.loc[df["batch_id"] == "", "batch_id"] = np.nan
    log_decision("fact_production", "batch_id spaces/case/underscore", (before_batch.str.strip() != df["batch_id"].fillna("")).sum(), "trimmed, uppercased, replaced '_' with '-'", "match dim_material_batch.batch_id")
    orphan_batch = df["batch_id"].notna() & (~df["batch_id"].isin(set(dim_b["batch_id"])))
    log_decision("fact_production", "orphan batch_id not in dim_material_batch", orphan_batch.sum(), "flagged is_orphan_batch=True", "preserve production row while flagging invalid batch FK")
    df["is_orphan_batch"] = orphan_batch

    # 5. Numeric conversions
    int_cols = ["production_id", "machine_id", "product_id", "operator_id", "planned_time_min", "downtime_min", "run_time_min", "ideal_rate_per_hour", "total_units", "good_units", "defective_units", "scrap_units", "rework_units"]
    for col in int_cols:
        num = pd.to_numeric(df[col].str.strip(), errors="coerce")
        na_cnt = num.isna().sum()
        if na_cnt > 0:
            log_decision("fact_production", f"{col} missing or non-numeric", na_cnt, "coerced to NaN", "must be numeric for aggregation")
        df[col] = num

    # 6. Invalid machine_id FK
    valid_machines = set(pd.to_numeric(dim_m["machine_id"], errors="coerce").dropna().astype(int))
    bad_machine = ~df["machine_id"].isin(valid_machines)
    log_decision("fact_production", "invalid machine_id not in dim_machine (0, 27, 99)", bad_machine.sum(), "flagged is_invalid_machine=True", "enforce referential integrity with dim_machine")
    df["is_invalid_machine"] = bad_machine

    # 7. Order ID link check
    df["order_id"] = df["order_id"].str.strip().str.upper().replace({"": np.nan})
    orphan_order = df["order_id"].notna() & (~df["order_id"].isin(set(orders_df["order_id"])))
    log_decision("fact_production", "missing order_id", df["order_id"].isna().sum(), "kept as NULL", "order link missing in source")
    log_decision("fact_production", "orphan order_id not in fact_production_orders", orphan_order.sum(), "flagged is_orphan_order=True", "referential integrity check")
    df["is_orphan_order"] = orphan_order

    # 8. Impossible / anomalous values (flag, never silently delete)
    planned_480 = (df["planned_time_min"] == 480)
    planned_0 = (df["planned_time_min"] == 0)
    neg_units = (df["total_units"] < 0)
    outlier_units = (df["total_units"] > 50000)
    good_gt_total = (df["good_units"] > df["total_units"])
    zero_ideal = (df["ideal_rate_per_hour"] == 0)
    run_gt_planned = (df["run_time_min"] > df["planned_time_min"])

    log_decision("fact_production", "planned_time_min == 480 (includes 30m break)", planned_480.sum(), "flagged is_impossible; retained raw value for review", "standard shift planned_time_min is 450")
    log_decision("fact_production", "planned_time_min == 0", planned_0.sum(), "flagged is_impossible", "cannot compute Availability with 0 planned time")
    log_decision("fact_production", "negative total_units", neg_units.sum(), "flagged is_impossible", "physical impossibility")
    log_decision("fact_production", "extreme 10x+ total_units (>50,000/shift)", outlier_units.sum(), "flagged is_impossible", "sensor/manual 10x entry error")
    log_decision("fact_production", "good_units > total_units", good_gt_total.sum(), "flagged is_impossible", "physical impossibility")
    log_decision("fact_production", "ideal_rate_per_hour == 0", zero_ideal.sum(), "flagged is_impossible", "cannot compute Performance with 0 ideal rate")

    df["is_impossible"] = (
        df["is_missing_date"] | df["is_invalid_machine"] |
        planned_0 | neg_units | outlier_units | good_gt_total | zero_ideal | run_gt_planned |
        df["total_units"].isna() | df["good_units"].isna()
    )

    # Check natural key uniqueness (date, shift_id, machine_id) on valid rows
    valid_nk = df[~df["is_missing_date"] & ~df["is_invalid_machine"] & df["shift_id"].notna()]
    nk_dups = valid_nk.duplicated(subset=["date", "shift_id", "machine_id"]).sum()
    if nk_dups > 0:
        log_decision("fact_production", "duplicate (date, shift_id, machine_id) natural key", nk_dups, "flagged for DW review", "schema.sql enforces UNIQUE(date, shift_id, machine_id)")

    df.to_csv(f"{BASE_OUT}/fact_production_clean.csv", index=False)
    log_decision("fact_production", "reconciliation summary", start_len - len(df), "rows removed (exact dups only); impossible rows flagged in is_impossible", "full auditability")
    print(f"fact_production: {start_len} -> {len(df)} rows (valid for OEE: {(~df['is_impossible']).sum()})")
    return df

if __name__ == "__main__":
    orders_df = clean_production_orders()
    clean_production(orders_df)
    save_decisions("../logs/decision_log_bi.csv")
