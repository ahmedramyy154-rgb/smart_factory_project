# BI Lead Handoff - Smart Factory OEE & Scrap Analytics

Branch: `bi-lead`. Scope: production / orders / defects cleaning (done earlier), Power BI model, DAX, defect and COPQ SQL views, Page 3 (Quality, Scrap & Root Cause).

## 1. What is in this delivery
| Path | Content |
|---|---|
| `powerbi/smart_factory_pbip/` | Power BI project: semantic model (10 tables, 9 active + 2 inactive relationships, 26 measures, 7 calculated columns) and Page 3 with 16 visuals |
| `dax/smart_factory_measures.dax` | Same measures as plain text (for review, or to paste into a .pbix) |
| `sql/sql_setup_load_postgres.sql` | Creates the `dw` tables and loads the cleaned CSVs (run first) |
| `sql/gold_views_bi.sql` | `gold.v_oee_machine_day`, `v_defects_by_type_detail`, `v_defects_by_type`, `v_copq`, `v_defect_root_cause` + validation queries (run second) |
| `python/validate_kpis.py` | Reference KPIs for validation (#35); writes `validation_reference.csv` |
| `docs/power_query_fixes.m` | Duplicate-removal steps applied in Power Query |

## 2. How to open the Power BI project
1. Power BI Desktop (Windows) with Preview features "Power BI Project (.pbip)" and "TMDL format" enabled.
2. Open `powerbi/smart_factory_pbip/smart_factory.pbip`.
3. Home > Transform data > Edit parameters > set `DataFolder` to the repo's `data` folder (must contain `clean\` and `raw\`). Refresh.
4. Only one person edits the project at a time; merge by pull request.

## 3. KPI definitions (identical in DAX, SQL, Python)
* Rows with `is_impossible = TRUE` (477) are excluded from production KPIs. Defects use `is_valid_record = TRUE` only.
* Availability = SUM(run_time_min) / SUM(planned_time_min)
* Performance = SUM(total_units / ideal_rate_per_hour x 60) / SUM(run_time_min)
* Quality = SUM(good_units) / SUM(total_units)
* OEE = Availability x Performance x Quality (pooled sums, never averaged percentages)
* Scrap Rate = SUM(scrap_units) / SUM(total_units)
* COPQ = SUM(cost_lost) on valid defect records = scrap cost + rework cost

## 4. Reference numbers (all filters cleared) - use for validation
| KPI | Value |
|---|---|
| OEE / Availability / Performance / Quality | 78.64% / 87.73% / 91.18% / 98.30% |
| Scrap rate | 1.15% |
| Units total | 201,530,994 |
| COPQ / scrap cost / rework cost | 463,966.85 / 426,551.39 / 37,415.46 |
| Defect quantity | 2,977,540 |
| OEE by shift | Evening 81.37%, Morning 77.52%, Night 76.78% |
| Scrap rate by shift | Night 1.56%, Evening 0.99%, Morning 0.95% |
| Top defect types by cost | Leaking Bottle 53,149.16; Seam Defect 47,050.11; Carton Damage 33,700.82 |

SQL and pandas were verified to give these exact values.

## 5. Key insights (for the deck / Domain Lead)
1. Top 10 defect types = 60% of COPQ; Assembly category = 43%.
2. Night shift has the worst quality: scrap 1.56% vs about 0.97% on other shifts.
3. Machine 3 is the worst machine (Quality 93.8%, scrap 2.8%).
4. Still Water PET line has the highest scrap rate (1.55%).
5. New operators (0-1 yr) scrap 1.27% vs 1.03% for 6+ yrs. Temperature is a weak driver (1.21% vs 1.13%).
6. Suppliers Plant RO Unit (2.78%) and DeltaPlast (2.47%) show the highest scrap rates - a lead to confirm with the correlation analysis (#26).
7. OEE 78.6% vs 85% target; the gap is Availability and Performance, not Quality.

## 6. Data-quality actions to add to the decision log
| Table | Issue | Rows | Action |
|---|---|---|---|
| dim_operator | duplicate operator_id (48, 52) | 2 | keep first |
| dim_material_batch | duplicate batch_id | 3 | keep first |
| dim_material_batch | B2507-NIL has grades A and C | 1 | kept A, Domain to confirm |
| dim_material_batch | `supplier` has 28 spellings of 17 suppliers | - | not used; dim_supplier names via supplier_code |
| dim_operator | `is_certified` has 9 spellings | - | mapped in calculated column |
| fact_production | order_id blank | 903 | kept; line shows (Blank) |
| fact_production | is_impossible | 477 | excluded from KPIs |
| fact_defects | not is_valid_record | 5,598 | excluded from defect KPIs |

## 7. Requests to teammates
* **DW Lead:** run `sql/sql_setup_load_postgres.sql` then `sql/gold_views_bi.sql`; confirm row counts and the validation queries at the bottom of the second file. Change the `dw` schema name if yours differs.
* **BI Designer:** all measures are in the `_Measures` table (OEE, Availability, Performance, Quality, Scrap Rate, Downtime %, Units Total/Good, OEE Target). Page 3 is built; please apply the theme.
* **Python Lead + Domain Lead (validation #35):** compare `python/validate_kpis.py` output with the Power BI cards and the SQL results.
* **Domain Lead - decisions needed:** (a) OEE target (0.85 is a placeholder); (b) Run Min uses recorded `run_time_min`, not Planned minus Downtime (they differ in 643 valid rows); (c) correct quality grade for B2507-NIL; (d) is there a `dim_machine` file to import (only `machine_id` exists; values 0 and 99 are invalid).

## 8. Known limitations
* The model reads the cleaned CSV files directly; the SQL Gold views return the same totals and are the documented source of truth.
* Page 3 matrix colour gradient and an optional Pareto Top-10 filter are applied manually in Desktop.
