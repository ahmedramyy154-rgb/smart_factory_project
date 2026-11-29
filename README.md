
# 🏭 Smart Factory Data Warehouse & Analytics

An end-to-end Data Engineering project for a smart manufacturing environment: from raw factory data, through Python cleaning and exploratory analysis, to a SQL Server Data Warehouse (Star Schema) with validated Gold views for production monitoring, OEE, downtime, defects and maintenance analysis.

---

## 👥 Team & Responsibilities

| Contributor      | Area                                                                                         |
| ---------------- | -------------------------------------------------------------------------------------------- |
| Mazen Ismail     | SQL Server staging layer, Data Warehouse schema, ETL loaders, Gold views and DW validation   |
| Mahmoud Rashwan  | Python data cleaning, data integration and exploratory data analysis (EDA)                   |

The Python project was developed in a separate repository ([mahmoud943190/smart_factory_project](https://github.com/mahmoud943190/smart_factory_project)) and merged into this repository together with its full commit history.

---

## 🧭 Pipeline Overview

```text
Raw CSV files
     │
     ├──► Python cleaning & integration (src/, notebooks/)  ──► cleaned CSVs (data/clean/team_clean/)
     │                                                              │
     │                                                              ▼
     └──► Staging layer (SQL Server, raw copy)          Data Warehouse (dw schema, Star Schema)
                                                                    │
                                                                    ▼
                                                  Gold views (OEE, downtime Pareto, MTBF / MTTR)
                                                                    │
                                                                    ▼
                                                        Validation (06_dw_validation.sql)
```

* The **staging layer** keeps the raw source values untouched (every column is text).
* The **cleaned CSVs** produced by the Python pipeline are the input of the DW loaders.
* The **Gold views** are calculated from the DW and validated against the expected factory OEE.

---

## 🎯 Project Objectives

* Integrate data from multiple manufacturing data sources.
* Clean and validate the data with conservative, documented rules.
* Build a centralized SQL Server Data Warehouse organised as a Star Schema.
* Provide validated KPIs: OEE, downtime Pareto, micro-stops, MTBF and MTTR.
* Support data-driven decision-making with traceable, reproducible results.

---

## 🛠️ Technologies Used

| Technology         | Purpose                                              |
| ------------------ | ---------------------------------------------------- |
| Python             | Data cleaning, EDA and database loading              |
| Pandas / NumPy     | Data processing                                      |
| Matplotlib         | Charts in the EDA notebooks                          |
| Jupyter Notebook   | Cleaning and EDA notebooks                           |
| SQL Server         | Staging layer, Data Warehouse and Gold views         |
| T-SQL              | Schema design, views and validation                  |
| SQLAlchemy / PyODBC | Python to SQL Server connectivity                   |
| Git & GitHub       | Version control and collaboration                    |

---

## 📂 Repository Structure

```text
smart_factory_project/
│
├── docs/
│   ├── Python_Handover.md
│   ├── EDA_Summary.md
│   └── Python_Team_README.md
│
├── notebooks/
│   ├── Smart_Factory_Full_Cleaning.ipynb
│   ├── Smart_Factory_Python_Lead.ipynb
│   └── Smart_Factory_EDA.ipynb
│
├── outputs/
│   └── eda/                 # EDA report tables (CSV)
│
├── src/                     # Python cleaning & EDA pipeline
│
├── python/                  # SQL Server loaders
│   ├── load_staging.py
│   ├── test_connection.py
│   ├── load_dw_dims.py
│   ├── load_dw_fact_production.py
│   ├── load_dw_fact_downtime.py
│   ├── load_dw_fact_defects.py
│   ├── load_dw_fact_production_orders.py
│   ├── load_dw_fact_maintenance.py
│   ├── load_dw_fact_sensors.py
│   └── run_dw_load.py
│
├── sql/
│   ├── 01_staging/
│   │   └── 01_create_staging.sql
│   ├── 02_dw/
│   │   ├── 02_create_dw_schema.sql
│   │   └── 03_dw_adjustments.sql
│   ├── 03_gold/
│   │   ├── 04_gold_oee_views.sql
│   │   └── 05_gold_downtime_maintenance_views.sql
│   └── 04_validation/
│       └── 06_dw_validation.sql
│
├── requirements.txt
├── .gitignore
├── .env                     # Local configuration (not committed)
└── README.md
```

**Not committed to GitHub:** raw CSV files, cleaned CSV files (`data/clean/team_clean/`), virtual environments and the local `.env` file (it contains the database connection). Only the EDA report tables in `outputs/eda/` are kept.

---

## 🗄️ Database Architecture

The project database is named `smartfactory` and uses three schemas:

| Schema    | Purpose                                                              |
| --------- | -------------------------------------------------------------------- |
| `staging` | Raw source data before transformation                                |
| `dw`      | Dimensional Data Warehouse (10 dimensions, 6 facts)                  |
| `gold`    | Business-ready analytical views (OEE, downtime Pareto, MTBF / MTTR)  |

---

## 🐍 Python Cleaning, Integration & EDA

Developed by Mahmoud Rashwan.

**Data cleaning and validation**
* Missing-value and duplicate-record analysis.
* Data type, consistency and parent-reference (foreign key) validation.
* Defect and sensor data corrections.
* Quarantine of unresolved or invalid records, with cleaning audit reports.

**Data integration**
* Downtime and maintenance integration, with duplicate and overlapping-event reviews.
* Issue register and integration profiling.

**Exploratory data analysis** (`outputs/eda/`)
* OEE (factory, line, machine and shift), downtime Pareto, defect and scrap analysis.
* Maintenance reliability, sensor-production correlations and financial loss (COPQ).

| Component            | Content                                                                         |
| -------------------- | ------------------------------------------------------------------------------- |
| `src/`               | `clean_dimensions.py`, `pipeline.py`, `analysis.py`, `run_all.py`               |
| `notebooks/`         | Full cleaning, Python lead (orchestration and integration) and EDA notebooks    |
| `docs/`              | `Python_Handover.md`, `EDA_Summary.md`, original Python README                  |

---

## ✅ Task 1: Repository Setup, Database Connection & Staging Data Loading

### 1. Repository Setup

* Created the GitHub repository.
* Established the initial project folder structure.
* Configured `.gitignore` to exclude sensitive and unnecessary local files.
* Prepared the Python environment and installed the required dependencies.

### 2. Database Setup

* Created the `smartfactory` database using SQL Server.
* Configured the Python connection using SQLAlchemy and PyODBC.
* Successfully tested the database connection.

### 3. Staging Schema Creation

Created 16 staging tables to receive the raw manufacturing data.

All source columns were initially stored as `NVARCHAR(500)` to preserve the original values before data transformation.

### 4. Raw Data Loading

Developed a Python loading script (`load_staging.py`) using Pandas and SQLAlchemy.

The script performs the following operations:

* Reads the source CSV files.
* Preserves source values during loading.
* Adds a `_source_file` column to track data lineage.
* Checks source columns against the target staging tables.
* Loads records into SQL Server in batches.
* Compares CSV row counts with SQL Server table counts.

### Loading Results

| Dataset                |    Records Loaded |
| ---------------------- | ----------------: |
| dim_date               |               546 |
| dim_line               |                 5 |
| dim_machine            |                26 |
| dim_product            |                18 |
| dim_shift              |                 3 |
| dim_operator           |                88 |
| dim_downtime_reason    |                24 |
| dim_defect_type        |                30 |
| dim_supplier           |                17 |
| dim_material_batch     |             1,346 |
| fact_production_orders |             1,902 |
| fact_production        |            34,727 |
| fact_downtime          |           158,728 |
| fact_defects           |           158,008 |
| fact_maintenance       |            13,046 |
| sensor_readings_raw    |           281,023 |
| **Total**        | **659,537** |

**Validation:** All 16 CSV files were successfully loaded, and their row counts matched the corresponding SQL Server staging tables.

---

## ✅ Task 2: Data Warehouse Schema Design & Implementation

### 1. Schema Design

Reviewed the provided database schema and adapted the design to Microsoft SQL Server.

Designed a dimensional Data Warehouse following the **Star Schema** approach.

### 2. Dimension Tables

Created 10 dimension tables to describe the main manufacturing entities:

| Dimension Table   | Description                          |
| ----------------- | ------------------------------------ |
| DimDate           | Calendar and time-related attributes |
| DimLine           | Production line information          |
| DimMachine        | Machine and equipment details        |
| DimProduct        | Product information                  |
| DimShift          | Production shift details             |
| DimOperator       | Operator information                 |
| DimDowntimeReason | Downtime reasons and categories      |
| DimDefectType     | Defect types and classifications     |
| DimSupplier       | Supplier information                 |
| DimMaterialBatch  | Raw material batch details           |

### 3. Fact Tables

Created 6 fact tables to store measurable manufacturing events and operational activities:

| Fact Table           | Description                                           |
| -------------------- | ----------------------------------------------------- |
| FactProduction       | Production quantities, runtime, downtime, and output  |
| FactDowntime         | Machine downtime events and durations                 |
| FactDefects          | Defect quantities, dispositions, and associated costs |
| FactMaintenance      | Maintenance work orders, labor, and costs             |
| FactProductionOrders | Planned and actual production order information       |
| FactSensorReadings   | Machine sensor measurements and readings              |

### 4. Analytical View

Created the SQL Server view:

`dw.v_OEE_Machine_Shift_Date`

The view calculates key Overall Equipment Effectiveness (OEE) components:

* **Availability:** Run Time / Planned Production Time
* **Performance:** Actual Output / Expected Output
* **Quality:** Good Units / Total Units
* **OEE:** Availability × Performance × Quality

### 5. Implementation Results

| Metric               |       Result |
| -------------------- | -----------: |
| Database             | smartfactory |
| Database Schemas     |            3 |
| Dimension Tables     |           10 |
| Fact Tables          |            6 |
| Total DW Tables      |           16 |
| OEE Analytical View  |      Created |
| SQL Server Execution |   Successful |

The Data Warehouse schema was successfully created and verified in SQL Server.

---

## ✅ Task 3: Loading Clean Data into the Data Warehouse, Gold Views & Validation

### 1. Data Source

The cleaned CSV files produced by the team's cleaning pipeline (`data/clean/team_clean/`) are loaded into the `dw` schema.
Raw data and the staging layer are left unchanged.

### 2. Schema Adjustments (`03_dw_adjustments.sql`)

* `FactDowntime.StartTime` / `EndTime` changed from `TIME(0)` to `DATETIME2(0)`, because the source contains full date-times and night-shift events cross midnight.
* An **Unknown member (Key = -1)** was added to `DimOperator`, `DimMaterialBatch`, `DimSupplier`, `DimDowntimeReason` and `DimDefectType`, so facts with missing keys keep valid foreign keys.

### 3. Python Loaders

| Script                              | Loads into                |        Rows |
| ----------------------------------- | ------------------------- | ----------: |
| `load_dw_dims.py`                   | 10 dimension tables       |       2,098 |
| `load_dw_fact_production.py`        | `dw.FactProduction`       |      34,423 |
| `load_dw_fact_downtime.py`          | `dw.FactDowntime`         |     155,565 |
| `load_dw_fact_defects.py`           | `dw.FactDefects`          |     155,779 |
| `load_dw_fact_production_orders.py` | `dw.FactProductionOrders` |       1,897 |
| `load_dw_fact_maintenance.py`       | `dw.FactMaintenance`      |      12,970 |
| `load_dw_fact_sensors.py`           | `dw.FactSensorReadings`   |     277,089 |
| **Total**                           |                           | **639,821** |

`run_dw_load.py` runs all loaders in the correct order. Every loader skips a table that already contains rows, so the pipeline is safe to re-run, and nothing is ever deleted.

### 4. ETL Rules

* Source IDs stored as decimals (for example `1.0`) are normalised to `1` before any join.
* Surrogate keys are resolved from the dimensions already loaded in the DW.
* Derived keys: `LineKey` comes from the machine, `SupplierKey` from the batch supplier, and the product / operator keys of `FactDowntime` and `FactDefects` come from the parent row in `FactProduction`.
* Missing operator (741), batch (677), downtime reason (4,796) and defect type (2,356) map to the Unknown member. Missing numeric values (quantities, costs, sensor readings) stay `NULL`.
* `DateKey` for maintenance and sensor readings uses the **plant day** (timestamp minus 6 hours, as the plant day starts at 06:00). This rule reproduces the date of every downtime event exactly.
* 6 production orders have a due date after the last `DimDate` date (2026-06-30) and keep a `NULL` `DueDateKey`; 539 maintenance orders without a close time keep a `NULL` `ClosedAt`.
* A loader stops without inserting anything if a required key cannot be resolved.

### 5. Gold Views

All OEE views are calculated from **pooled sums**, never as an average of percentages.

| View                     | Purpose                                                      |
| ------------------------ | ------------------------------------------------------------ |
| `gold.v_oee_factory`     | Factory-level Availability, Performance, Quality and OEE     |
| `gold.v_oee_line`        | OEE per production line                                      |
| `gold.v_oee_machine`     | OEE per machine                                              |
| `gold.v_oee_shift`       | OEE per shift                                                |
| `gold.v_oee_day`         | OEE per plant day                                            |
| `gold.v_downtime_pareto` | Downtime minutes by reason, with percentage and cumulative % |
| `gold.v_micro_stops`     | Micro-stops and total stops per day, line and machine        |
| `gold.v_mtbf_mttr`       | MTBF and MTTR per machine per month                          |

### 6. Validation Results

`06_dw_validation.sql` confirmed:

* All 16 DW tables match the expected row counts.
* No `NULL` values in required foreign keys.
* No duplicate business IDs in any fact table.
* Factory OEE (pooled): Availability **0.8781**, Performance **0.9103**, Quality **0.9850**, OEE **0.7874**.

### 7. How to Run

1. In SSMS, run `01_create_staging.sql`, `02_create_dw_schema.sql` and `03_dw_adjustments.sql`.
2. Place the cleaned CSV files in `data/clean/team_clean/` and set `DB_URL` in the local `.env` file.
3. Run `python python/run_dw_load.py`.
4. Run the two scripts in `sql/03_gold/`, then `sql/04_validation/06_dw_validation.sql`.

### 8. Deployment

The same scripts and loaders were run against the SQL Server provided by the training initiative.
Connection details are kept only in the local `.env` file and are not stored in the repository.

---

## ▶️ How to Run

### A. Python cleaning and EDA

1. Create and activate a virtual environment, then install the dependencies:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Run the notebooks in this order: `Smart_Factory_Full_Cleaning`, `Smart_Factory_Python_Lead`, `Smart_Factory_EDA`.
   Details: `docs/Python_Handover.md`.

### B. SQL Server Data Warehouse

1. In SSMS, run `01_create_staging.sql`, `02_create_dw_schema.sql` and `03_dw_adjustments.sql`.
2. Create a local `.env` file in the project root with the connection string (placeholders shown):

```text
DB_URL=mssql+pyodbc://<user>:<password>@<server>/smartfactory?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes
```

3. Check the connection: `python python/test_connection.py`
4. Place the cleaned CSV files in `data/clean/team_clean/` and run: `python python/run_dw_load.py`
5. Run the two scripts in `sql/03_gold/`, then `sql/04_validation/06_dw_validation.sql`.

---

## ⚠️ Data Quality & Limitations

* Cleaning is conservative: missing or uncertain values are not replaced with invented values.
* Quarantined records need further review, and some timestamps and downtime reason classifications still require validation.
* Overlapping downtime events must not be summed as unique downtime without reconciliation.
* At fine grains (machine x shift x day) an OEE ratio can exceed 1.0 because of source data differences.
* The financial loss estimates depend on the available production and cost information.
* Final sign-off of the business KPIs still requires comparison with the approved Power BI outputs.

See `docs/EDA_Summary.md` and `docs/Python_Handover.md` for details.

---

## 📌 Current Project Status

| Area                                                         | Status        |
| ------------------------------------------------------------ | ------------- |
| Task 1: Repository setup, database connection and staging    | ✅ Completed  |
| Task 2: Data Warehouse schema design and implementation      | ✅ Completed  |
| Task 3: Loading clean data into the DW, Gold views, validation | ✅ Completed |
| Python cleaning, integration and EDA                         | ✅ Completed  |
| Cross-validation of Python EDA against SQL Gold views and Power BI | ⏳ Pending |

**Current achievement:** 659,537 raw records in 16 staging tables, a dimensional Data Warehouse (10 dimensions, 6 facts) loaded with 639,821 cleaned records, and validated Gold views for OEE, downtime Pareto, micro-stops and MTBF / MTTR (factory OEE 0.7874).

---

## 👨‍💻 GitHub Repository

[Smart Factory Data Warehouse Project](https://github.com/mazenismail17/smart_factory_project)
