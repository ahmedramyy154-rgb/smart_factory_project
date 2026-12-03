# smart_factory_pbip - complete Power BI project (BI Lead)

Contains the finished semantic model (10 tables, 11 relationships, 26 measures, 7 calculated columns)
and the finished report page **"Quality, Scrap & Root Cause"** (16 visuals).

## Open it (5 min)
1. Power BI Desktop (Windows). Update to a recent version.
2. File > Options > Preview features > tick **Power BI Project (.pbip) save option** and
   **Store semantic model using TMDL format** (not needed on the newest builds). Restart.
3. Copy the whole `smart_factory_pbip` folder next to your repo, then File > Open > `smart_factory.pbip`.
4. Home > Transform data > Edit parameters > set **DataFolder** to your repo's data folder
   (it must contain `clean\` and `raw\`). Default: `C:\Users\original store\smart_factory_project\data`.
5. Home > Refresh. Then File > **Save as .pbix** -> `powerbi/smart_factory.pbix`.
6. Model view: right-click each fact column used for slicers if needed; check the relationship diagram shows 9 active + 2 dashed (inactive) lines.

## Check these numbers (slicers cleared) - Page "Quality, Scrap & Root Cause"
Scrap rate 1.15% | Defect quantity 2,977,540 | COPQ 463,966.85 | COPQ per 1,000 units 2.30
Pareto title: "Leaking Bottle is 11% of defect cost" | Night shift scrap 1.56%.
Card test for OEE: drag [OEE] to a new card -> 78.6%.

## If Desktop reports an error when opening
Tell me the exact message and the file it names; each .tmdl/.json file is one small object, so it is a one-line fix.
Fallback: use `smart_factory_measures.dax` and the build table in BI_Lead_Remaining_Tasks.md, which do the same thing by hand.

## Manual finishing touches (one click each, not stored in the project)
* Matrix: Format > Cell elements > Background colour > fx > Gradient on Scrap Rate.
* Pareto: if the line is not on the right axis, Format > Lines > Y2 on.
* Pareto Top-N: Filters pane > defect_name > Top N 10 by [COPQ] (optional).
