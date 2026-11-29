# Smart Factory Data Analytics & Quality Pipeline

A Python-based data engineering and analytics project focused on cleaning, validating, integrating, and analyzing smart factory manufacturing data.

## Project Overview

Smart Factory is designed to transform raw manufacturing datasets into structured, validated data suitable for downstream analytics and business intelligence.

The project covers data cleaning, data quality validation, downtime and maintenance integration, exploratory data analysis (EDA), and operational KPI reporting.

## Key Features

### 1. Data Cleaning & Validation
- Missing-value and duplicate-record analysis.
- Data type and consistency validation.
- Parent-reference and foreign-key validation.
- Defect and sensor data corrections.
- Quarantine of unresolved or invalid records.
- Cleaning audit reports to preserve data-quality decisions.

### 2. Data Integration
- Downtime and maintenance data integration.
- Duplicate and overlapping event reviews.
- Quarantine and issue-register generation.
- Integration profiling and validation.

### 3. Exploratory Data Analysis
- Overall Equipment Effectiveness (OEE).
- Downtime analysis by machine and reason.
- Defect and scrap analysis.
- Maintenance reliability analysis.
- Sensor-production correlations.
- Financial loss and Cost of Poor Quality (COPQ) analysis.

### 4. Business Reporting
- Factory, machine, shift, and line-level KPIs.
- Downtime Pareto analysis.
- Financial loss estimates.
- Data-quality and analytical limitation reports.

## Technology Stack

- Python
- Pandas
- NumPy
- Matplotlib
- Jupyter Notebook

## Project Structure

```text
Smart_Factory_Windows/
│
├── data/
│   └── clean/
│       └── team_clean/
│
├── docs/
│   ├── EDA_Summary.md
│   └── Python_Handover.md
│
├── notebooks/
│   ├── Smart_Factory_Full_Cleaning.ipynb
│   ├── Smart_Factory_EDA.ipynb
│   └── Smart_Factory_Python_Lead.ipynb
│
├── outputs/
│   ├── cleaning_audit/
│   ├── eda/
│   └── final_integration/
│
├── src/
│
├── requirements.txt
├── .gitignore
└── README.md
```

Raw datasets and local backup archives are maintained separately and are not included in the repository.

## Installation

1. Clone the repository:

```bash
git clone YOUR_REPOSITORY_URL
cd Smart_Factory_Windows
```

2. Create a virtual environment:

```bash
python -m venv .venv
```

3. Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

4. Install dependencies:

```bash
pip install -r requirements.txt
```

5. Open the notebooks using VS Code or Jupyter Notebook.

## Execution Workflow

The project includes three main notebooks:

- **Smart_Factory_Full_Cleaning:** Data cleaning, validation, recovery, and audit generation.
- **Smart_Factory_Python_Lead:** Pipeline orchestration and downtime/maintenance integration.
- **Smart_Factory_EDA:** Exploratory analysis, operational KPIs, and business reporting.

The cleaned analytical datasets must be available in the expected project data directories before running the relevant notebooks.

## Output Directories

All consolidated outputs are stored in the project-root `outputs/` directory.

| Directory | Contents |
|---|---|
| `cleaning_audit/` | Cleaning decisions, corrections, and quarantine reports |
| `final_integration/` | Integrated downtime and maintenance datasets |
| `eda/` | Analytical reports, KPIs, and business summaries |

## Data Quality & Limitations

The project uses conservative data-cleaning practices. Missing or uncertain values are not automatically replaced with invented values.

Important considerations:

- Quarantined records require further review.
- Some timestamps and reason classifications require validation.
- Overlapping downtime events must not be summed as unique downtime without reconciliation.
- Financial downtime estimates depend on available production and cost information.
- Final business KPI sign-off requires comparison with the approved SQL and Power BI outputs.
- Some analytical reconciliations depend on additional team-provided datasets.

Refer to `docs/EDA_Summary.md` and `docs/Python_Handover.md` for further details.

## Project Status

The Python cleaning, integration, and EDA notebooks have been executed successfully in the current project environment.

Final cross-validation against approved SQL and Power BI results remains a separate validation task.
