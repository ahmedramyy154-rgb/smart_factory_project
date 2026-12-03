"""
validate_kpis.py  -  Reference numbers for task #35 (Power BI = SQL = Python).
Run from the repo root:   python validate_kpis.py  data/clean
(expects fact_*_clean.csv in that folder and dim_*.csv in data/raw, or the same folder)
Prints the numbers to compare with the DAX cards, then saves validation_reference.csv.
"""
import sys, os
import pandas as pd

clean = sys.argv[1] if len(sys.argv) > 1 else "data/clean"
raw   = sys.argv[2] if len(sys.argv) > 2 else "data/raw"
def rd(name):
    for folder in (clean, raw):
        path = os.path.join(folder, name + ".csv")
        if os.path.exists(path):
            return pd.read_csv(path)
    raise FileNotFoundError(name)

p, d = rd("fact_production_clean"), rd("fact_defects_clean")
o, sh = rd("fact_production_orders_clean"), rd("dim_shift")
bool_cols = lambda df: [c for c in df.columns if c.startswith("is_")]
for df in (p, d):
    for c in bool_cols(df):
        df[c] = df[c].astype(str).str.lower().eq("true")

v = p[~p["is_impossible"]].copy()                      # same rule as DAX / SQL
v["ideal_min"] = v["total_units"] / v["ideal_rate_per_hour"] * 60

def kpis(g):
    A = g.run_time_min.sum() / g.planned_time_min.sum()
    P = g.ideal_min.sum() / g.run_time_min.sum()
    Q = g.good_units.sum() / g.total_units.sum()
    return pd.Series({"Availability": A, "Performance": P, "Quality": Q, "OEE": A * P * Q,
                      "Scrap Rate": g.scrap_units.sum() / g.total_units.sum(),
                      "Units Total": g.total_units.sum()})

rows = [("ALL", "", *kpis(v).values)]
for sid, g in v.groupby("shift_id"):
    rows.append(("Shift", sh.loc[sh.shift_id == sid, "shift_name"].iloc[0], *kpis(g).values))
for mid, g in v.groupby("machine_id"):
    rows.append(("Machine", mid, *kpis(g).values))
out = pd.DataFrame(rows, columns=["level", "name", "Availability", "Performance", "Quality",
                                  "OEE", "Scrap Rate", "Units Total"])

dv = d[d["is_valid_record"]]
print("Rows used:", len(v), "of", len(p), "(excluded is_impossible:", int(p.is_impossible.sum()), ")")
print(out.head(4).round(4).to_string(index=False))
print("\nCOPQ total   :", round(dv.cost_lost.sum(), 2))
print("Scrap cost   :", round(dv[dv.disposition == "Scrap"].cost_lost.sum(), 2))
print("Rework cost  :", round(dv[dv.disposition == "Rework"].cost_lost.sum(), 2))
print("Defect qty   :", int(dv.quantity.sum()))
print("COPQ/1000 u  :", round(dv.cost_lost.sum() / v.total_units.sum() * 1000, 3))
out.to_csv("validation_reference.csv", index=False)
