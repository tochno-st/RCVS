# RCVS Data Conversion

Python utility that exports all RCVS datasets into multiple formats and assembles supplementary materials into a single Excel workbook.

## Requirements

- Python 3.14+
- [uv](https://github.com/astral-sh/uv) (dependency manager)

Dependencies are declared in `pyproject.toml` and installed automatically by uv:

| Package | Purpose |
|---|---|
| `pyreadr` | Read `.Rds` files |
| `pandas` | Data manipulation |
| `openpyxl` | Read/write `.xlsx` files |
| `pyarrow` | Write `.parquet` files |

## Usage

```bash
uv run python main.py
```

## What it does

### Step 1 — Convert RDS datasets

Reads all four `.Rds` files from `data/` and saves them in four formats under `data/converted/`:

| Output name | Source file | Description | Rows |
|---|---|---|---|
| `RCVS_2018` | `rcvs_2018_dataset_*.Rds` | Cross-section 2018 | 16 818 |
| `RCVS_2021` | `rcvs_2021_dataset_*.Rds` | Cross-section 2021 | 14 431 |
| `RCVS_2024` | `rcvs_rdd_2024_*.Rds` | Cross-section 2024 (RDD) | 11 323 |
| `RCVS_panel_2021_2024` | `rcvs_panel_2024_*.Rds` | Panel 2021–2024 | 3 456 |

Output formats:

| Folder | Format | Notes |
|---|---|---|
| `data/converted/rds/` | `.Rds` | Copy of the original R binary file |
| `data/converted/csv/` | `.csv` | UTF-8 BOM encoding |
| `data/converted/xlsx/` | `.xlsx` | One file per dataset |
| `data/converted/parquet/` | `.parquet` | Columnar format via pyarrow |

### Step 2 — Combine supplementary materials

Reads all CSV files from `data/supplementary_data/` and all XLSX files from `data/supplementary_data/english_version/`, and saves them as a single workbook:

**`data/converted/supplementary_data.xlsx`**

| Sheet | Source file | Contents |
|---|---|---|
| `all_var_names_fixed` | CSV | All variable names across waves |
| `codebook_all_waves_eng` | CSV | English codebook: variable and value labels |
| `codebook_all_waves_rus` | CSV | Russian codebook: variable and value labels |
| `codebook_panels_eng` | CSV | English codebook for panel data |
| `key_pairs_rdd` | CSV | Variable name → label mapping (RDD dataset) |
| `key_pairs_panel` | CSV | Variable name → label mapping (panel dataset) |
| `panels_var_names_fixed` | CSV | Panel variable names |
| `qof_changes.csv` | CSV | Variable presence across waves |
| `all_waves_variables` | XLSX | English variable labels, all waves |
| `all_waves_values` | XLSX | English value labels, all waves |
| `panels_variables` | XLSX | English variable labels, panel |
| `panels_values` | XLSX | English value labels, panel |
| `rcvs_regions_iso_keys` | XLSX | Region codes with ISO keys |

### Step 3 — Inspect labels and build codebook

Checks each RDS file for embedded categorical/labelled columns (R `factor` and `haven::labelled` types) and cross-references them with the existing codebook CSVs.

Exports **`data/converted/codebook.xlsx`** with the following sheets:

| Sheet | Contents |
|---|---|
| `variable_labels_rdd` | Variable-level descriptions for the RDD dataset (Russian) |
| `variable_labels_panel` | Variable-level descriptions for the panel dataset (Russian) |
| `value_labels_eng` | Value codes with English labels, all waves |
| `value_labels_rus` | Value codes with Russian labels, all waves |
| `embedded_categories` | Categorical columns detected directly inside the RDS files |

**Note on labels:** RCVS datasets store value labels in two places:
- Embedded in the RDS as R `labelled`/`factor` vectors — documented in sheet `embedded_categories`.
- As standalone CSV codebooks in `data/supplementary_data/` — documented in sheets `value_labels_eng` and `value_labels_rus`.

Both sources are consistent; the codebook CSVs are the authoritative reference.

## Output structure

```
data/converted/
├── rds/
│   ├── RCVS_2018.Rds
│   ├── RCVS_2021.Rds
│   ├── RCVS_2024.Rds
│   └── RCVS_panel_2021_2024.Rds
├── csv/
│   ├── RCVS_2018.csv
│   ├── RCVS_2021.csv
│   ├── RCVS_2024.csv
│   └── RCVS_panel_2021_2024.csv
├── xlsx/
│   ├── RCVS_2018.xlsx
│   ├── RCVS_2021.xlsx
│   ├── RCVS_2024.xlsx
│   └── RCVS_panel_2021_2024.xlsx
├── parquet/
│   ├── RCVS_2018.parquet
│   ├── RCVS_2021.parquet
│   ├── RCVS_2024.parquet
│   └── RCVS_panel_2021_2024.parquet
├── supplementary_data.xlsx
└── codebook.xlsx
```
