"""
load_dw_fact_maintenance.py (SQL Server)

Loads data/clean/team_clean/fact_maintenance.csv into dw.FactMaintenance.

Keys:
- MachineKey comes from DimMachine, LineKey from the machine's line.
- OpenedDateKey / ClosedDateKey use the PLANT DAY: timestamp minus 6 hours
  (the plant day starts at 06:00). This rule reproduces the date of every
  downtime event exactly, so maintenance and downtime line up by date.
- A missing ClosedAt stays NULL (and so does ClosedDateKey).

Run after load_dw_dims.py:
python python/load_dw_fact_maintenance.py

Safe behaviour:
- If dw.FactMaintenance already has rows, nothing is loaded.
"""

import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "clean" / "team_clean" / "fact_maintenance.csv"
PLANT_DAY_OFFSET = pd.Timedelta(hours=6)


def norm_id(series):
    """'1.0' -> '1', blanks -> NA."""
    s = series.astype("string").str.strip()
    s = s.mask(s == "")
    return s.str.replace(r"\.0+$", "", regex=True)


def plant_date_key(ts, valid_keys):
    """Timestamp -> plant-day DateKey, or None when blank / not in DimDate."""
    k = (ts - PLANT_DAY_OFFSET).dt.strftime("%Y%m%d")
    k = pd.to_numeric(k, errors="coerce").astype("Int64")
    return k.where(k.isin(valid_keys))


def text_or_none(series):
    s = series.astype("string").str.strip()
    return s.mask(s == "")


def build(df, lk):
    """Translate the clean CSV rows into dw.FactMaintenance columns."""
    f = pd.DataFrame()
    f["WorkOrderID"] = norm_id(df["work_order_id"])
    f["DowntimeID"] = norm_id(df["downtime_id"])
    f["_machine"] = norm_id(df["machine_id"])

    f = f.merge(lk["machine"], how="left", left_on="_machine", right_on="MachineID")
    f = f.merge(lk["line"], how="left", left_on="SourceLineID", right_on="LineID")

    problems = {
        k: int(f[k].isna().sum())
        for k in ["MachineKey", "LineKey"] if f[k].isna().any()
    }
    if problems:
        raise ValueError(f"Required keys not found: {problems}")

    opened = pd.to_datetime(df["opened_at"], format="%Y-%m-%d %H:%M:%S", errors="raise")
    closed = pd.to_datetime(df["closed_at"], format="%Y-%m-%d %H:%M:%S", errors="raise")
    f["OpenedAt"] = opened.values
    f["ClosedAt"] = closed.values
    f["OpenedDateKey"] = plant_date_key(opened, lk["date"]).values
    f["ClosedDateKey"] = plant_date_key(closed, lk["date"]).values

    f["WOType"] = text_or_none(df["wo_type"]).values
    f["Priority"] = text_or_none(df["priority"]).values
    f["Status"] = text_or_none(df["status"]).values
    f["DowntimeMin"] = pd.to_numeric(df["downtime_min"], errors="raise").values
    f["Technician"] = text_or_none(df["technician"]).values
    f["LaborHours"] = pd.to_numeric(df["labor_hours"], errors="raise").values
    f["PartsCostUSD"] = pd.to_numeric(df["parts_cost_usd"], errors="raise").values
    f["FailureMode"] = text_or_none(df["failure_mode"]).values

    cols = [
        "WorkOrderID", "DowntimeID", "MachineKey", "LineKey", "OpenedAt", "ClosedAt",
        "OpenedDateKey", "ClosedDateKey", "WOType", "Priority", "Status",
        "DowntimeMin", "Technician", "LaborHours", "PartsCostUSD", "FailureMode",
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
        "machine": q("SELECT MachineKey, MachineID, SourceLineID FROM dw.DimMachine"),
    }


def main():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("DB_URL")
    if not db_url:
        sys.exit("DB_URL not found in .env")

    engine = create_engine(db_url, fast_executemany=True)

    with engine.connect() as conn:
        existing = conn.execute(text("SELECT COUNT(*) FROM dw.FactMaintenance")).scalar()
    if existing:
        print(f"SKIPPED: dw.FactMaintenance already has {existing} rows.")
        return

    df = pd.read_csv(CSV, dtype="string", encoding="utf-8-sig")
    print(f"Read {len(df)} rows from {CSV.name}")

    with engine.connect() as conn:
        lk = read_lookups(conn)

    try:
        out = build(df, lk)
    except Exception as exc:
        sys.exit(f"ERROR while preparing data: {exc}")

    out.to_sql("FactMaintenance", engine, schema="dw", if_exists="append",
               index=False, chunksize=1000)

    with engine.connect() as conn:
        n = conn.execute(text("SELECT COUNT(*) FROM dw.FactMaintenance")).scalar()
        no_close = conn.execute(text(
            "SELECT COUNT(*) FROM dw.FactMaintenance WHERE ClosedAt IS NULL")).scalar()
        no_open_key = conn.execute(text(
            "SELECT COUNT(*) FROM dw.FactMaintenance WHERE OpenedDateKey IS NULL")).scalar()
        dmin, cost = conn.execute(text(
            "SELECT SUM(DowntimeMin), SUM(PartsCostUSD) FROM dw.FactMaintenance")).fetchone()

    csv_dmin = float(pd.to_numeric(df["downtime_min"]).sum())
    csv_cost = float(pd.to_numeric(df["parts_cost_usd"]).sum())

    print(f"Rows        csv={len(df)} table={n} -> {'OK' if n == len(df) else 'MISMATCH'}")
    print(f"ClosedAt NULL = {no_close}   OpenedDateKey NULL = {no_open_key}")
    print(f"DowntimeMin csv={csv_dmin:.0f} table={float(dmin):.0f} -> "
          f"{'OK' if abs(csv_dmin - float(dmin)) < 0.5 else 'MISMATCH'}")
    print(f"PartsCost   csv={csv_cost:.2f} table={float(cost):.2f} -> "
          f"{'OK' if abs(csv_cost - float(cost)) < 0.5 else 'MISMATCH'}")


if __name__ == "__main__":
    main()
