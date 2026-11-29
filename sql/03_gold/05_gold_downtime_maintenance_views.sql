/* ============================================================
   SMART FACTORY DATA WAREHOUSE
   File: 05_gold_downtime_maintenance_views.sql
   Purpose: Gold views for downtime Pareto, micro-stops, MTBF / MTTR

   Notes:
   - Downtime minutes are the recorded event durations. Overlapping
     events (flagged by the cleaning step) are not removed here.
   - Missing downtime reason shows up as 'Unknown' (key -1).
   - MTBF = machine RunTimeMin in the month / number of failures.
     MTTR = repair minutes (ClosedAt - OpenedAt) / failures that have a
     ClosedAt. A failure = Corrective work order with Status = Completed.
   - Months are plant-day months (same DateKey rule as the facts).
   Safe to re-run (CREATE OR ALTER).
   ============================================================ */

USE smartfactory;
GO

/* Downtime Pareto by reason (with cumulative %) */
CREATE OR ALTER VIEW gold.v_downtime_pareto AS
WITH r AS (
    SELECT
        dr.DowntimeReasonKey,
        dr.ReasonName,
        dr.Category,
        dr.IsPlanned,
        COUNT(*)                                AS Events,
        SUM(CAST(d.DurationMin AS FLOAT))       AS DowntimeMin
    FROM dw.FactDowntime d
    JOIN dw.DimDowntimeReason dr
        ON dr.DowntimeReasonKey = d.DowntimeReasonKey
    GROUP BY dr.DowntimeReasonKey, dr.ReasonName, dr.Category, dr.IsPlanned
)
SELECT
    r.DowntimeReasonKey,
    r.ReasonName,
    r.Category,
    r.IsPlanned,
    r.Events,
    CAST(r.DowntimeMin AS DECIMAL(19,2)) AS DowntimeMin,
    RANK() OVER (ORDER BY r.DowntimeMin DESC) AS ParetoRank,
    CAST(100.0 * r.DowntimeMin / NULLIF(SUM(r.DowntimeMin) OVER (), 0)
         AS DECIMAL(8,2)) AS PctOfTotal,
    CAST(100.0 * SUM(r.DowntimeMin) OVER (
             ORDER BY r.DowntimeMin DESC, r.DowntimeReasonKey
             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
         / NULLIF(SUM(r.DowntimeMin) OVER (), 0) AS DECIMAL(8,2)) AS CumulativePct
FROM r;
GO

/* Micro-stops and total stops per day / line / machine */
CREATE OR ALTER VIEW gold.v_micro_stops AS
SELECT
    d.DateKey,
    d.LineKey,
    d.MachineKey,
    m.MachineID,
    m.MachineName,
    COUNT(*)                                                       AS TotalStops,
    CAST(SUM(CAST(d.DurationMin AS FLOAT)) AS DECIMAL(19,2))       AS TotalStopMin,
    SUM(CASE WHEN d.IsMicroStop = 1 THEN 1 ELSE 0 END)             AS MicroStops,
    CAST(SUM(CASE WHEN d.IsMicroStop = 1
                  THEN CAST(d.DurationMin AS FLOAT) ELSE 0 END)
         AS DECIMAL(19,2))                                         AS MicroStopMin
FROM dw.FactDowntime d
JOIN dw.DimMachine m
    ON m.MachineKey = d.MachineKey
GROUP BY d.DateKey, d.LineKey, d.MachineKey, m.MachineID, m.MachineName;
GO

/* MTBF / MTTR per machine per month */
CREATE OR ALTER VIEW gold.v_mtbf_mttr AS
WITH run AS (
    SELECT
        p.MachineKey,
        dd.YearNumber,
        dd.MonthNumber,
        SUM(CAST(p.RunTimeMin AS FLOAT)) AS RunTimeMin
    FROM dw.FactProduction p
    JOIN dw.DimDate dd
        ON dd.DateKey = p.DateKey
    GROUP BY p.MachineKey, dd.YearNumber, dd.MonthNumber
),
fail AS (
    SELECT
        w.MachineKey,
        dd.YearNumber,
        dd.MonthNumber,
        COUNT(*) AS Failures,
        SUM(CASE WHEN w.ClosedAt IS NOT NULL THEN 1 ELSE 0 END) AS FailuresWithRepairTime,
        SUM(CASE WHEN w.ClosedAt IS NOT NULL
                 THEN CAST(DATEDIFF(MINUTE, w.OpenedAt, w.ClosedAt) AS FLOAT)
                 ELSE 0 END) AS RepairMin
    FROM dw.FactMaintenance w
    JOIN dw.DimDate dd
        ON dd.DateKey = w.OpenedDateKey
    WHERE w.WOType = 'Corrective'
      AND w.Status = 'Completed'
    GROUP BY w.MachineKey, dd.YearNumber, dd.MonthNumber
)
SELECT
    r.MachineKey,
    m.MachineID,
    m.MachineName,
    r.YearNumber,
    r.MonthNumber,
    CAST(r.RunTimeMin AS DECIMAL(19,2))              AS RunTimeMin,
    ISNULL(f.Failures, 0)                            AS Failures,
    ISNULL(f.FailuresWithRepairTime, 0)              AS FailuresWithRepairTime,
    CAST(ISNULL(f.RepairMin, 0) AS DECIMAL(19,2))    AS RepairMin,
    CAST(r.RunTimeMin / NULLIF(f.Failures, 0) AS DECIMAL(19,2))                AS MTBF_Min,
    CAST(f.RepairMin / NULLIF(f.FailuresWithRepairTime, 0) AS DECIMAL(19,2))   AS MTTR_Min
FROM run r
JOIN dw.DimMachine m
    ON m.MachineKey = r.MachineKey
LEFT JOIN fail f
    ON  f.MachineKey  = r.MachineKey
    AND f.YearNumber  = r.YearNumber
    AND f.MonthNumber = r.MonthNumber;
GO

/* ------------------------------------------------------------
   Quick checks
   ------------------------------------------------------------ */
SELECT TOP 10 * FROM gold.v_downtime_pareto ORDER BY ParetoRank;

SELECT COUNT(*) AS Rows_, SUM(MicroStops) AS MicroStops, SUM(TotalStops) AS TotalStops
FROM gold.v_micro_stops;

SELECT TOP 10 * FROM gold.v_mtbf_mttr ORDER BY MachineKey, YearNumber, MonthNumber;
