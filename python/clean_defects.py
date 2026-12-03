import os
import pandas as pd
import numpy as np
from decision_log import log_decision, save_decisions

BASE_RAW = os.environ.get("RAW_DIR", "../data/raw/smart_factory_data_v2" if os.path.isdir("../data/raw/smart_factory_data_v2") else "../data/raw")
BASE_OUT = os.environ.get("OUT_DIR", "../data/clean")

DISPOSITION_MAP = {
    "SCRAP": "Scrap",
    "SCRAPPED": "Scrap",
    "REWORK": "Rework",
    "RWK": "Rework",
    "RE-WORK": "Rework",
}

def extract_number(series):
    s = series.astype(str).str.strip()
    s = s.str.replace("$", "", regex=False).str.replace(",", ".", regex=False)
    extracted = s.str.extract(r"(-?\d+(?:\.\d+)?)")[0]
    return pd.to_numeric(extracted, errors="coerce")

def clean_defects():
    df = pd.read_csv(f"{BASE_RAW}/fact_defects.csv", dtype=str, keep_default_na=False)
    prod = pd.read_csv(f"{BASE_OUT}/fact_production_clean.csv", dtype=str, keep_default_na=False)
    dim_d = pd.read_csv(f"{BASE_RAW}/dim_defect_type.csv", dtype=str, keep_default_na=False)
    dim_p = pd.read_csv(f"{BASE_RAW}/dim_product.csv", dtype=str, keep_default_na=False)
    dim_m = pd.read_csv(f"{BASE_RAW}/dim_machine.csv", dtype=str, keep_default_na=False)
    start_len = len(df)

    # 1. Exact duplicates
    dup_n = df.duplicated().sum()
    df = df.drop_duplicates().copy()
    log_decision("fact_defects", "exact duplicate rows", dup_n, "dropped exact duplicates (kept first)", "avoid double counting defect qty and COPQ")

    # 2. Disposition standardization
    before_disp = df["disposition"].copy()
    df["disposition"] = df["disposition"].str.strip().str.upper().map(DISPOSITION_MAP).fillna(df["disposition"].str.strip())
    log_decision("fact_defects", "disposition spelling/case variants", (before_disp != df["disposition"]).sum(), "mapped to Scrap or Rework", "standardize COPQ split")

    # 3. Numeric IDs & FK checks
    df["defect_record_id"] = pd.to_numeric(df["defect_record_id"].str.strip(), errors="coerce").astype("Int64")
    df["production_id"] = pd.to_numeric(df["production_id"].str.strip(), errors="coerce").astype("Int64")
    df["defect_id"] = pd.to_numeric(df["defect_id"].str.strip(), errors="coerce").astype("Int64")

    valid_prod = set(pd.to_numeric(prod["production_id"], errors="coerce").dropna().astype(int))
    valid_def = set(pd.to_numeric(dim_d["defect_id"], errors="coerce").dropna().astype(int))

    missing_prod = df["production_id"].isna()
    orphan_prod = df["production_id"].notna() & (~df["production_id"].isin(valid_prod))
    missing_def = df["defect_id"].isna()
    orphan_def = df["defect_id"].notna() & (~df["defect_id"].isin(valid_def))

    log_decision("fact_defects", "missing production_id", missing_prod.sum(), "flagged is_invalid_fk=True", "cannot link defect to production run")
    log_decision("fact_defects", "orphan production_id not in fact_production", orphan_prod.sum(), "flagged is_invalid_fk=True", "referential integrity check")
    log_decision("fact_defects", "missing defect_id", missing_def.sum(), "flagged is_invalid_fk=True", "cannot classify defect type")
    log_decision("fact_defects", "orphan defect_id not in dim_defect_type (0, 31, 99)", orphan_def.sum(), "flagged is_invalid_fk=True", "referential integrity check")

    # 4. Quantity extraction & impossible values
    qty_text = (df["quantity"].str.strip() != "") & pd.to_numeric(df["quantity"].str.strip(), errors="coerce").isna()
    df["quantity"] = extract_number(df["quantity"])
    log_decision("fact_defects", "quantity stored as text (e.g. '5 pcs')", qty_text.sum(), "extracted numeric digits", "must be numeric for Pareto")
    log_decision("fact_defects", "quantity missing", df["quantity"].isna().sum(), "flagged is_invalid_qty=True", "cannot guess defect quantity")

    neg_qty = df["quantity"] < 0
    outlier_qty = df["quantity"] > 1000
    log_decision("fact_defects", "negative defect quantity", neg_qty.sum(), "flagged is_invalid_qty=True", "physical impossibility")
    log_decision("fact_defects", "100x outlier defect quantity (>1000)", outlier_qty.sum(), "flagged is_invalid_qty=True", "manual/export 100x multiplier anomaly")

    # 5. cost_lost extraction & recomputation where missing or zero when qty > 0
    cost_text = (df["cost_lost"].str.strip() != "") & pd.to_numeric(df["cost_lost"].str.strip(), errors="coerce").isna()
    df["cost_lost"] = extract_number(df["cost_lost"])
    log_decision("fact_defects", "cost_lost currency/comma format ('$0.30', '0,38')", cost_text.sum(), "stripped '$' and replaced ',' with '.'", "must be numeric USD for COPQ")

    need_cost = (df["cost_lost"].isna() | ((df["cost_lost"] == 0) & (df["quantity"] > 0))) & (df["quantity"] > 0) & (~outlier_qty)
    # Build lookup for unit_cost and value_added_factor via production_id
    prod_sub = prod[["production_id", "product_id", "machine_id"]].copy()
    prod_sub["production_id"] = pd.to_numeric(prod_sub["production_id"], errors="coerce").astype("Int64")
    prod_sub["product_id"] = pd.to_numeric(prod_sub["product_id"], errors="coerce")
    prod_sub["machine_id"] = pd.to_numeric(prod_sub["machine_id"], errors="coerce")

    dim_p["product_id"] = pd.to_numeric(dim_p["product_id"], errors="coerce")
    dim_p["unit_cost"] = extract_number(dim_p["unit_cost"])
    dim_m["machine_id"] = pd.to_numeric(dim_m["machine_id"], errors="coerce")
    dim_m["value_added_factor"] = extract_number(dim_m["value_added_factor"])

    merged = df[["production_id", "quantity", "disposition"]].merge(prod_sub, on="production_id", how="left")
    merged = merged.merge(dim_p[["product_id", "unit_cost"]], on="product_id", how="left")
    merged = merged.merge(dim_m[["machine_id", "value_added_factor"]], on="machine_id", how="left")
    mult = np.where(merged["disposition"] == "Rework", 0.25, 1.0)
    recomputed_cost = (merged["quantity"] * merged["unit_cost"] * merged["value_added_factor"] * mult).round(2)

    can_impute = need_cost & recomputed_cost.notna()
    df.loc[can_impute, "cost_lost"] = recomputed_cost.loc[can_impute].values
    log_decision("fact_defects", "cost_lost missing or 0 when quantity > 0", can_impute.sum(), "recomputed from quantity * unit_cost * value_added_factor (*0.25 for Rework)", "recover COPQ using documented plant formula")

    df["is_invalid_fk"] = missing_prod | orphan_prod | missing_def | orphan_def
    df["is_invalid_qty"] = df["quantity"].isna() | neg_qty | outlier_qty
    df["is_missing_cost"] = df["cost_lost"].isna()
    df["is_valid_record"] = (~df["is_invalid_fk"]) & (~df["is_invalid_qty"]) & (~df["is_missing_cost"])

    os.makedirs(BASE_OUT, exist_ok=True)
    df.to_csv(f"{BASE_OUT}/fact_defects_clean.csv", index=False)
    log_decision("fact_defects", "reconciliation summary", start_len - len(df), "rows removed (exact dups only); invalid/orphan rows flagged", "full auditability")
    print(f"fact_defects: {start_len} -> {len(df)} rows (valid for COPQ/Pareto: {df['is_valid_record'].sum()})")
    return df

if __name__ == "__main__":
    clean_defects()
    save_decisions("../logs/decision_log_bi.csv")
