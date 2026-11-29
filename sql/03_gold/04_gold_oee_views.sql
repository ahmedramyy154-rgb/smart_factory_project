/* ============================================================
   SMART FACTORY DATA WAREHOUSE
   File: 04_gold_oee_views.sql
   Purpose: Gold OEE views (factory / line / machine / shift / day)

   OEE is always computed from POOLED SUMS, never as an average of
   percentages:
     Availability = SUM(RunTimeMin) / SUM(PlannedTimeMin)
     Performance  = SUM(TotalUnits) / SUM(RunTimeMin * IdealRatePerHour / 60)
     Quality      = SUM(GoodUnits)  / SUM(TotalUnits)
     OEE          = Availability * Performance * Quality

   The sum columns are exposed too, so Power BI can re-aggregate correctly.
   At small grains (machine x shift x day) a ratio can exceed 1.0 because of
   source data differences - review those rows before trusting them.

   The existing view dw.v_OEE_Machine_Shift_Date is not touched.
   Safe to re-run (CREATE OR ALTER).
   ============================================================ */

USE smartfactory;
GO

/* Whole factory, one row. OEE here should be 0.7874. */
CREATE OR ALTER VIEW gold.v_oee_factory AS
WITH s AS (
    SELECT
        SUM(CAST(p.PlannedTimeMin AS FLOAT)) AS PlannedTimeMin,
        SUM(CAST(p.RunTimeMin AS FLOAT)) AS RunTimeMin,
        SUM(CAST(p.DowntimeMin AS FLOAT)) AS DowntimeMin,
        SUM(CAST(p.TotalUnits AS FLOAT)) AS TotalUnits,
        SUM(CAST(p.GoodUnits AS FLOAT)) AS GoodUnits,
        SUM(CAST(p.RunTimeMin AS FLOAT) * p.IdealRatePerHour / 60.0) AS ExpectedUnits
    FROM dw.FactProduction p
)
SELECT
    CAST(s.PlannedTimeMin AS DECIMAL(19,2)) AS PlannedTimeMin,
    CAST(s.RunTimeMin AS DECIMAL(19,2))     AS RunTimeMin,
    CAST(s.DowntimeMin AS DECIMAL(19,2))    AS DowntimeMin,
    CAST(s.TotalUnits AS BIGINT)            AS TotalUnits,
    CAST(s.GoodUnits AS BIGINT)             AS GoodUnits,
    CAST(s.ExpectedUnits AS DECIMAL(19,2))  AS ExpectedUnits,
    CAST(s.RunTimeMin / NULLIF(s.PlannedTimeMin, 0) AS DECIMAL(10,4)) AS Availability,
    CAST(s.TotalUnits / NULLIF(s.ExpectedUnits, 0) AS DECIMAL(10,4))  AS Performance,
    CAST(s.GoodUnits / NULLIF(s.TotalUnits, 0) AS DECIMAL(10,4))      AS Quality,
    CAST((s.RunTimeMin / NULLIF(s.PlannedTimeMin, 0))
       * (s.TotalUnits / NULLIF(s.ExpectedUnits, 0))
       * (s.GoodUnits / NULLIF(s.TotalUnits, 0)) AS DECIMAL(10,4))    AS OEE
FROM s;
GO

/* OEE per production line */
CREATE OR ALTER VIEW gold.v_oee_line AS
WITH s AS (
    SELECT
        l.LineKey,
        l.LineID,
        l.LineName,
        SUM(CAST(p.PlannedTimeMin AS FLOAT)) AS PlannedTimeMin,
        SUM(CAST(p.RunTimeMin AS FLOAT)) AS RunTimeMin,
        SUM(CAST(p.DowntimeMin AS FLOAT)) AS DowntimeMin,
        SUM(CAST(p.TotalUnits AS FLOAT)) AS TotalUnits,
        SUM(CAST(p.GoodUnits AS FLOAT)) AS GoodUnits,
        SUM(CAST(p.RunTimeMin AS FLOAT) * p.IdealRatePerHour / 60.0) AS ExpectedUnits
    FROM dw.FactProduction p
    JOIN dw.DimLine l ON l.LineKey = p.LineKey
    GROUP BY l.LineKey, l.LineID, l.LineName
)
SELECT
    s.LineKey,
    s.LineID,
    s.LineName,
    CAST(s.PlannedTimeMin AS DECIMAL(19,2)) AS PlannedTimeMin,
    CAST(s.RunTimeMin AS DECIMAL(19,2))     AS RunTimeMin,
    CAST(s.DowntimeMin AS DECIMAL(19,2))    AS DowntimeMin,
    CAST(s.TotalUnits AS BIGINT)            AS TotalUnits,
    CAST(s.GoodUnits AS BIGINT)             AS GoodUnits,
    CAST(s.ExpectedUnits AS DECIMAL(19,2))  AS ExpectedUnits,
    CAST(s.RunTimeMin / NULLIF(s.PlannedTimeMin, 0) AS DECIMAL(10,4)) AS Availability,
    CAST(s.TotalUnits / NULLIF(s.ExpectedUnits, 0) AS DECIMAL(10,4))  AS Performance,
    CAST(s.GoodUnits / NULLIF(s.TotalUnits, 0) AS DECIMAL(10,4))      AS Quality,
    CAST((s.RunTimeMin / NULLIF(s.PlannedTimeMin, 0))
       * (s.TotalUnits / NULLIF(s.ExpectedUnits, 0))
       * (s.GoodUnits / NULLIF(s.TotalUnits, 0)) AS DECIMAL(10,4))    AS OEE
FROM s;
GO

/* OEE per machine (with its line) */
CREATE OR ALTER VIEW gold.v_oee_machine AS
WITH s AS (
    SELECT
        m.MachineKey,
        m.MachineID,
        m.MachineName,
        l.LineKey,
        l.LineID,
        l.LineName,
        SUM(CAST(p.PlannedTimeMin AS FLOAT)) AS PlannedTimeMin,
        SUM(CAST(p.RunTimeMin AS FLOAT)) AS RunTimeMin,
        SUM(CAST(p.DowntimeMin AS FLOAT)) AS DowntimeMin,
        SUM(CAST(p.TotalUnits AS FLOAT)) AS TotalUnits,
        SUM(CAST(p.GoodUnits AS FLOAT)) AS GoodUnits,
        SUM(CAST(p.RunTimeMin AS FLOAT) * p.IdealRatePerHour / 60.0) AS ExpectedUnits
    FROM dw.FactProduction p
    JOIN dw.DimMachine m ON m.MachineKey = p.MachineKey
    JOIN dw.DimLine l ON l.LineKey = p.LineKey
    GROUP BY m.MachineKey, m.MachineID, m.MachineName, l.LineKey, l.LineID, l.LineName
)
SELECT
    s.MachineKey,
    s.MachineID,
    s.MachineName,
    s.LineKey,
    s.LineID,
    s.LineName,
    CAST(s.PlannedTimeMin AS DECIMAL(19,2)) AS PlannedTimeMin,
    CAST(s.RunTimeMin AS DECIMAL(19,2))     AS RunTimeMin,
    CAST(s.DowntimeMin AS DECIMAL(19,2))    AS DowntimeMin,
    CAST(s.TotalUnits AS BIGINT)            AS TotalUnits,
    CAST(s.GoodUnits AS BIGINT)             AS GoodUnits,
    CAST(s.ExpectedUnits AS DECIMAL(19,2))  AS ExpectedUnits,
    CAST(s.RunTimeMin / NULLIF(s.PlannedTimeMin, 0) AS DECIMAL(10,4)) AS Availability,
    CAST(s.TotalUnits / NULLIF(s.ExpectedUnits, 0) AS DECIMAL(10,4))  AS Performance,
    CAST(s.GoodUnits / NULLIF(s.TotalUnits, 0) AS DECIMAL(10,4))      AS Quality,
    CAST((s.RunTimeMin / NULLIF(s.PlannedTimeMin, 0))
       * (s.TotalUnits / NULLIF(s.ExpectedUnits, 0))
       * (s.GoodUnits / NULLIF(s.TotalUnits, 0)) AS DECIMAL(10,4))    AS OEE
FROM s;
GO

/* OEE per shift */
CREATE OR ALTER VIEW gold.v_oee_shift AS
WITH s AS (
    SELECT
        sh.ShiftKey,
        sh.ShiftID,
        sh.ShiftName,
        SUM(CAST(p.PlannedTimeMin AS FLOAT)) AS PlannedTimeMin,
        SUM(CAST(p.RunTimeMin AS FLOAT)) AS RunTimeMin,
        SUM(CAST(p.DowntimeMin AS FLOAT)) AS DowntimeMin,
        SUM(CAST(p.TotalUnits AS FLOAT)) AS TotalUnits,
        SUM(CAST(p.GoodUnits AS FLOAT)) AS GoodUnits,
        SUM(CAST(p.RunTimeMin AS FLOAT) * p.IdealRatePerHour / 60.0) AS ExpectedUnits
    FROM dw.FactProduction p
    JOIN dw.DimShift sh ON sh.ShiftKey = p.ShiftKey
    GROUP BY sh.ShiftKey, sh.ShiftID, sh.ShiftName
)
SELECT
    s.ShiftKey,
    s.ShiftID,
    s.ShiftName,
    CAST(s.PlannedTimeMin AS DECIMAL(19,2)) AS PlannedTimeMin,
    CAST(s.RunTimeMin AS DECIMAL(19,2))     AS RunTimeMin,
    CAST(s.DowntimeMin AS DECIMAL(19,2))    AS DowntimeMin,
    CAST(s.TotalUnits AS BIGINT)            AS TotalUnits,
    CAST(s.GoodUnits AS BIGINT)             AS GoodUnits,
    CAST(s.ExpectedUnits AS DECIMAL(19,2))  AS ExpectedUnits,
    CAST(s.RunTimeMin / NULLIF(s.PlannedTimeMin, 0) AS DECIMAL(10,4)) AS Availability,
    CAST(s.TotalUnits / NULLIF(s.ExpectedUnits, 0) AS DECIMAL(10,4))  AS Performance,
    CAST(s.GoodUnits / NULLIF(s.TotalUnits, 0) AS DECIMAL(10,4))      AS Quality,
    CAST((s.RunTimeMin / NULLIF(s.PlannedTimeMin, 0))
       * (s.TotalUnits / NULLIF(s.ExpectedUnits, 0))
       * (s.GoodUnits / NULLIF(s.TotalUnits, 0)) AS DECIMAL(10,4))    AS OEE
FROM s;
GO

/* OEE per plant day */
CREATE OR ALTER VIEW gold.v_oee_day AS
WITH s AS (
    SELECT
        d.DateKey,
        d.FullDate,
        d.YearNumber,
        d.MonthNumber,
        d.MonthName,
        SUM(CAST(p.PlannedTimeMin AS FLOAT)) AS PlannedTimeMin,
        SUM(CAST(p.RunTimeMin AS FLOAT)) AS RunTimeMin,
        SUM(CAST(p.DowntimeMin AS FLOAT)) AS DowntimeMin,
        SUM(CAST(p.TotalUnits AS FLOAT)) AS TotalUnits,
        SUM(CAST(p.GoodUnits AS FLOAT)) AS GoodUnits,
        SUM(CAST(p.RunTimeMin AS FLOAT) * p.IdealRatePerHour / 60.0) AS ExpectedUnits
    FROM dw.FactProduction p
    JOIN dw.DimDate d ON d.DateKey = p.DateKey
    GROUP BY d.DateKey, d.FullDate, d.YearNumber, d.MonthNumber, d.MonthName
)
SELECT
    s.DateKey,
    s.FullDate,
    s.YearNumber,
    s.MonthNumber,
    s.MonthName,
    CAST(s.PlannedTimeMin AS DECIMAL(19,2)) AS PlannedTimeMin,
    CAST(s.RunTimeMin AS DECIMAL(19,2))     AS RunTimeMin,
    CAST(s.DowntimeMin AS DECIMAL(19,2))    AS DowntimeMin,
    CAST(s.TotalUnits AS BIGINT)            AS TotalUnits,
    CAST(s.GoodUnits AS BIGINT)             AS GoodUnits,
    CAST(s.ExpectedUnits AS DECIMAL(19,2))  AS ExpectedUnits,
    CAST(s.RunTimeMin / NULLIF(s.PlannedTimeMin, 0) AS DECIMAL(10,4)) AS Availability,
    CAST(s.TotalUnits / NULLIF(s.ExpectedUnits, 0) AS DECIMAL(10,4))  AS Performance,
    CAST(s.GoodUnits / NULLIF(s.TotalUnits, 0) AS DECIMAL(10,4))      AS Quality,
    CAST((s.RunTimeMin / NULLIF(s.PlannedTimeMin, 0))
       * (s.TotalUnits / NULLIF(s.ExpectedUnits, 0))
       * (s.GoodUnits / NULLIF(s.TotalUnits, 0)) AS DECIMAL(10,4))    AS OEE
FROM s;
GO

/* ------------------------------------------------------------
   Quick check (compare with the answer key: A 0.8781, P 0.9103,
   Q 0.9850, OEE 0.7874)
   ------------------------------------------------------------ */
SELECT * FROM gold.v_oee_factory;
SELECT * FROM gold.v_oee_line ORDER BY LineID;
SELECT * FROM gold.v_oee_shift ORDER BY ShiftID;
