/* ============================================================
   SMART FACTORY DATA WAREHOUSE
   File: 03_dw_adjustments.sql
   Purpose:
   - FactDowntime: StartTime/EndTime TIME(0) -> DATETIME2(0)
   - Add Unknown member (Key = -1) to dims that have missing keys
   Safe to re-run. No DROP, no data deleted.
   ============================================================ */

USE smartfactory;
GO

/* ------------------------------------------------------------
   1. FactDowntime: TIME(0) -> DATETIME2(0)
      (only if the table is still empty)
   ------------------------------------------------------------ */

IF EXISTS (SELECT 1 FROM dw.FactDowntime)
    PRINT 'SKIPPED: dw.FactDowntime already has rows - review before altering.';
ELSE
BEGIN
    IF EXISTS (
        SELECT 1 FROM sys.columns
        WHERE object_id = OBJECT_ID('dw.FactDowntime')
          AND name = 'StartTime'
          AND system_type_id = TYPE_ID('time')
    )
        ALTER TABLE dw.FactDowntime ALTER COLUMN StartTime DATETIME2(0) NULL;

    IF EXISTS (
        SELECT 1 FROM sys.columns
        WHERE object_id = OBJECT_ID('dw.FactDowntime')
          AND name = 'EndTime'
          AND system_type_id = TYPE_ID('time')
    )
        ALTER TABLE dw.FactDowntime ALTER COLUMN EndTime DATETIME2(0) NULL;
END
GO


/* ------------------------------------------------------------
   2. Unknown members (Key = -1)
   ------------------------------------------------------------ */

-- DimOperator
SET IDENTITY_INSERT dw.DimOperator ON;
IF NOT EXISTS (SELECT 1 FROM dw.DimOperator WHERE OperatorKey = -1)
    INSERT INTO dw.DimOperator
        (OperatorKey, OperatorID, OperatorName, SourceSystem)
    VALUES (-1, '-1', 'Unknown', 'ETL');
SET IDENTITY_INSERT dw.DimOperator OFF;
GO

-- DimMaterialBatch
SET IDENTITY_INSERT dw.DimMaterialBatch ON;
IF NOT EXISTS (SELECT 1 FROM dw.DimMaterialBatch WHERE MaterialBatchKey = -1)
    INSERT INTO dw.DimMaterialBatch
        (MaterialBatchKey, BatchID, SupplierName, SourceSystem)
    VALUES (-1, '-1', 'Unknown', 'ETL');
SET IDENTITY_INSERT dw.DimMaterialBatch OFF;
GO

-- DimSupplier
SET IDENTITY_INSERT dw.DimSupplier ON;
IF NOT EXISTS (SELECT 1 FROM dw.DimSupplier WHERE SupplierKey = -1)
    INSERT INTO dw.DimSupplier
        (SupplierKey, SupplierID, SupplierCode, SupplierName, SourceSystem)
    VALUES (-1, '-1', '-1', 'Unknown', 'ETL');
SET IDENTITY_INSERT dw.DimSupplier OFF;
GO

-- DimDowntimeReason
SET IDENTITY_INSERT dw.DimDowntimeReason ON;
IF NOT EXISTS (SELECT 1 FROM dw.DimDowntimeReason WHERE DowntimeReasonKey = -1)
    INSERT INTO dw.DimDowntimeReason
        (DowntimeReasonKey, ReasonID, ReasonName, Category, SourceSystem)
    VALUES (-1, '-1', 'Unknown', 'Unknown', 'ETL');
SET IDENTITY_INSERT dw.DimDowntimeReason OFF;
GO

-- DimDefectType
SET IDENTITY_INSERT dw.DimDefectType ON;
IF NOT EXISTS (SELECT 1 FROM dw.DimDefectType WHERE DefectTypeKey = -1)
    INSERT INTO dw.DimDefectType
        (DefectTypeKey, DefectID, DefectName, DefectCategory, SourceSystem)
    VALUES (-1, '-1', 'Unknown', 'Unknown', 'ETL');
SET IDENTITY_INSERT dw.DimDefectType OFF;
GO


/* ------------------------------------------------------------
   3. Verification
   ------------------------------------------------------------ */

SELECT 'DimOperator' AS DimTable, COUNT(*) AS UnknownRows FROM dw.DimOperator WHERE OperatorKey = -1
UNION ALL SELECT 'DimMaterialBatch', COUNT(*) FROM dw.DimMaterialBatch WHERE MaterialBatchKey = -1
UNION ALL SELECT 'DimSupplier', COUNT(*) FROM dw.DimSupplier WHERE SupplierKey = -1
UNION ALL SELECT 'DimDowntimeReason', COUNT(*) FROM dw.DimDowntimeReason WHERE DowntimeReasonKey = -1
UNION ALL SELECT 'DimDefectType', COUNT(*) FROM dw.DimDefectType WHERE DefectTypeKey = -1;

SELECT COLUMN_NAME, DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'dw'
  AND TABLE_NAME = 'FactDowntime'
  AND COLUMN_NAME IN ('StartTime', 'EndTime');