-- =====================================================================
-- SQL setup for BI Lead: create the dw tables from the cleaned CSVs, then
-- run gold_views_bi.sql.  Order:  1) this file   2) gold_views_bi.sql
-- PostgreSQL. Run in psql (the \copy lines are psql commands).
-- CHANGE ME: the folder in the \copy lines (repo root).
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS dw;

CREATE TABLE IF NOT EXISTS dw.fact_production_clean (
  production_id INT, date DATE, shift_id INT, machine_id INT, product_id INT, operator_id INT,
  batch_id TEXT, planned_time_min INT, downtime_min INT, run_time_min INT, ideal_rate_per_hour INT,
  total_units INT, good_units INT, defective_units INT, scrap_units INT, rework_units INT,
  order_id TEXT, entry_source TEXT, is_missing_date BOOLEAN, is_orphan_batch BOOLEAN,
  is_invalid_machine BOOLEAN, is_orphan_order BOOLEAN, is_impossible BOOLEAN);

CREATE TABLE IF NOT EXISTS dw.fact_defects_clean (
  defect_record_id INT, production_id INT, defect_id INT, quantity INT, disposition TEXT,
  cost_lost NUMERIC(12,2), is_invalid_fk BOOLEAN, is_invalid_qty BOOLEAN,
  is_missing_cost BOOLEAN, is_valid_record BOOLEAN);

CREATE TABLE IF NOT EXISTS dw.fact_production_orders_clean (
  order_id TEXT, line_id TEXT, product_id INT, planned_start_date DATE, actual_end_date DATE,
  due_date DATE, planned_qty INT, produced_good_qty INT, fill_rate NUMERIC, status TEXT,
  priority TEXT, customer_channel TEXT, is_anomalous_order BOOLEAN, fill_rate_clean NUMERIC);

CREATE TABLE IF NOT EXISTS dw.dim_date (
  date DATE, day INT, week INT, month INT, month_name TEXT, quarter INT, year INT, weekday_name TEXT,
  is_weekend BOOLEAN, is_plant_day BOOLEAN, is_holiday BOOLEAN, holiday_name TEXT, is_ramadan BOOLEAN,
  season TEXT, avg_ambient_temp_c NUMERIC);
CREATE TABLE IF NOT EXISTS dw.dim_defect_type (defect_id INT, defect_name TEXT, defect_category TEXT, is_reworkable BOOLEAN);
CREATE TABLE IF NOT EXISTS dw.dim_shift (shift_id INT, shift_name TEXT, start_time TEXT, end_time TEXT, planned_minutes INT);
CREATE TABLE IF NOT EXISTS dw.dim_supplier (supplier_id INT, supplier_code TEXT, supplier_name TEXT, country TEXT, material_type TEXT, lead_time_days INT);
CREATE TABLE IF NOT EXISTS dw.dim_operator (operator_id INT, operator_name TEXT, line_id TEXT, shift_id INT, hire_date DATE,
  prior_experience_years NUMERIC, certification_date DATE, is_certified TEXT);
CREATE TABLE IF NOT EXISTS dw.dim_material_batch (batch_id TEXT, supplier_code TEXT, supplier TEXT, material_type TEXT, received_date DATE, quality_grade TEXT);
CREATE TABLE IF NOT EXISTS dw.dim_line (line_id TEXT, line_name TEXT, product_category TEXT, building TEXT, shifts_per_day INT, operating_days TEXT);

-- psql only (one line each):
\copy dw.fact_production_clean        FROM 'data/clean/fact_production_clean.csv'        CSV HEADER
\copy dw.fact_defects_clean           FROM 'data/clean/fact_defects_clean.csv'           CSV HEADER
\copy dw.fact_production_orders_clean FROM 'data/clean/fact_production_orders_clean.csv' CSV HEADER
\copy dw.dim_date                     FROM 'data/raw/dim_date.csv'                       CSV HEADER
\copy dw.dim_defect_type              FROM 'data/raw/dim_defect_type.csv'                CSV HEADER
\copy dw.dim_shift                    FROM 'data/raw/dim_shift.csv'                      CSV HEADER
\copy dw.dim_supplier                 FROM 'data/raw/dim_supplier.csv'                   CSV HEADER
\copy dw.dim_operator                 FROM 'data/raw/dim_operator.csv'                   CSV HEADER
\copy dw.dim_material_batch           FROM 'data/raw/dim_material_batch.csv'             CSV HEADER
\copy dw.dim_line                     FROM 'data/raw/dim_line.csv'                       CSV HEADER

-- Row-count check (expected: 34527 / 157073 / 1897 / 546 / 30 / 3 / 17 / 88 / 1346 / 5)
SELECT 'fact_production_clean' t, COUNT(*) FROM dw.fact_production_clean UNION ALL
SELECT 'fact_defects_clean', COUNT(*) FROM dw.fact_defects_clean UNION ALL
SELECT 'fact_production_orders_clean', COUNT(*) FROM dw.fact_production_orders_clean UNION ALL
SELECT 'dim_operator', COUNT(*) FROM dw.dim_operator UNION ALL
SELECT 'dim_material_batch', COUNT(*) FROM dw.dim_material_batch;
