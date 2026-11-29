# Smart Factory --- EDA Summary

**Owner:** Python Lead\
**Project:** Smart Factory Data Engineering\
**Status:** Draft for team review; findings carry documented limitations\
**Source:** Current `Smart_Factory_EDA` notebook and the supplied
cleaned CSV datasets

## 1. Purpose and scope

This analysis examines the cleaned Smart Factory datasets to describe
production performance, equipment downtime, product quality, maintenance
reliability, financial loss records, and relationships between sensor
readings and production outcomes.

The analysis uses the 16 analytical tables loaded by the notebook. It
does not modify the source CSV files or reopen the completed cleaning
pipeline.

## 2. Production performance

Factory-level OEE is calculated from pooled production totals rather
than by averaging machine-level or daily OEE percentages.

| Measure | Result |
|---|---:|
| Availability | 87.811% |
| Performance | 91.028% |
| Quality | 98.503% |
| Factory OEE | 78.736% |

The OEE result is a descriptive summary of the supplied production
records. Machine, line, shift, and daily outputs are available in the
exported analysis tables.

### Shift observations

| Shift | OEE |
|---|---:|
| Morning | 77.726% |
| Evening | 81.489% |
| Night | 76.825% |

Night shift has the lowest OEE in the supplied period. This is an
investigation priority, not proof that the shift itself causes lower
performance. Differences in product mix, planned time, machine
assignment, and operating conditions should be considered.

### Machine observations

The supplied machine OEE output identifies the Carbonated Filler at
approximately 70.73% OEE. Machine-level comparisons should be
interpreted alongside production volume, product mix, and operating
time.

## 3. Downtime

The largest downtime reason in the supplied Pareto output is Mechanical
Breakdown:

-   Duration: 427,438 minutes
-   Share of downtime: 22.64%

The machine with the highest recorded downtime is Carbonated Filler,
with 107,766 minutes.

The downtime fact total differs from the production table's downtime
total by 81 minutes. The notebook retains the two source measures and
reports this difference rather than silently adjusting either table.

There are 4,796 downtime rows with an unknown reason. Those minutes
cannot be reliably classified as planned or unplanned.

## 4. Quality, defects, and scrap

The supplied quality outputs identify:

-   Filler as the machine with the highest reported defect rate
    (approximately 4.87%).
-   Water 5L as the product with the highest reported defect rate
    (approximately 2.27%).
-   Night shift as having the highest reported defect rate among shifts
    (approximately 2.06%).

These are descriptive comparisons. They do not establish root cause.
Before operational action, investigate product mix, production volume,
machine assignment, and the definition of defective versus scrap units.

The defect fact quantity total differs from production defective units
by 213 units. Production facts are used for plant-level production
quality rates; defect facts are used for defect-type mix and recorded
defect-cost summaries, as described in the notebook.

## 5. Maintenance and reliability

The notebook reports machine-level MTBF and MTTR using the project
definitions and available maintenance records.

A limitation affects MTTR coverage: 539 maintenance records have missing
`closed_at` values. These records cannot contribute a valid elapsed
repair duration. The reliability output also reports the number of
completed repairs with valid timestamps, so MTTR should be interpreted
with that coverage in mind.

## 6. Financial loss estimates

The financial summary reports recorded values, not a complete estimate
of all factory losses.

| Measure | Recorded result |
|---|---:|
| Recorded COPQ (`cost_lost`) | $467,047.11 |
| Estimated downtime cost from valid rows | $9,496,166.99 |
| Combined recorded estimate | $9,963,214.10 |

Important coverage limitations:

-   1,628 defect records have missing `cost_lost`.
-   1,485 records have zero `cost_lost` despite positive defect
    quantity.
-   764 downtime rows are excluded from the downtime-cost estimate
    because selling price is missing.
-   Those excluded downtime rows represent 44,951 minutes.

Therefore, the COPQ and downtime-cost figures must be labelled as
recorded/estimated amounts with incomplete coverage. Missing or zero
costs must not be silently imputed.

## 7. Sensor analysis

Sensor readings are aggregated by machine and calendar date before being
compared with daily production outcomes. This avoids joining raw
high-frequency sensor rows directly to production facts and multiplying
production records.

The Spearman correlation output is the selected non-parametric
association summary. Correlation indicates association, not causation.
The results should be treated as exploratory and should not be used
alone to claim that a sensor variable causes defects, scrap, or
downtime.

## 8. Business questions --- interpretation

The notebook maps the project's ten business questions to supporting
outputs. Questions supported by direct production, downtime, quality, or
maintenance measures can be answered descriptively. Questions involving
financial completeness, causal explanations, or operational
recommendations require qualification or stakeholder input.

The following recommendations should be treated as investigation
priorities, not confirmed root causes:

1. Investigate the Carbonated Filler's lower OEE and high recorded downtime.
2. Review mechanical breakdown patterns and maintenance history.
3. Examine the Filler's quality performance and Water 5L defect rate.
4. Compare Night shift operating conditions with other shifts, controlling
   for product and machine mix.
5. Review missing and zero defect-cost records with the business owner.
6. Confirm unknown downtime reasons and missing selling-price records
   before final financial reporting.

## 9. Data limitations and reconciliation

| Item | Difference / count | Treatment |
|---|---:|---|
| Downtime fact vs production downtime | 81 minutes | Retained and disclosed |
| Defect fact quantity vs production defective units | 213 units | Retained and disclosed |
| Downtime rows with unknown reason | 4,796 | Not classified as planned/unplanned |
| Missing defect cost | 1,628 records | Excluded from recorded COPQ sum |
| Zero defect cost with positive quantity | 1,485 records | Requires business review |
| Missing maintenance closing time | 539 records | Excluded from valid MTTR elapsed-time calculation |
| Downtime rows missing selling price | 764 rows / 44,951 minutes | Excluded from cost estimate |

## 10. Conclusion

The EDA provides a reproducible descriptive view of production,
downtime, quality, maintenance, financial records, and sensor
associations using the supplied cleaned datasets. Factory OEE and the
principal operational summaries are available for team review.

The results are suitable for discussion and prioritization, provided
that the stated reconciliation and coverage limitations remain attached
to the findings. Financial totals should not be presented as complete
factory losses, and correlation results should not be presented as
causal evidence.

**Recommended next step:** Review the investigation priorities and
unresolved data questions with the DW, BI, and business stakeholders
before final sign-off.
