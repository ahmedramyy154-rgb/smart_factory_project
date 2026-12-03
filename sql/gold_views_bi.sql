-- =====================================================================
-- Task #27  Gold views: defects, COPQ & drill-down   (BI Lead)
-- Built against the REAL cleaned tables found in smart_f_project.pbix:
--   fact_production_clean, fact_defects_clean, fact_production_orders_clean,
--   dim_defect_type, dim_shift, dim_line, dim_operator, dim_material_batch, dim_supplier
-- CHANGE ME: schema name "dw" if the DW Lead loaded the tables elsewhere.
-- Syntax is PostgreSQL-compatible (also runs on DuckDB; SQL Server: replace
-- CREATE OR REPLACE VIEW with CREATE OR ALTER VIEW and "NOT x" with "x = 0").
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS gold;

-- ---------------------------------------------------------------------
-- 0. OEE by machine / shift / day  (additive columns only -> DAX can pool)
--    Skip if the DW Lead's gold OEE view already exists (task #16).
--    Rule: rows flagged is_impossible are EXCLUDED from KPIs (not deleted).
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW gold.v_oee_machine_day AS
SELECT  p.date                                              AS date_key,
        p.machine_id,
        p.shift_id,
        o.line_id,
        SUM(p.planned_time_min)                             AS planned_min,
        SUM(p.run_time_min)                                 AS run_min,
        SUM(p.downtime_min)                                 AS downtime_min,
        SUM(1.0 * p.total_units / p.ideal_rate_per_hour * 60) AS ideal_min,
        SUM(p.total_units)                                  AS units_total,
        SUM(p.good_units)                                   AS units_good,
        SUM(p.scrap_units)                                  AS units_scrap,
        SUM(p.rework_units)                                 AS units_rework
FROM    dw.fact_production_clean p
LEFT JOIN dw.fact_production_orders_clean o ON o.order_id = p.order_id
WHERE   NOT p.is_impossible
GROUP BY p.date, p.machine_id, p.shift_id, o.line_id;

-- ---------------------------------------------------------------------
-- 1. Defect detail: one row per VALID defect record, with every drill column.
--    dim_operator and dim_material_batch contain duplicate keys in the raw
--    dims, so they are de-duplicated here (first row per key) to avoid
--    double-counting defect cost.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW gold.v_defects_by_type_detail AS
WITH batch AS (
    SELECT batch_id, supplier_code
    FROM (SELECT batch_id, supplier_code,
                 ROW_NUMBER() OVER (PARTITION BY batch_id ORDER BY received_date) AS rn
          FROM dw.dim_material_batch) x
    WHERE rn = 1
),
oper AS (
    SELECT operator_id, prior_experience_years
    FROM (SELECT operator_id, prior_experience_years,
                 ROW_NUMBER() OVER (PARTITION BY operator_id ORDER BY hire_date) AS rn
          FROM dw.dim_operator) x
    WHERE rn = 1
)
SELECT  f.defect_record_id,
        p.date                                  AS date_key,
        o.line_id,
        p.machine_id,
        sh.shift_name,
        dt.defect_name                          AS defect_type_name,
        dt.defect_category,
        UPPER(f.disposition)                    AS outcome,          -- SCRAP / REWORK
        sup.supplier_name,
        op.prior_experience_years,
        CASE WHEN op.prior_experience_years IS NULL THEN 'Unknown'
             WHEN op.prior_experience_years < 1  THEN '0-1 yr'
             WHEN op.prior_experience_years < 3  THEN '1-3 yrs'
             WHEN op.prior_experience_years < 6  THEN '3-6 yrs'
             ELSE '6+ yrs' END                  AS experience_band,
        d.avg_ambient_temp_c,
        p.order_id,
        f.quantity                              AS defect_qty,
        f.cost_lost                             AS defect_cost
FROM    dw.fact_defects_clean f
JOIN    dw.fact_production_clean p   ON p.production_id = f.production_id
JOIN    dw.dim_defect_type dt        ON dt.defect_id    = f.defect_id
LEFT JOIN dw.dim_shift sh            ON sh.shift_id     = p.shift_id
LEFT JOIN dw.fact_production_orders_clean o ON o.order_id = p.order_id
LEFT JOIN batch b                    ON b.batch_id      = p.batch_id
LEFT JOIN dw.dim_supplier sup        ON sup.supplier_code = b.supplier_code
LEFT JOIN oper op                    ON op.operator_id  = p.operator_id
LEFT JOIN dw.dim_date d              ON d.date          = p.date
WHERE   f.is_valid_record;            -- drops invalid FK / qty / missing cost rows

-- ---------------------------------------------------------------------
-- 2. Defects by type (Pareto source)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW gold.v_defects_by_type AS
SELECT  defect_type_name, defect_category, machine_id, shift_name, date_key,
        SUM(defect_qty)  AS defect_qty,
        SUM(defect_cost) AS defect_cost
FROM    gold.v_defects_by_type_detail
GROUP BY defect_type_name, defect_category, machine_id, shift_name, date_key;

-- ---------------------------------------------------------------------
-- 3. COPQ = cost of poor quality = scrap cost + rework cost
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW gold.v_copq AS
SELECT  date_key, machine_id,
        SUM(CASE WHEN outcome = 'SCRAP'  THEN defect_cost ELSE 0 END) AS scrap_cost,
        SUM(CASE WHEN outcome = 'REWORK' THEN defect_cost ELSE 0 END) AS rework_cost,
        SUM(defect_cost)                                              AS copq_total
FROM    gold.v_defects_by_type_detail
GROUP BY date_key, machine_id;

-- ---------------------------------------------------------------------
-- 4. Root-cause view (drill: line > machine > shift > defect > supplier / operator / temp / order)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW gold.v_defect_root_cause AS
SELECT  line_id, machine_id, shift_name, defect_type_name, supplier_name,
        experience_band,
        CASE WHEN avg_ambient_temp_c IS NULL THEN 'Unknown'
             WHEN avg_ambient_temp_c < 25 THEN '<25C'
             WHEN avg_ambient_temp_c < 32 THEN '25-32C'
             ELSE '32C+' END                    AS temp_band,
        order_id,
        SUM(defect_qty)  AS defect_qty,
        SUM(defect_cost) AS defect_cost
FROM    gold.v_defects_by_type_detail
GROUP BY line_id, machine_id, shift_name, defect_type_name, supplier_name,
         experience_band,
         CASE WHEN avg_ambient_temp_c IS NULL THEN 'Unknown'
              WHEN avg_ambient_temp_c < 25 THEN '<25C'
              WHEN avg_ambient_temp_c < 32 THEN '25-32C'
              ELSE '32C+' END,
         order_id;

-- ---------------------------------------------------------------------
-- 5. VALIDATION QUERIES  (run, then compare with the DAX card + Python)
-- ---------------------------------------------------------------------
-- 5a. OEE pooled from sums (expected ~ 78.64 %)
SELECT SUM(run_min)*1.0/SUM(planned_min)                                         AS availability,
       SUM(ideal_min)/SUM(run_min)                                               AS performance,
       SUM(units_good)*1.0/SUM(units_total)                                      AS quality,
       (SUM(run_min)*1.0/SUM(planned_min))*(SUM(ideal_min)/SUM(run_min))
         *(SUM(units_good)*1.0/SUM(units_total))                                 AS oee
FROM gold.v_oee_machine_day;
-- 5b. COPQ (expected 463,966.85 ; scrap 426,551.39 ; rework 37,415.46)
SELECT SUM(scrap_cost), SUM(rework_cost), SUM(copq_total) FROM gold.v_copq;
-- 5c. Pareto top 5 (expected Leaking Bottle 53,149.16 first)
SELECT defect_type_name, SUM(defect_cost) c FROM gold.v_defects_by_type GROUP BY 1 ORDER BY c DESC LIMIT 5;
