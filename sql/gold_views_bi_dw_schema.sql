-- =============================================================================
-- Smart Factory v2 - BI Lead Gold Views (PostgreSQL)
-- Author: BI Lead (Tasks #20, #27)
-- Rule: Power BI connects ONLY to gold.* views, never staging or raw tables.
--       All KPIs (OEE, Scrap Rate) use pooled sums, never averaged percentages.
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS gold;

-- 1. Gold OEE Machine-Day-Shift View (additive columns for DAX & SQL OEE)
CREATE OR REPLACE VIEW gold.v_oee_machine_day AS
SELECT
    d.date                                          AS date_key,
    d.year,
    d.month,
    d.month_name,
    d.week,
    d.season,
    d.is_ramadan,
    d.avg_ambient_temp_c,
    m.line_id,
    l.line_name,
    m.machine_id,
    m.machine_name,
    m.asset_tag,
    m.process_stage,
    s.shift_id,
    s.shift_name,
    p.product_id,
    pr.product_name,
    p.operator_id,
    p.batch_id,
    SUM(p.planned_time_min)                         AS planned_min,
    SUM(p.downtime_min)                             AS downtime_min,
    SUM(p.run_time_min)                             AS run_min,
    SUM(p.run_time_min / 60.0 * p.ideal_rate_per_hour) AS ideal_units,
    SUM(p.total_units)                              AS units_total,
    SUM(p.good_units)                               AS units_good,
    SUM(p.defective_units)                          AS units_defective,
    SUM(p.scrap_units)                              AS units_scrap,
    SUM(p.rework_units)                             AS units_rework
FROM dw.fact_production p
JOIN dw.dim_date d      ON d.date = p.date
JOIN dw.dim_machine m   ON m.machine_id = p.machine_id
JOIN dw.dim_line l      ON l.line_id = m.line_id
JOIN dw.dim_shift s     ON s.shift_id = p.shift_id
LEFT JOIN dw.dim_product pr ON pr.product_id = p.product_id
WHERE COALESCE(p.is_impossible, FALSE) = FALSE
GROUP BY
    d.date, d.year, d.month, d.month_name, d.week, d.season, d.is_ramadan, d.avg_ambient_temp_c,
    m.line_id, l.line_name, m.machine_id, m.machine_name, m.asset_tag, m.process_stage,
    s.shift_id, s.shift_name, p.product_id, pr.product_name, p.operator_id, p.batch_id;

-- 2. Gold Defects by Type (for Pareto & trend visuals)
CREATE OR REPLACE VIEW gold.v_defects_by_type AS
SELECT
    p.date                                          AS date_key,
    m.line_id,
    m.machine_id,
    m.machine_name,
    s.shift_name,
    dt.defect_id,
    dt.defect_name,
    dt.defect_category,
    dt.is_reworkable,
    fd.disposition,
    SUM(fd.quantity)                                AS defect_qty,
    SUM(fd.cost_lost)                               AS defect_cost
FROM dw.fact_defects fd
JOIN dw.fact_production p   ON p.production_id = fd.production_id
JOIN dw.dim_defect_type dt  ON dt.defect_id = fd.defect_id
JOIN dw.dim_machine m       ON m.machine_id = p.machine_id
JOIN dw.dim_shift s         ON s.shift_id = p.shift_id
WHERE COALESCE(fd.is_valid_record, TRUE) = TRUE
  AND COALESCE(p.is_impossible, FALSE) = FALSE
GROUP BY
    p.date, m.line_id, m.machine_id, m.machine_name, s.shift_name,
    dt.defect_id, dt.defect_name, dt.defect_category, dt.is_reworkable, fd.disposition;

-- 3. Gold Cost of Poor Quality (COPQ) View
CREATE OR REPLACE VIEW gold.v_copq AS
SELECT
    p.date                                          AS date_key,
    m.line_id,
    m.machine_id,
    m.machine_name,
    s.shift_name,
    SUM(CASE WHEN fd.disposition = 'Scrap'  THEN fd.cost_lost ELSE 0 END) AS scrap_cost,
    SUM(CASE WHEN fd.disposition = 'Rework' THEN fd.cost_lost ELSE 0 END) AS rework_cost,
    SUM(fd.cost_lost)                               AS copq_total,
    SUM(fd.quantity)                                AS defect_qty_total
FROM dw.fact_defects fd
JOIN dw.fact_production p   ON p.production_id = fd.production_id
JOIN dw.dim_machine m       ON m.machine_id = p.machine_id
JOIN dw.dim_shift s         ON s.shift_id = p.shift_id
WHERE COALESCE(fd.is_valid_record, TRUE) = TRUE
  AND COALESCE(p.is_impossible, FALSE) = FALSE
GROUP BY p.date, m.line_id, m.machine_id, m.machine_name, s.shift_name;

-- 4. Gold Defects Root-Cause Drill-Down View (Page 3: line -> machine -> shift -> supplier -> operator -> temp)
CREATE OR REPLACE VIEW gold.v_defects_drilldown AS
SELECT
    p.date                                          AS date_key,
    d.avg_ambient_temp_c,
    CASE
        WHEN d.avg_ambient_temp_c <= 25 THEN '<=25 C'
        WHEN d.avg_ambient_temp_c <= 30 THEN '25-30 C'
        WHEN d.avg_ambient_temp_c <= 34 THEN '30-34 C'
        ELSE '>34 C'
    END                                             AS temp_band,
    m.line_id,
    m.machine_id,
    m.machine_name,
    s.shift_name,
    pr.product_name,
    p.order_id,
    p.batch_id,
    mb.quality_grade                                AS batch_quality_grade,
    sup.supplier_code,
    sup.supplier_name,
    op.operator_name,
    op.is_certified                                 AS operator_certified,
    op.prior_experience_years,
    dt.defect_name,
    dt.defect_category,
    fd.disposition,
    SUM(fd.quantity)                                AS defect_qty,
    SUM(fd.cost_lost)                               AS defect_cost
FROM dw.fact_defects fd
JOIN dw.fact_production p       ON p.production_id = fd.production_id
JOIN dw.dim_date d              ON d.date = p.date
JOIN dw.dim_machine m           ON m.machine_id = p.machine_id
JOIN dw.dim_shift s             ON s.shift_id = p.shift_id
JOIN dw.dim_defect_type dt      ON dt.defect_id = fd.defect_id
LEFT JOIN dw.dim_product pr     ON pr.product_id = p.product_id
LEFT JOIN dw.dim_operator op    ON op.operator_id = p.operator_id
LEFT JOIN dw.dim_material_batch mb ON mb.batch_id = p.batch_id
LEFT JOIN dw.dim_supplier sup   ON sup.supplier_code = mb.supplier_code
WHERE COALESCE(fd.is_valid_record, TRUE) = TRUE
  AND COALESCE(p.is_impossible, FALSE) = FALSE
GROUP BY
    p.date, d.avg_ambient_temp_c, m.line_id, m.machine_id, m.machine_name, s.shift_name,
    pr.product_name, p.order_id, p.batch_id, mb.quality_grade, sup.supplier_code, sup.supplier_name,
    op.operator_name, op.is_certified, op.prior_experience_years,
    dt.defect_name, dt.defect_category, fd.disposition;
