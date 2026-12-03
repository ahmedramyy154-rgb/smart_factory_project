# BI Lead Documentation — Smart Factory OEE & Scrap Analytics (Tasks #38, #40)

## 1. Pipeline Overview & Golden Rules
- **Golden Rule 1**: Never edit `data/raw/`. Python reads from `data/raw/` and writes to `data/clean/`.
- **Golden Rule 2**: Every cleaning rule is logged in `logs/decision_log_bi.csv` with `table`, `issue`, `rows_affected`, `action`, and `reason`.
- **Golden Rule 3**: Never average percentages. Always sum additive numerators and denominators first, then divide (`DIVIDE()` in DAX, `NULLIF()` in SQL).
- **Golden Rule 4**: Power BI connects **only** to `gold.*` views (`sql/gold_views_bi.sql`), never staging (`stg_*`) or raw tables.

## 2. Cleaning Summary (`clean_production.py` & `clean_defects.py`)
| Table | Raw Rows | Clean Rows | Valid for KPIs | Key Issues Fixed / Flagged |
|---|---:|---:|---:|---|
| `fact_production_orders` | 1,902 | 1,897 | 1,897 | 5 exact dups dropped; `status` normalized; mixed dates parsed to `YYYY-MM-DD`; anomalous `fill_rate`/missing `planned_qty` flagged |
| `fact_production` | 34,727 | 34,527 | 34,050 | 200 exact dups dropped; `shift_id` text mapped to 1/2/3; `batch_id` trimmed/uppercased/`_`->`-`; 29 invalid `machine_id` & impossible rows flagged (`is_impossible`) |
| `fact_defects` | 158,008 | 157,073 | 151,475 | 935 exact dups dropped; `disposition` mapped to `Scrap`/`Rework`; text quantities (`'5 pcs'`) & currency/comma costs (`'$0.30'`, `'0,38'`) parsed; missing/zero `cost_lost` recomputed; negative/100x outlier quantities & orphan FKs flagged |

## 3. Data Dictionary (BI Lead Cleaned Columns Added)
- `fact_production_orders_clean.csv`: `is_anomalous_order` (BOOLEAN), `fill_rate_clean` (NUMERIC(6,3))
- `fact_production_clean.csv`: `is_missing_date`, `is_orphan_batch`, `is_invalid_machine`, `is_orphan_order`, `is_impossible` (BOOLEAN flags so no raw rows are silently lost)
- `fact_defects_clean.csv`: `is_invalid_fk`, `is_invalid_qty`, `is_missing_cost`, `is_valid_record` (BOOLEAN flags)

## 4. Validation Results (Python == SQL)
Verified via `python/validate_bi_kpis.py`:
- **Availability**: `87.7346%` (Python = SQL, diff = `0.00e+00`)
- **Performance**: `91.1263%` (Python = SQL, diff = `3.22e-15`)
- **Quality**: `98.2999%` (Python = SQL, diff = `0.00e+00`)
- **Factory OEE**: `78.5901%` (Python = SQL, diff = `2.89e-15`)
- **Scrap/Defective Rate**: `1.7001%` (Python = SQL, diff = `0.00e+00`)
- **Valid Defect Qty**: `2,977,540` (Python = SQL, diff = `0.00e+00`)
- **Total COPQ**: `$463,966.85` (Python = SQL, diff = `1.63e-08`)

## 5. Q&A Prep (Task #40)
- **Why never average percentages?** Averaging machine or shift OEEs weights a short or low-volume shift equally with a full high-volume shift. Pooling numerators and denominators (`SUM(run_min)/SUM(planned_min)`) gives the true plant-wide OEE (78.59% vs 78.5% simple average).
- **Why does Power BI read only Gold views?** Gold views enforce business logic, filter out flagged `is_impossible` / `is_invalid_fk` records, and guarantee that SQL, Python, and Power BI produce identical KPIs.
- **How was scrap cost computed?** `quantity * unit_cost * value_added_factor` (and `25%` of that for `Rework`), using `dim_product.unit_cost` and `dim_machine.value_added_factor`.
