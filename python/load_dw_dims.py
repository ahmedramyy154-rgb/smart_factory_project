"""
load_dw_dims.py (SQL Server)

Loads the 10 clean dimension CSVs from data/clean/team_clean
into the dw schema (dw.Dim*).

Run 02_create_dw_schema.sql and 03_dw_adjustments.sql first, then:
python python/load_dw_dims.py

Safe behaviour:
- A dimension that already has rows (besides the Unknown member, Key = -1)
  is skipped. Nothing is deleted or truncated.
"""

import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean" / "team_clean"


# csv column -> [(DW column, type)]
# types: id, str, int, float, date, time, bool, datekey
SPECS = [
    {
        "csv": "dim_date", "table": "DimDate", "key": "DateKey",
        "cols": {
            "date": [("DateKey", "datekey"), ("FullDate", "date")],
            "day": [("DayNumber", "int")],
            "week": [("WeekNumber", "int")],
            "month": [("MonthNumber", "int")],
            "month_name": [("MonthName", "str")],
            "quarter": [("QuarterNumber", "int")],
            "year": [("YearNumber", "int")],
            "weekday_name": [("WeekdayName", "str")],
            "is_weekend": [("IsWeekend", "bool")],
            "is_plant_day": [("IsPlantDay", "bool")],
            "is_holiday": [("IsHoliday", "bool")],
            "holiday_name": [("HolidayName", "str")],
            "is_ramadan": [("IsRamadan", "bool")],
            "season": [("Season", "str")],
            "avg_ambient_temp_c": [("AvgAmbientTempC", "float")],
        },
    },
    {
        "csv": "dim_line", "table": "DimLine", "key": "LineKey",
        "cols": {
            "line_id": [("LineID", "id")],
            "line_name": [("LineName", "str")],
            "product_category": [("ProductCategory", "str")],
            "building": [("Building", "str")],
            "shifts_per_day": [("ShiftsPerDay", "int")],
            "operating_days": [("OperatingDays", "str")],
        },
    },
    {
        "csv": "dim_shift", "table": "DimShift", "key": "ShiftKey",
        "cols": {
            "shift_id": [("ShiftID", "id")],
            "shift_name": [("ShiftName", "str")],
            "start_time": [("StartTime", "time")],
            "end_time": [("EndTime", "time")],
            "planned_minutes": [("PlannedMinutes", "int")],
        },
    },
    {
        "csv": "dim_supplier", "table": "DimSupplier", "key": "SupplierKey",
        "cols": {
            "supplier_id": [("SupplierID", "id")],
            "supplier_code": [("SupplierCode", "str")],
            "supplier_name": [("SupplierName", "str")],
            "country": [("Country", "str")],
            "material_type": [("MaterialType", "str")],
            "lead_time_days": [("LeadTimeDays", "int")],
        },
    },
    {
        "csv": "dim_machine", "table": "DimMachine", "key": "MachineKey",
        "cols": {
            "machine_id": [("MachineID", "id")],
            "machine_name": [("MachineName", "str")],
            "asset_tag": [("AssetTag", "str")],
            "line_id": [("SourceLineID", "id")],
            "process_step": [("ProcessStep", "int")],
            "process_stage": [("ProcessStage", "str")],
            "machine_type": [("MachineType", "str")],
            "ideal_rate_per_hour": [("IdealRatePerHour", "float")],
            "manufacturer": [("Manufacturer", "str")],
            "install_date": [("InstallDate", "date")],
            "value_added_factor": [("ValueAddedFactor", "float")],
        },
    },
    {
        "csv": "dim_product", "table": "DimProduct", "key": "ProductKey",
        "cols": {
            "product_id": [("ProductID", "id")],
            "product_name": [("ProductName", "str")],
            "sku": [("SKU", "str")],
            "product_family": [("ProductFamily", "str")],
            "line_id": [("SourceLineID", "id")],
            "size_ml": [("SizeML", "float")],
            "pack_type": [("PackType", "str")],
            "unit_cost": [("UnitCost", "float")],
            "selling_price": [("SellingPrice", "float")],
            "rate_factor": [("RateFactor", "float")],
        },
    },
    {
        "csv": "dim_downtime_reason", "table": "DimDowntimeReason",
        "key": "DowntimeReasonKey",
        "cols": {
            "reason_id": [("ReasonID", "id")],
            "reason_name": [("ReasonName", "str")],
            "category": [("Category", "str")],
            "is_planned": [("IsPlanned", "bool")],
        },
    },
    {
        "csv": "dim_defect_type", "table": "DimDefectType",
        "key": "DefectTypeKey",
        "cols": {
            "defect_id": [("DefectID", "id")],
            "defect_name": [("DefectName", "str")],
            "defect_category": [("DefectCategory", "str")],
            "is_reworkable": [("IsReworkable", "bool")],
        },
    },
    {
        "csv": "dim_operator", "table": "DimOperator", "key": "OperatorKey",
        "cols": {
            "operator_id": [("OperatorID", "id")],
            "operator_name": [("OperatorName", "str")],
            "line_id": [("SourceLineID", "id")],
            "shift_id": [("SourceShiftID", "id")],
            "hire_date": [("HireDate", "date")],
            "prior_experience_years": [("PriorExperienceYears", "float")],
            "certification_date": [("CertificationDate", "date")],
            "is_certified": [("IsCertified", "bool")],
        },
    },
    {
        "csv": "dim_material_batch", "table": "DimMaterialBatch",
        "key": "MaterialBatchKey",
        "cols": {
            "batch_id": [("BatchID", "id")],
            "supplier_code": [("SupplierCode", "str")],
            "supplier": [("SupplierName", "str")],
            "material_type": [("MaterialType", "str")],
            "received_date": [("ReceivedDate", "date")],
            "quality_grade": [("QualityGrade", "str")],
        },
    },
]


def convert(series, kind):
    """Convert one CSV column to the type the DW column expects."""
    s = series.astype("string").str.strip()
    s = s.mask(s == "")

    if kind == "str":
        return s

    if kind == "id":
        # "1.0" -> "1"
        return s.str.replace(r"\.0+$", "", regex=True)

    if kind == "int":
        return pd.to_numeric(s, errors="raise").astype("Int64")

    if kind == "float":
        return pd.to_numeric(s, errors="raise")

    if kind == "date":
        return pd.to_datetime(s, format="%Y-%m-%d", errors="raise").dt.date

    if kind == "datekey":
        d = pd.to_datetime(s, format="%Y-%m-%d", errors="raise")
        return d.dt.strftime("%Y%m%d").astype(int)

    if kind == "time":
        try:
            t = pd.to_datetime(s, format="%H:%M", errors="raise")
        except ValueError:
            t = pd.to_datetime(s, format="%H:%M:%S", errors="raise")
        return t.dt.time

    if kind == "bool":
        mapped = s.str.lower().map({"true": 1, "false": 0, "1": 1, "0": 0})
        if (s.notna() & mapped.isna()).any():
            raise ValueError(f"Unrecognised boolean value in {series.name}")
        return mapped.astype("Int64")

    raise ValueError(f"Unknown type {kind}")


def prepare(spec):
    """Read one clean CSV and return a DataFrame shaped like the DW table."""
    path = CLEAN / f"{spec['csv']}.csv"
    raw = pd.read_csv(path, dtype="string", encoding="utf-8-sig")

    missing = [c for c in spec["cols"] if c not in raw.columns]
    if missing:
        raise ValueError(f"{spec['csv']}: missing CSV columns {missing}")

    out = pd.DataFrame(index=raw.index)
    for csv_col, targets in spec["cols"].items():
        for dw_col, kind in targets:
            out[dw_col] = convert(raw[csv_col], kind)

    # Business key must be present and unique
    business_key = next(t[0] for t in list(spec["cols"].values())[0])
    if out[business_key].isna().any() or not out[business_key].is_unique:
        raise ValueError(f"{spec['csv']}: {business_key} has NULL or duplicate values")

    # pandas NA / NaN -> None so SQL Server receives NULL
    out = out.astype(object).where(out.notna(), None)
    return out


def main():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("DB_URL")
    if not db_url:
        sys.exit("DB_URL not found in .env")

    engine = create_engine(db_url, fast_executemany=True)
    failed = 0

    for spec in SPECS:
        table = spec["table"]
        key = spec["key"]
        print(f"\nLoading dw.{table} from {spec['csv']}.csv ...")

        try:
            df = prepare(spec)
        except Exception as exc:
            print(f"  ERROR while preparing data: {exc}")
            failed += 1
            continue

        with engine.connect() as conn:
            existing = conn.execute(
                text(f"SELECT COUNT(*) FROM dw.[{table}] WHERE [{key}] <> -1")
            ).scalar()

        if existing:
            print(f"  SKIPPED: dw.{table} already has {existing} rows.")
            continue

        df.to_sql(table, engine, schema="dw", if_exists="append",
                  index=False, chunksize=1000)

        with engine.connect() as conn:
            n = conn.execute(
                text(f"SELECT COUNT(*) FROM dw.[{table}] WHERE [{key}] <> -1")
            ).scalar()

        ok = n == len(df)
        failed += 0 if ok else 1
        print(f"  {table:20s} csv={len(df):>6} table={n:>6} -> "
              f"{'OK' if ok else 'MISMATCH'}")

    print("\nALL OK" if failed == 0 else f"\n{failed} table(s) with problems")


if __name__ == "__main__":
    main()