"""
load_dw_fact_sensors.py (SQL Server)

Loads data/clean/team_clean/sensor_readings.csv into dw.FactSensorReadings.

Keys:
- MachineKey comes from DimMachine, LineKey from the machine's line.
- DateKey uses the PLANT DAY: timestamp minus 6 hours (the plant day starts
  at 06:00), the same rule used for downtime and maintenance.
- Missing sensor values stay NULL (nothing is invented).

Run after load_dw_dims.py:
python python/load_dw_fact_sensors.py

Safe behaviour:
- If dw.FactSensorReadings already has rows, nothing is loaded.
"""

import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "clean" / "team_clean" / "sensor_readings.csv"
PLANT_DAY_OFFSET = pd.Timedelta(hours=6)


def norm_id(series):
    """'1.0' -> '1', blanks -> NA."""
    s = series.astype("string").str.strip()
    s = s.mask(s == "")
    return s.str.replace(r"\.0+$", "", regex=True)


def build(df, lk):
    """Translate the clean CSV rows into dw.FactSensorReadings columns."""
    f = pd.DataFrame()
    f["ReadingID"] = norm_id(df["reading_id"])
    f["_machine"] = norm_id(df["machine_id"])

    ts = pd.to_datetime(df["timestamp"], format="%Y-%m-%d %H:%M:%S", errors="raise")
    f["Timestamp"] = ts.values
    f["DateKey"] = (ts - PLANT_DAY_OFFSET).dt.strftime("%Y%m%d").astype(int).values

    f = f.merge(lk["machine"], how="left", left_on="_machine", right_on="MachineID")
    f = f.merge(lk["line"], how="left", left_on="SourceLineID", right_on="LineID")

    problems = {
        k: int(f[k].isna().sum())
        for k in ["MachineKey", "LineKey"] if f[k].isna().any()
    }
    dates_ok = f["DateKey"].isin(lk["date"])
    if not dates_ok.all():
        problems["DateKey"] = int((~dates_ok).sum())
    if problems:
        raise ValueError(f"Required keys not found: {problems}")

    names = {
        "temperature_c": "TemperatureC", "vibration_mm_s": "VibrationMmS",
        "pressure_bar": "PressureBar", "speed_pct": "SpeedPct", "power_kw": "PowerKW",
    }
    for c, n in names.items():
        f[n] = pd.to_numeric(df[c], errors="raise").values

    cols = [
        "ReadingID", "Timestamp", "DateKey", "LineKey", "MachineKey",
        "TemperatureC", "VibrationMmS", "PressureBar", "SpeedPct", "PowerKW",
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
        existing = conn.execute(text("SELECT COUNT(*) FROM dw.FactSensorReadings")).scalar()
    if existing:
        print(f"SKIPPED: dw.FactSensorReadings already has {existing} rows.")
        return

    df = pd.read_csv(CSV, dtype="string", encoding="utf-8-sig")
    print(f"Read {len(df)} rows from {CSV.name}")

    with engine.connect() as conn:
        lk = read_lookups(conn)

    try:
        out = build(df, lk)
    except Exception as exc:
        sys.exit(f"ERROR while preparing data: {exc}")

    print("Inserting... (277k rows, can take a few minutes)")
    out.to_sql("FactSensorReadings", engine, schema="dw", if_exists="append",
               index=False, chunksize=5000)

    with engine.connect() as conn:
        n = conn.execute(text("SELECT COUNT(*) FROM dw.FactSensorReadings")).scalar()
        temp_n, power = conn.execute(text(
            "SELECT COUNT(TemperatureC), SUM(PowerKW) FROM dw.FactSensorReadings")).fetchone()

    csv_temp_n = int(pd.to_numeric(df["temperature_c"]).notna().sum())
    csv_power = float(pd.to_numeric(df["power_kw"]).sum())

    print(f"Rows         csv={len(df)} table={n} -> {'OK' if n == len(df) else 'MISMATCH'}")
    print(f"Temp values  csv={csv_temp_n} table={temp_n} -> {'OK' if csv_temp_n == temp_n else 'MISMATCH'}")
    print(f"PowerKW sum  csv={csv_power:.2f} table={float(power):.2f} -> "
          f"{'OK' if abs(csv_power - float(power)) < 1 else 'MISMATCH'}")


if __name__ == "__main__":
    main()
