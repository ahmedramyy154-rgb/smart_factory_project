"""
load_dw_fact_downtime.py (SQL Server)

Loads data/clean/team_clean/fact_downtime.csv into dw.FactDowntime.

Keys:
- Date / Shift / Machine come from the downtime row itself (already aligned
  with the parent production row by the cleaning step).
- Line comes from the machine.
- Product / Operator come from the parent row in dw.FactProduction.
- A missing downtime reason becomes the Unknown member (-1).

Run after load_dw_fact_production.py:
python python/load_dw_fact_downtime.py

Safe behaviour:
- If dw.FactDowntime already has rows, nothing is loaded.
- If a required key or parent production row is not found, nothing is loaded
  and the problem is printed.
"""

import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "clean" / "team_clean" / "fact_downtime.csv"


def norm_id(series):
    """'1.0' -> '1', blanks -> NA."""
    s = series.astype("string").str.strip()
    s = s.mask(s == "")
    return s.str.replace(r"\.0+$", "", regex=True)


def build(df, lk):
    """Translate the clean CSV rows into dw.FactDowntime columns."""
    f = pd.DataFrame()
    f["DowntimeID"] = norm_id(df["downtime_id"])
    f["ProductionID"] = norm_id(df["production_id"])
    f["DateKey"] = (
        pd.to_datetime(df["date"], format="%Y-%m-%d", errors="raise")
        .dt.strftime("%Y%m%d").astype(int)
    )
    f["_shift"] = norm_id(df["shift_id"])
    f["_machine"] = norm_id(df["machine_id"])
    f["_reason"] = norm_id(df["reason_id"])

    f = f.merge(lk["machine"], how="left", left_on="_machine", right_on="MachineID")
    f = f.merge(lk["line"], how="left", left_on="SourceLineID", right_on="LineID")
    f = f.merge(lk["shift"], how="left", left_on="_shift", right_on="ShiftID")
    f = f.merge(lk["reason"], how="left", left_on="_reason", right_on="ReasonID")
    f = f.merge(lk["production"], how="left", on="ProductionID")

    problems = {
        k: int(f[k].isna().sum())
        for k in ["MachineKey", "LineKey", "ShiftKey", "ProductKey", "OperatorKey"]
        if f[k].isna().any()
    }
    dates_ok = f["DateKey"].isin(lk["date"])
    if not dates_ok.all():
        problems["DateKey"] = int((~dates_ok).sum())
    if problems:
        raise ValueError(f"Required keys / parent production not found: {problems}")

    f["DowntimeReasonKey"] = f["DowntimeReasonKey"].fillna(-1).astype(int)

    f["StartTime"] = pd.to_datetime(df["start_time"], format="%Y-%m-%d %H:%M:%S", errors="raise").values
    f["EndTime"] = pd.to_datetime(df["end_time"], format="%Y-%m-%d %H:%M:%S", errors="raise").values
    f["DurationMin"] = pd.to_numeric(df["duration_min"], errors="raise").values

    micro = df["is_micro_stop"].astype("string").str.strip().str.lower().map(
        {"true": 1, "false": 0, "1": 1, "0": 0})
    if micro.isna().any():
        raise ValueError("Unrecognised is_micro_stop value")
    f["IsMicroStop"] = micro.values

    f["OperatorComment"] = df["operator_comment"].astype("string").str.strip().mask(
        df["operator_comment"].isna()).values
    f["Source"] = df["source"].astype("string").str.strip().values

    cols = [
        "DowntimeID", "ProductionID", "DateKey", "LineKey", "ShiftKey", "MachineKey",
        "ProductKey", "OperatorKey", "DowntimeReasonKey", "StartTime", "EndTime",
        "DurationMin", "IsMicroStop", "OperatorComment", "Source",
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
        "reason": q("SELECT DowntimeReasonKey, ReasonID FROM dw.DimDowntimeReason WHERE DowntimeReasonKey <> -1"),
        "production": q("SELECT ProductionID, ProductKey, OperatorKey FROM dw.FactProduction"),
    }


def main():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("DB_URL")
    if not db_url:
        sys.exit("DB_URL not found in .env")

    engine = create_engine(db_url, fast_executemany=True)

    with engine.connect() as conn:
        existing = conn.execute(text("SELECT COUNT(*) FROM dw.FactDowntime")).scalar()
    if existing:
        sys.exit(f"SKIPPED: dw.FactDowntime already has {existing} rows.")

    df = pd.read_csv(CSV, dtype="string", encoding="utf-8-sig")
    print(f"Read {len(df)} rows from {CSV.name}")

    with engine.connect() as conn:
        lk = read_lookups(conn)

    try:
        out = build(df, lk)
    except Exception as exc:
        sys.exit(f"ERROR while preparing data: {exc}")

    print("Inserting... (can take a minute)")
    out.to_sql("FactDowntime", engine, schema="dw", if_exists="append",
               index=False, chunksize=1000)

    with engine.connect() as conn:
        n = conn.execute(text("SELECT COUNT(*) FROM dw.FactDowntime")).scalar()
        unk = conn.execute(text(
            "SELECT COUNT(*) FROM dw.FactDowntime WHERE DowntimeReasonKey = -1")).scalar()
        dur = conn.execute(text("SELECT SUM(DurationMin) FROM dw.FactDowntime")).scalar()

    csv_dur = float(pd.to_numeric(df["duration_min"]).sum())

    print(f"Rows      csv={len(df)} table={n} -> {'OK' if n == len(df) else 'MISMATCH'}")
    print(f"Unknown reason = {unk}")
    print(f"DurationMin csv={csv_dur:.0f} table={float(dur):.0f} -> "
          f"{'OK' if abs(csv_dur - float(dur)) < 0.5 else 'MISMATCH'}")


if __name__ == "__main__":
    main()