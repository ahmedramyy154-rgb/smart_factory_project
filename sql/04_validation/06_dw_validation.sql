/* ============================================================
   SMART FACTORY DATA WAREHOUSE
   File: 06_dw_validation.sql
   Purpose: One-shot check of the whole DW after all loaders ran.
   Read-only (SELECT only).
   ============================================================ */

USE smartfactory;
GO

/* 1. Row counts vs expected (Unknown members -1 are not counted) */
WITH c AS (
    SELECT 'DimDate' AS TableName, COUNT(*) AS ActualRows FROM dw.DimDate
    UNION ALL SELECT 'DimLine', COUNT(*) FROM dw.DimLine
    UNION ALL SELECT 'DimShift', COUNT(*) FROM dw.DimShift
    UNION ALL SELECT 'DimSupplier', COUNT(*) FROM dw.DimSupplier WHERE SupplierKey <> -1
    UNION ALL SELECT 'DimMachine', COUNT(*) FROM dw.DimMachine
    UNION ALL SELECT 'DimProduct', COUNT(*) FROM dw.DimProduct
    UNION ALL SELECT 'DimDowntimeReason', COUNT(*) FROM dw.DimDowntimeReason WHERE DowntimeReasonKey <> -1
    UNION ALL SELECT 'DimDefectType', COUNT(*) FROM dw.DimDefectType WHERE DefectTypeKey <> -1
    UNION ALL SELECT 'DimOperator', COUNT(*) FROM dw.DimOperator WHERE OperatorKey <> -1
    UNION ALL SELECT 'DimMaterialBatch', COUNT(*) FROM dw.DimMaterialBatch WHERE MaterialBatchKey <> -1
    UNION ALL SELECT 'FactProduction', COUNT(*) FROM dw.FactProduction
    UNION ALL SELECT 'FactDowntime', COUNT(*) FROM dw.FactDowntime
    UNION ALL SELECT 'FactDefects', COUNT(*) FROM dw.FactDefects
    UNION ALL SELECT 'FactProductionOrders', COUNT(*) FROM dw.FactProductionOrders
    UNION ALL SELECT 'FactMaintenance', COUNT(*) FROM dw.FactMaintenance
    UNION ALL SELECT 'FactSensorReadings', COUNT(*) FROM dw.FactSensorReadings
),
e AS (
    SELECT * FROM (VALUES
        ('DimDate', 546), ('DimLine', 5), ('DimShift', 3), ('DimSupplier', 17),
        ('DimMachine', 26), ('DimProduct', 18), ('DimDowntimeReason', 24),
        ('DimDefectType', 30), ('DimOperator', 86), ('DimMaterialBatch', 1343),
        ('FactProduction', 34423), ('FactDowntime', 155565), ('FactDefects', 155779),
        ('FactProductionOrders', 1897), ('FactMaintenance', 12970),
        ('FactSensorReadings', 277089)
    ) AS v(TableName, ExpectedRows)
)
SELECT
    c.TableName,
    c.ActualRows,
    e.ExpectedRows,
    CASE WHEN c.ActualRows = e.ExpectedRows THEN 'OK' ELSE 'CHECK' END AS Result
FROM c
JOIN e ON e.TableName = c.TableName;

/* 2. Unknown members and NULL keys (these are expected, not errors) */
SELECT 'FactProduction: Unknown operator' AS Item, COUNT(*) AS Rows_ FROM dw.FactProduction WHERE OperatorKey = -1
UNION ALL SELECT 'FactProduction: Unknown batch', COUNT(*) FROM dw.FactProduction WHERE MaterialBatchKey = -1
UNION ALL SELECT 'FactDowntime: Unknown reason', COUNT(*) FROM dw.FactDowntime WHERE DowntimeReasonKey = -1
UNION ALL SELECT 'FactDefects: Unknown defect type', COUNT(*) FROM dw.FactDefects WHERE DefectTypeKey = -1
UNION ALL SELECT 'FactProductionOrders: NULL DueDateKey', COUNT(*) FROM dw.FactProductionOrders WHERE DueDateKey IS NULL
UNION ALL SELECT 'FactMaintenance: NULL ClosedAt', COUNT(*) FROM dw.FactMaintenance WHERE ClosedAt IS NULL;

/* 3. Required keys must never be NULL (every result should be 0) */
SELECT 'FactProduction' AS FactTable, COUNT(*) AS NullRequiredKeys FROM dw.FactProduction
WHERE DateKey IS NULL OR LineKey IS NULL OR ShiftKey IS NULL OR MachineKey IS NULL OR ProductKey IS NULL
UNION ALL SELECT 'FactDowntime', COUNT(*) FROM dw.FactDowntime
WHERE DateKey IS NULL OR LineKey IS NULL OR ShiftKey IS NULL OR MachineKey IS NULL OR ProductKey IS NULL
UNION ALL SELECT 'FactDefects', COUNT(*) FROM dw.FactDefects
WHERE DateKey IS NULL OR LineKey IS NULL OR ShiftKey IS NULL OR MachineKey IS NULL OR ProductKey IS NULL
UNION ALL SELECT 'FactMaintenance', COUNT(*) FROM dw.FactMaintenance
WHERE MachineKey IS NULL OR LineKey IS NULL OR OpenedDateKey IS NULL
UNION ALL SELECT 'FactSensorReadings', COUNT(*) FROM dw.FactSensorReadings
WHERE DateKey IS NULL OR LineKey IS NULL OR MachineKey IS NULL;

/* 4. Duplicate business IDs (every result should be 0) */
SELECT 'FactProduction.ProductionID' AS Item, COUNT(*) - COUNT(DISTINCT ProductionID) AS Duplicates FROM dw.FactProduction
UNION ALL SELECT 'FactDowntime.DowntimeID', COUNT(*) - COUNT(DISTINCT DowntimeID) FROM dw.FactDowntime
UNION ALL SELECT 'FactDefects.DefectRecordID', COUNT(*) - COUNT(DISTINCT DefectRecordID) FROM dw.FactDefects
UNION ALL SELECT 'FactMaintenance.WorkOrderID', COUNT(*) - COUNT(DISTINCT WorkOrderID) FROM dw.FactMaintenance
UNION ALL SELECT 'FactProductionOrders.OrderID', COUNT(*) - COUNT(DISTINCT OrderID) FROM dw.FactProductionOrders;

/* 5. Factory OEE (answer key: A 0.8781, P 0.9103, Q 0.9850, OEE 0.7874) */
SELECT Availability, Performance, Quality, OEE FROM gold.v_oee_factory;
