"""
RCVS data conversion utility.

Converts RDS files → CSV, XLSX, Parquet.
Combines supplementary CSVs → single XLSX with sheets.
Extracts embedded labels from RDS and exports codebook.
"""

from pathlib import Path
import pandas as pd
import pyreadr
import warnings

DATA_DIR = Path("data")
SUPP_DIR = DATA_DIR / "supplementary_data"
OUT_DIR = DATA_DIR / "converted"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _rds_files() -> list[Path]:
    return sorted(DATA_DIR.glob("*.Rds"))


def read_rds(path: Path) -> pd.DataFrame:
    result = pyreadr.read_r(str(path))
    df = result[None]
    return df


def _read_csv_auto(path: Path) -> pd.DataFrame:
    """Read a CSV with automatic encoding and separator detection."""
    for enc in ("utf-8-sig", "utf-8", "cp1251", "latin-1"):
        for sep in (",", ";"):
            try:
                df = pd.read_csv(path, encoding=enc, sep=sep)
                if df.shape[1] > 1 or df.shape[0] > 0:
                    return df
            except (UnicodeDecodeError, Exception):
                continue
    # Last resort: engine='python' with sep detection
    return pd.read_csv(path, encoding="cp1251", sep=None, engine="python")


_NAME_MAP = {
    "rcvs_2018_dataset": "RCVS_2018",
    "rcvs_2021_dataset": "RCVS_2021",
    "rcvs_rdd_2024":     "RCVS_2024",
    "rcvs_panel_2024":   "RCVS_panel_2021_2024",
}


def _to_output_stem(filename_stem: str) -> str:
    """Map source filename stem to canonical output name."""
    import re
    base = re.sub(r"_\d{4}-\d{2}-\d{2}$", "", filename_stem)
    return _NAME_MAP.get(base, base)


# ---------------------------------------------------------------------------
# 1. RDS → CSV / XLSX / Parquet
# ---------------------------------------------------------------------------

def convert_rds_files(out_dir: Path = OUT_DIR) -> None:
    """Read every .Rds from data/ and export as CSV, XLSX, Parquet."""
    rds_files = _rds_files()
    if not rds_files:
        print("No .Rds files found in data/")
        return

    csv_dir = out_dir / "csv"
    xlsx_dir = out_dir / "xlsx"
    parquet_dir = out_dir / "parquet"
    rds_dir = out_dir / "rds"
    for d in (csv_dir, xlsx_dir, parquet_dir, rds_dir):
        d.mkdir(parents=True, exist_ok=True)

    for rds_path in rds_files:
        stem = _to_output_stem(rds_path.stem)
        print(f"  Reading {rds_path.name} …", end=" ", flush=True)
        df = read_rds(rds_path)
        print(f"{len(df):,} rows × {len(df.columns)} cols")

        # RDS (copy original)
        import shutil
        shutil.copy2(rds_path, rds_dir / f"{stem}.Rds")

        # CSV
        df.to_csv(csv_dir / f"{stem}.csv", index=False, encoding="utf-8-sig")

        # XLSX
        df.to_excel(xlsx_dir / f"{stem}.xlsx", index=False, engine="openpyxl")

        # Parquet
        df.to_parquet(parquet_dir / f"{stem}.parquet", index=False, engine="pyarrow")

    print(f"\nRDS    → {rds_dir}")
    print(f"CSV    → {csv_dir}")
    print(f"XLSX   → {xlsx_dir}")
    print(f"Parquet→ {parquet_dir}")


# ---------------------------------------------------------------------------
# 2. Supplementary CSVs → single XLSX
# ---------------------------------------------------------------------------

def combine_supplementary_csvs(out_dir: Path = OUT_DIR) -> None:
    """Combine all CSVs in supplementary_data/ and XLSXs from english_version/
    into one XLSX, one sheet each."""
    csv_files = sorted(SUPP_DIR.glob("*.csv"))
    xlsx_files = sorted((SUPP_DIR / "english_version").glob("*.xlsx"))

    if not csv_files and not xlsx_files:
        print("No files found in supplementary_data/")
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "supplementary_data.xlsx"

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        for csv_path in csv_files:
            sheet = csv_path.stem[:31]
            df = _read_csv_auto(csv_path)
            df.to_excel(writer, sheet_name=sheet, index=False)
            print(f"  {csv_path.name}  →  sheet '{sheet}'")

        for xlsx_path in xlsx_files:
            sheet = xlsx_path.stem[:31]
            df = pd.read_excel(xlsx_path, engine="openpyxl")
            df.to_excel(writer, sheet_name=sheet, index=False)
            print(f"  english_version/{xlsx_path.name}  →  sheet '{sheet}'")

    print(f"\nSupplementary XLSX → {out_path}")


# ---------------------------------------------------------------------------
# 3. Label inspection & codebook export
# ---------------------------------------------------------------------------

def _detect_labels_in_df(df: pd.DataFrame) -> dict:
    """
    Detect label-like information in a pandas DataFrame produced by pyreadr.

    pyreadr maps R 'factor' and haven 'labelled' types to pandas Categorical.
    Returns a dict:
      {column: {"type": "categorical", "categories": [...]}}
    """
    label_info = {}
    for col in df.columns:
        if pd.api.types.is_categorical_dtype(df[col]):
            cats = list(df[col].cat.categories)
            label_info[col] = {"type": "categorical", "categories": cats}
    return label_info


def _load_existing_codebooks() -> dict[str, pd.DataFrame]:
    """Load the reference codebooks from supplementary_data/."""
    books = {}
    for fname, key in [
        ("codebook_all_waves_eng.csv", "codebook_eng"),
        ("codebook_all_waves_rus.csv", "codebook_rus"),
        ("codebook_panels_eng.csv", "codebook_panels_eng"),
        ("key_pairs_rdd.csv", "variable_labels_rdd"),
        ("key_pairs_panel.csv", "variable_labels_panel"),
    ]:
        path = SUPP_DIR / fname
        if path.exists():
            books[key] = pd.read_csv(path, encoding="utf-8")
    return books


def build_and_export_codebook(out_dir: Path = OUT_DIR) -> None:
    """
    For each RDS file:
      - Detect embedded categorical / labelled columns via pyreadr.
      - Cross-reference with existing codebook CSVs.
    Export a unified 'codebook.xlsx' with:
      - Sheet 'variable_labels_rdd'   – variable-level descriptions (RDD dataset)
      - Sheet 'variable_labels_panel' – variable-level descriptions (panel dataset)
      - Sheet 'value_labels_eng'      – all values with English labels
      - Sheet 'value_labels_rus'      – all values with Russian labels
      - Sheet 'embedded_categories'   – any Categorical columns found in the RDS files
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "codebook.xlsx"

    existing = _load_existing_codebooks()

    # Collect embedded categorical info from all RDS files
    embedded_rows = []
    for rds_path in _rds_files():
        df = read_rds(rds_path)
        detected = _detect_labels_in_df(df)
        for col, info in detected.items():
            for cat in info["categories"]:
                embedded_rows.append({
                    "file": _to_output_stem(rds_path.stem),
                    "variable": col,
                    "category": cat,
                })
        print(f"  {rds_path.name}: {len(detected)} categorical/labelled columns detected")

    df_embedded = pd.DataFrame(embedded_rows) if embedded_rows else pd.DataFrame(
        columns=["file", "variable", "category"]
    )

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        sheet_map = {
            "variable_labels_rdd": "variable_labels_rdd",
            "variable_labels_panel": "variable_labels_panel",
            "codebook_eng": "value_labels_eng",
            "codebook_rus": "value_labels_rus",
        }
        for key, sheet in sheet_map.items():
            if key in existing:
                existing[key].to_excel(writer, sheet_name=sheet, index=False)

        df_embedded.to_excel(writer, sheet_name="embedded_categories", index=False)

    # Summary
    has_embedded = not df_embedded.empty
    print(f"\nCodebook → {out_path}")
    if has_embedded:
        print(f"  {len(df_embedded)} embedded category rows found across RDS files.")
        print("  Sheet 'embedded_categories' documents them.")
    else:
        print("  No embedded Categorical columns found in RDS files.")
        print("  Value labels are stored exclusively in the codebook CSVs.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("Step 1/3: Converting RDS files → CSV / XLSX / Parquet")
    print("=" * 60)
    convert_rds_files()

    print()
    print("=" * 60)
    print("Step 2/3: Combining supplementary CSVs → XLSX")
    print("=" * 60)
    combine_supplementary_csvs()

    print()
    print("=" * 60)
    print("Step 3/3: Inspecting labels & building codebook")
    print("=" * 60)
    build_and_export_codebook()

    print()
    print("Done. All outputs in data/converted/")


if __name__ == "__main__":
    main()
