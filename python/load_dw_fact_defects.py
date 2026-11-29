"""
load_dw_fact_defects.py (SQL Server)

Loads data/clean/team_clean/fact_defects.csv into dw.FactDefects.

Keys:
- Date / Line / Shift / Machine / Product / Operator come from the parent
  row in dw.FactProduction (matched on ProductionID).
- DefectTypeKey comes from dw.DimDefectType; a missing defect type becomes
  the Unknown member (-1).
- Missing quantity / cost stay NULL (nothing is invented).

Run after load_dw_fact_downtime.py:
python python/load_dw_fact_defects.py

Safe behaviour:
- If dw.FactDefects already has rows, nothing is loaded.
- If a parent production row or a defect type is not found, nothing is
  loaded and the problem is printed.
"""

import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "clean" / "team_clean" / "fact_defects.csv"


def norm_id(series):
    """'1.0' -> '1', blanks -> NA."""
    s = series.astype("string").str.strip()
    s = s.mask(s == "")
    return s.str.replace(r"\.0+$", "", regex=True)


def build(df, lk):
    """Translate the clean CSV rows into dw.FactDefects columns."""
    f = pd.DataFrame()
    f["DefectRecordID"] = norm_id(df["defect_record_id"])
    f["ProductionID"] = norm_id(df["production_id"])
    f["_defect"] = norm_id(df["defect_id"])

    f = f.merge(lk["production"], how="left", on="ProductionID")
    f = f.merge(lk["defect"], how="left", left_on="_defect", right_on="DefectID")

    # Parent production row is required
    missing_parent = int(f["ProductKey"].isna().sum())
    if missing_parent:
        raise ValueError(f"Parent production row not found for {missing_parent} rows")

    # A defect_id that exists but is not in the dimension is a real problem
    bad_defect = int((f["_defect"].notna() & f["DefectTypeKey"].isna()).sum())
    if bad_defect:
        raise ValueError(f"defect_id not found in DimDefectType for {bad_defect} rows")

    f["DefectTypeKey"] = f["DefectTypeKey"].fillna(-1).astype(int)

    f["Quantity"] = pd.to_numeric(df["quantity"], errors="raise").astype("Int64").values
    f["Disposition"] = df["disposition"].astype("string").str.strip().values
    f["CostLost"] = pd.to_numeric(df["cost_lost"], errors="raise").values

    for k in ["DateKey", "LineKey", "ShiftKey", "MachineKey", "ProductKey", "OperatorKey"]:
        f[k] = f[k].astype(int)

    cols = [
        "DefectRecordID", "ProductionID", "DateKey", "LineKey", "ShiftKey",
        "MachineKey", "ProductKey", "OperatorKey", "DefectTypeKey",
        "Quantity", "Disposition", "CostLost",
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
        "production": q(
            "SELECT ProductionID, DateKey, LineKey, ShiftKey, MachineKey, "
            "ProductKey, OperatorKey FROM dw.FactProduction"),
        "defect": q(
            "SELECT DefectTypeKey, DefectID FROM dw.DimDefectType WHERE DefectTypeKey <> -1"),
    }


def main():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("DB_URL")
    if not db_url:
        sys.exit("DB_URL not found in .env")

    engine = create_engine(db_url, fast_executemany=True)

    with engine.connect() as conn:
        existing = conn.execute(text("SELECT COUNT(*) FROM dw.FactDefects")).scalar()
    if existing:
        sys.exit(f"SKIPPED: dw.FactDefects already has {existing} rows.")

    df = pd.read_csv(CSV, dtype="string", encoding="utf-8-sig")
    print(f"Read {len(df)} rows from {CSV.name}")

    with engine.connect() as conn:
        lk = read_lookups(conn)

    try:
        out = build(df, lk)
    except Exception as exc:
        sys.exit(f"ERROR while preparing data: {exc}")

    print("Inserting... (can take a minute)")
    out.to_sql("FactDefects", engine, schema="dw", if_exists="append",
               index=False, chunksize=1000)

    with engine.connect() as conn:
        n = conn.execute(text("SELECT COUNT(*) FROM dw.FactDefects")).scalar()
        unk = conn.execute(text(
            "SELECT COUNT(*) FROM dw.FactDefects WHERE DefectTypeKey = -1")).scalar()
        qty, cost = conn.execute(text(
            "SELECT SUM(Quantity), SUM(CostLost) FROM dw.FactDefects")).fetchone()

    csv_qty = int(pd.to_numeric(df["quantity"]).sum())
    csv_cost = float(pd.to_numeric(df["cost_lost"]).sum())

    print(f"Rows      csv={len(df)} table={n} -> {'OK' if n == len(df) else 'MISMATCH'}")
    print(f"Unknown defect type = {unk}")
    print(f"Quantity  csv={csv_qty} table={int(qty)} -> {'OK' if csv_qty == int(qty) else 'MISMATCH'}")
    print(f"CostLost  csv={csv_cost:.2f} table={float(cost):.2f} -> "
          f"{'OK' if abs(csv_cost - float(cost)) < 0.5 else 'MISMATCH'}")


if __name__ == "__main__":
    main()