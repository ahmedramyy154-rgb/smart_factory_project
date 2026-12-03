// =====================================================================
// Power Query fixes (Task #20) - Home > Transform data > pick the query >
// Home > Advanced Editor. Add ONE extra step before the final "in" line.
// Why: these two dimension tables are read from data\raw (never cleaned) and
// contain duplicate keys, which blocks a one-to-many relationship and would
// double-count defect cost. Log both in the decision log (rows affected below).
// =====================================================================

// ---- dim_operator  (88 rows -> 86 unique operator_id; ids 48 and 52 are duplicated) ----
// let ... #"Changed Type" = ... ,
//     #"Removed Duplicate Operators" = Table.Distinct(#"Changed Type", {"operator_id"})
// in  #"Removed Duplicate Operators"

// ---- dim_material_batch  (1,346 rows -> 1,343 unique batch_id; 3 duplicates) ----
// let ... #"Changed Type" = ... ,
//     #"Removed Duplicate Batches" = Table.Distinct(#"Changed Type", {"batch_id"})
// in  #"Removed Duplicate Batches"
// !! B2507-NIL appears with quality_grade A and C. Table.Distinct keeps the first (A).
// !! Ask the Domain Lead which grade is right.
// !! The "supplier" text column has 28 spellings of 17 suppliers: do NOT use it.
// !! Use dim_supplier[supplier_name] (joined by supplier_code) everywhere.

// ---- Turn off Auto date/time (removes 9 hidden LocalDateTable_* tables) ----
// File > Options and settings > Options > Current file > Data Load >
// untick "Auto date/time". Your own dim_date table does the job.
