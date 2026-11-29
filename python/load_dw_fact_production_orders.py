"""
load_dw_fact_production_orders.py (SQL Server)

Loads data/clean/team_clean/fact_production_orders.csv
into dw.FactProductionOrders.

Keys:
- LineKey / ProductKey come from DimLine / DimProduct.
- Planned start, actual end and due dates become DateKeys (YYYYMMDD).
  A date that is not in dw.DimDate (DimDate ends on 2026-06-30) is stored
  as NULL and counted in the printed summary - nothing is invented.
- The CSV column planned_qty_estimated has no column in the DW table, so
  it is not loaded.

Run after load_dw_dims.py:
python python/load_dw_fact_production_orders.py

Safe behaviour:
- If dw.FactProductionOrders already has rows, nothing is loaded.
"""

import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "clean" / "team_clean" / "fact_production_orders.csv"


def norm_id(series):
    """'1.0' -> '1', blanks -> NA."""
    s = series.astype("string").str.strip()
    s = s.mask(s == "")
    return s.str.replace(r"\.0+$", "", regex=True)


def date_key(series, valid_keys):
    """'2025-01-31' -> 20250131, or None when blank / not in DimDate."""
    d = pd.to_datetime(series, format="%Y-%m-%d", errors="raise")
    k = d.dt.strftime("%Y%m%d")
    k = pd.to_numeric(k, errors="coerce").astype("Int64")
    return k.where(k.isin(valid_keys))


def build(df, lk):
    """Translate the clean CSV rows into dw.FactProductionOrders columns."""
    f = pd.DataFrame()
    f["OrderID"] = norm_id(df["order_id"])
    f["_line"] = norm_id(df["line_id"])
    f["_product"] = norm_id(df["product_id"])

    f = f.merge(lk["line"], how="left", left_on="_line", right_on="LineID")
    f = f.merge(lk["product"], how="left", left_on="_product", right_on="ProductID")

    problems = {
        k: int(f[k].isna().sum())
        for k in ["LineKey", "ProductKey"] if f[k].isna().any()
    }
    if problems:
        raise ValueError(f"Required keys not found: {problems}")

    stats = {}
    for col, name in [("planned_start_date", "PlannedStartDateKey"),
                      ("actual_end_date", "ActualEndDateKey"),
                      ("due_date", "DueDateKey")]:
        had_value = df[col].notna().values
        f[name] = date_key(df[col], lk["date"]).values
        stats[name] = int((had_value & pd.isna(f[name]).values).sum())

    f["PlannedQty"] = pd.to_numeric(df["planned_qty"], errors="raise").astype("Int64").values
    f["ProducedGoodQty"] = pd.to_numeric(df["produced_good_qty"], errors="raise").astype("Int64").values
    f["FillRate"] = pd.to_numeric(df["fill_rate"], errors="raise").values
    f["Status"] = df["status"].astype("string").str.strip().values
    f["Priority"] = df["priority"].astype("string").str.strip().values
    f["CustomerChannel"] = df["customer_channel"].astype("string").str.strip().values

    cols = [
        "OrderID", "LineKey", "ProductKey", "PlannedStartDateKey",
        "ActualEndDateKey", "DueDateKey", "PlannedQty", "ProducedGoodQty",
        "FillRate", "Status", "Priority", "CustomerChannel",
    ]
    out = f[cols]
    out = out.astype(object).where(out.notna(), None)
    return out, stats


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
        "product": q("SELECT ProductKey, ProductID FROM dw.DimProduct"),
    }


def main():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("DB_URL")
    if not db_url:
        sys.exit("DB_URL not found in .env")

    engine = create_engine(db_url, fast_executemany=True)

    with engine.connect() as conn:
        existing = conn.execute(text("SELECT COUNT(*) FROM dw.FactProductionOrders")).scalar()
    if existing:
        print(f"SKIPPED: dw.FactProductionOrders already has {existing} rows.")
        return

    df = pd.read_csv(CSV, dtype="string", encoding="utf-8-sig")
    print(f"Read {len(df)} rows from {CSV.name}")

    with engine.connect() as conn:
        lk = read_lookups(conn)

    try:
        out, stats = build(df, lk)
    except Exception as exc:
        sys.exit(f"ERROR while preparing data: {exc}")

    out.to_sql("FactProductionOrders", engine, schema="dw", if_exists="append",
               index=False, chunksize=1000)

    with engine.connect() as conn:
        n = conn.execute(text("SELECT COUNT(*) FROM dw.FactProductionOrders")).scalar()
        planned, good = conn.execute(text(
            "SELECT SUM(PlannedQty), SUM(ProducedGoodQty) FROM dw.FactProductionOrders")).fetchone()

    csv_planned = int(pd.to_numeric(df["planned_qty"]).sum())
    csv_good = int(pd.to_numeric(df["produced_good_qty"]).sum())

    print(f"Rows       csv={len(df)} table={n} -> {'OK' if n == len(df) else 'MISMATCH'}")
    print(f"PlannedQty csv={csv_planned} table={int(planned)} -> {'OK' if csv_planned == int(planned) else 'MISMATCH'}")
    print(f"GoodQty    csv={csv_good} table={int(good)} -> {'OK' if csv_good == int(good) else 'MISMATCH'}")
    print(f"Dates outside DimDate stored as NULL: {stats}")


if __name__ == "__main__":
    main()
