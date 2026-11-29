"""
load_dw_fact_production.py (SQL Server)

Loads data/clean/team_clean/fact_production.csv into dw.FactProduction.

Business IDs are translated to surrogate keys by reading the dimensions
that are already loaded in the dw schema.

Run after load_dw_dims.py:
python python/load_dw_fact_production.py

Safe behaviour:
- If dw.FactProduction already has rows, nothing is loaded.
- If a required key cannot be found (date, shift, machine, product, line),
  nothing is loaded and the problem is printed.
- Missing operator / batch / supplier become the Unknown member (-1).
"""

import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "clean" / "team_clean" / "fact_production.csv"


def norm_id(series):
    """'1.0' -> '1', blanks -> NA."""
    s = series.astype("string").str.strip()
    s = s.mask(s == "")
    return s.str.replace(r"\.0+$", "", regex=True)


def build(df, lk):
    """Translate the clean CSV rows into dw.FactProduction columns."""
    f = pd.DataFrame()
    f["ProductionID"] = norm_id(df["production_id"])
    f["OrderID"] = df["order_id"].astype("string").str.strip().mask(df["order_id"].isna())
    f["_date"] = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="raise")
    f["DateKey"] = f["_date"].dt.strftime("%Y%m%d").astype(int)
    f["_shift"] = norm_id(df["shift_id"])
    f["_machine"] = norm_id(df["machine_id"])
    f["_product"] = norm_id(df["product_id"])
    f["_operator"] = norm_id(df["operator_id"])
    f["_batch"] = df["batch_id"].astype("string").str.strip().mask(df["batch_id"].isna())

    # Machine -> MachineKey + its line -> LineKey
    f = f.merge(lk["machine"], how="left", left_on="_machine", right_on="MachineID")
    f = f.merge(lk["line"], how="left", left_on="SourceLineID", right_on="LineID")
    # Other dimensions
    f = f.merge(lk["shift"], how="left", left_on="_shift", right_on="ShiftID")
    f = f.merge(lk["product"], how="left", left_on="_product", right_on="ProductID")
    f = f.merge(lk["operator"], how="left", left_on="_operator", right_on="OperatorID")
    # Batch -> MaterialBatchKey + supplier code -> SupplierKey
    f = f.merge(lk["batch"], how="left", left_on="_batch", right_on="BatchID")
    f = f.merge(lk["supplier"], how="left", left_on="SupplierCode", right_on="SupplierCode")

    # Required keys: stop if any is missing
    problems = {
        k: int(f[k].isna().sum())
        for k in ["MachineKey", "LineKey", "ShiftKey", "ProductKey"]
        if f[k].isna().any()
    }
    dates_ok = f["DateKey"].isin(lk["date"])
    if not dates_ok.all():
        problems["DateKey"] = int((~dates_ok).sum())
    if problems:
        raise ValueError(f"Required keys not found: {problems}")

    # Optional keys: Unknown member
    for k in ["OperatorKey", "MaterialBatchKey", "SupplierKey"]:
        f[k] = f[k].fillna(-1).astype(int)

    num_float = ["planned_time_min", "downtime_min", "run_time_min", "ideal_rate_per_hour"]
    num_int = ["total_units", "good_units", "defective_units", "scrap_units", "rework_units"]
    names = {
        "planned_time_min": "PlannedTimeMin", "downtime_min": "DowntimeMin",
        "run_time_min": "RunTimeMin", "ideal_rate_per_hour": "IdealRatePerHour",
        "total_units": "TotalUnits", "good_units": "GoodUnits",
        "defective_units": "DefectiveUnits", "scrap_units": "ScrapUnits",
        "rework_units": "ReworkUnits",
    }
    for c in num_float:
        f[names[c]] = pd.to_numeric(df[c], errors="raise").values
    for c in num_int:
        f[names[c]] = pd.to_numeric(df[c], errors="raise").astype("Int64").values
    f["EntrySource"] = df["entry_source"].astype("string").str.strip().values

    cols = [
        "ProductionID", "OrderID", "DateKey", "LineKey", "ShiftKey", "MachineKey",
        "ProductKey", "OperatorKey", "MaterialBatchKey", "SupplierKey",
        "PlannedTimeMin", "DowntimeMin", "RunTimeMin", "IdealRatePerHour",
        "TotalUnits", "GoodUnits", "DefectiveUnits", "ScrapUnits", "ReworkUnits",
        "EntrySource",
    ]
    out = f[cols]
    out = out.astype(object).where(out.notna(), None)
    return out


def read_lookups(conn):
    def q(sql):
        d = pd.read_sql(text(sql), conn)
        for c in d.columns:
            if d[c].dtype == object:
                d[c] = d[c].astype("string")
        return d

    return {
        "date": set(pd.read_sql(text("SELECT DateKey FROM dw.DimDate"), conn)["DateKey"]),
        "line": q("SELECT LineKey, LineID FROM dw.DimLine"),
        "shift": q("SELECT ShiftKey, ShiftID FROM dw.DimShift"),
        "machine": q("SELECT MachineKey, MachineID, SourceLineID FROM dw.DimMachine"),
        "product": q("SELECT ProductKey, ProductID FROM dw.DimProduct"),
        "operator": q("SELECT OperatorKey, OperatorID FROM dw.DimOperator WHERE OperatorKey <> -1"),
        "batch": q("SELECT MaterialBatchKey, BatchID, SupplierCode FROM dw.DimMaterialBatch WHERE MaterialBatchKey <> -1"),
        "supplier": q("SELECT SupplierKey, SupplierCode FROM dw.DimSupplier WHERE SupplierKey <> -1"),
    }


def main():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("DB_URL")
    if not db_url:
        sys.exit("DB_URL not found in .env")

    engine = create_engine(db_url, fast_executemany=True)

    with engine.connect() as conn:
        existing = conn.execute(text("SELECT COUNT(*) FROM dw.FactProduction")).scalar()
    if existing:
        sys.exit(f"SKIPPED: dw.FactProduction already has {existing} rows.")

    df = pd.read_csv(CSV, dtype="string", encoding="utf-8-sig")
    print(f"Read {len(df)} rows from {CSV.name}")

    with engine.connect() as conn:
        lk = read_lookups(conn)

    try:
        out = build(df, lk)
    except Exception as exc:
        sys.exit(f"ERROR while preparing data: {exc}")

    out.to_sql("FactProduction", engine, schema="dw", if_exists="append",
               index=False, chunksize=1000)

    with engine.connect() as conn:
        n = conn.execute(text("SELECT COUNT(*) FROM dw.FactProduction")).scalar()
        unk = conn.execute(text(
            "SELECT SUM(CASE WHEN OperatorKey=-1 THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN MaterialBatchKey=-1 THEN 1 ELSE 0 END) "
            "FROM dw.FactProduction")).fetchone()
        units = conn.execute(text("SELECT SUM(TotalUnits), SUM(GoodUnits) FROM dw.FactProduction")).fetchone()

    csv_total = int(pd.to_numeric(df["total_units"]).sum())
    csv_good = int(pd.to_numeric(df["good_units"]).sum())

    print(f"Rows      csv={len(df)} table={n} -> {'OK' if n == len(df) else 'MISMATCH'}")
    print(f"Unknown   operator={unk[0]} batch={unk[1]}")
    print(f"TotalUnits csv={csv_total} table={units[0]} -> {'OK' if csv_total == units[0] else 'MISMATCH'}")
    print(f"GoodUnits  csv={csv_good} table={units[1]} -> {'OK' if csv_good == units[1] else 'MISMATCH'}")


if __name__ == "__main__":
    main()