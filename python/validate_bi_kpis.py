import os
import sqlite3
import pandas as pd

RAW = os.environ.get("RAW_DIR", "../data/raw/smart_factory_data_v2" if os.path.isdir("../data/raw/smart_factory_data_v2") else "../data/raw")
CLEAN = os.environ.get("OUT_DIR", "../data/clean")

prod = pd.read_csv(f"{CLEAN}/fact_production_clean.csv")
defects = pd.read_csv(f"{CLEAN}/fact_defects_clean.csv")
dim_m = pd.read_csv(f"{RAW}/dim_machine.csv")
dim_d = pd.read_csv(f"{RAW}/dim_defect_type.csv")
dim_s = pd.read_csv(f"{RAW}/dim_shift.csv")

# --- 1. Python calculation (pooled sums) ---
p_ok = prod[~prod["is_impossible"]].copy()
p_ok["ideal_units"] = (p_ok["run_time_min"] / 60.0) * p_ok["ideal_rate_per_hour"]

py_A = p_ok["run_time_min"].sum() / p_ok["planned_time_min"].sum()
py_P = p_ok["total_units"].sum() / p_ok["ideal_units"].sum()
py_Q = p_ok["good_units"].sum() / p_ok["total_units"].sum()
py_OEE = py_A * py_P * py_Q
py_scrap_rate = (p_ok["total_units"].sum() - p_ok["good_units"].sum()) / p_ok["total_units"].sum()

d_ok = defects[defects["is_valid_record"]].copy()
py_def_qty = d_ok["quantity"].sum()
py_copq = d_ok["cost_lost"].sum()

# --- 2. SQLite SQL calculation (Gold view equivalent) ---
conn = sqlite3.connect(":memory:")
prod.to_sql("fact_production", conn, index=False)
defects.to_sql("fact_defects", conn, index=False)
dim_m.to_sql("dim_machine", conn, index=False)
dim_d.to_sql("dim_defect_type", conn, index=False)
dim_s.to_sql("dim_shift", conn, index=False)

sql_oee = conn.execute("""
SELECT
    SUM(run_time_min) * 1.0 / SUM(planned_time_min) AS availability,
    SUM(total_units) * 1.0 / SUM(run_time_min / 60.0 * ideal_rate_per_hour) AS performance,
    SUM(good_units) * 1.0 / SUM(total_units) AS quality,
    (SUM(total_units) - SUM(good_units)) * 1.0 / SUM(total_units) AS scrap_rate
FROM fact_production
WHERE is_impossible = 0
""").fetchone()

sql_A, sql_P, sql_Q, sql_scrap_rate = sql_oee
sql_OEE = sql_A * sql_P * sql_Q

sql_copq = conn.execute("""
SELECT SUM(quantity), SUM(cost_lost)
FROM fact_defects
WHERE is_valid_record = 1
""").fetchone()
sql_def_qty, sql_copq_val = sql_copq

print("=== VALIDATION: PYTHON vs SQL (GOLD VIEW LOGIC) ===")
checks = [
    ("Availability", py_A, sql_A, 1e-6),
    ("Performance", py_P, sql_P, 1e-6),
    ("Quality", py_Q, sql_Q, 1e-6),
    ("OEE", py_OEE, sql_OEE, 1e-6),
    ("Scrap/Defective Rate", py_scrap_rate, sql_scrap_rate, 1e-6),
    ("Valid Defect Qty", py_def_qty, sql_def_qty, 1e-2),
    ("Total COPQ ($)", py_copq, sql_copq_val, 1e-2),
]
all_ok = True
for name, py_v, sql_v, tol in checks:
    diff = abs(py_v - sql_v)
    status = "PASS" if diff <= tol else "FAIL"
    if status == "FAIL":
        all_ok = False
    print(f"  {name:22s}: Python={py_v:,.6f} | SQL={sql_v:,.6f} | diff={diff:.2e} [{status}]")

assert all_ok, "Python vs SQL validation failed!"
print("ALL VALIDATION CHECKS PASSED!")
