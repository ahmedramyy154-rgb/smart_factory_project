# Python Lead handoff
1. Extract this package into a folder. Put the original smart_factory_data_v2.zip beside the notebook. Install pandas, numpy, matplotlib and ipykernel if missing.
2. Open Smart_Factory_Python_Lead.ipynb in VS Code or Jupyter, select Python 3, Run All. Alternatively extract the raw ZIP and run `python run_all.py`.
3. Review outputs/issue_register.csv, quarantine files and overlap review. Counts overlap across rules. Exact duplicate removals: downtime 1,130; maintenance 76. Initial raw-parent run retained 155,084 downtime and 12,970 maintenance rows. These are provisional, not signed-off DW tables.
4. Ask the DW/BI leads for approved clean fact_production, dim_machine, dim_material_batch, dim_date, dim_downtime_reason and fact_defects. Put them in team_clean using original filenames. Rerun all cells. Reconcile parent keys before DW load. Review inferred timestamps, unknown reasons, overlaps and quarantine with team; do not sum overlapping event minutes as unique downtime.
5. Compare Python KPI CSVs against SQL and Power BI; fill validation.csv after rerunning, preserve a copy for sign-off. Sensor-level analysis and defect-detail reconciliation require teammate outputs and remain pending.

The notebook is the interface; pipeline.py contains both cleaning functions as a single orchestration routine. No raw data is overwritten. The scripts use conservative nulls rather than invented values. The initial run was tested against supplied raw files; final integration has not been tested.
