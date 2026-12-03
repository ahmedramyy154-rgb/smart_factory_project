# Power BI Model, Power Query & Page 3 Guide (Tasks #20, #24, #32)

## 1. Connect to Gold Views Only (Task #20)
1. Open **Power BI Desktop** (Windows).
2. **Home > Get data > PostgreSQL database** (Server: `localhost`, Database: `smartfactory`).
3. In the Navigator, select **only** `gold.*` views (never `stg_*` or raw CSVs):
   - `gold.v_oee_machine_day`
   - `gold.v_defects_by_type`
   - `gold.v_copq`
   - `gold.v_defects_drilldown`
4. Choose **Import** mode and click **Transform Data** to verify column types (Dates as Date, quantities/costs/minutes as Decimal/Whole Number). Do **not** clean data in Power Query—all cleaning is logged in Python (`decision_log_bi.csv`).
5. Click **Close & Apply**.

## 2. DateTable & Star Schema Relationships (Model View)
1. Create `DateTable` using the DAX in `dax_measures.dax`, then right-click `DateTable` > **Mark as date table** > `[Date]`.
2. Create **one-to-many, single-direction** relationships from `DateTable[Date]` to `date_key` on each Gold view:
   - `DateTable[Date]` (1) -> `gold_v_oee_machine_day[date_key]` (*)
   - `DateTable[Date]` (1) -> `gold_v_defects_by_type[date_key]` (*)
   - `DateTable[Date]` (1) -> `gold_v_copq[date_key]` (*)
   - `DateTable[Date]` (1) -> `gold_v_defects_drilldown[date_key]` (*)
3. Create a `_Measures` table (`_Measures = { BLANK() }`) and add all measures from `dax_measures.dax`.

## 3. Page 3: Quality, Scrap & Root Cause Layout (Task #32)
1. **Top KPI Cards**: `[Scrap Rate]` (1.70%), `[Defect Qty]` (2.98M), `[COPQ]` ($463,967), `[Scrap Cost]` ($427,278), `[Rework Cost]` ($36,689).
2. **Pareto of Defect Types**: Clustered bar chart of `defect_name` by `[COPQ]` / `[Defect Qty]`, sorted descending (top driver: Leaking Bottle $52.1k, Seam Defect $45.8k).
3. **Scrap Rate by Shift & Line**: Bar charts of `[Scrap Rate]` by `shift_name` (Night shift highest) and `line_id`.
4. **Weekly Trend**: Line chart of `[Scrap Rate]` by `DateTable[Year-Month]` or `Week No`.
5. **Root-Cause Decomposition / Matrix**: Matrix or Decomposition Tree using `gold_v_defects_drilldown` fields: `line_id` > `machine_name` > `shift_name` > `supplier_name` > `operator_certified` > `temp_band`.
6. **Slicers**: `DateTable[Year-Month]`, `line_id`, `machine_name`, `shift_name`.
7. Save as `powerbi/smart_factory.pbix` and commit on your `bi-lead` branch.
