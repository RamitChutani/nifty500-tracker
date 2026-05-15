import polars as pl
from pathlib import Path
from datetime import datetime
import re

def extract_date_from_filename(file_path: Path) -> datetime | None:
    """Extract date from filename like n500_data_download_5_14_2026.csv"""
    name = file_path.stem.lower()
    # Remove common prefix
    name = name.replace("n500_data_download_", "")
    
    patterns = [
        r'(\d{1,2})[._-](\d{1,2})[._-](\d{4})',   # MM_DD_YYYY
        r'(\d{4})[._-](\d{1,2})[._-](\d{1,2})',   # YYYY_MM_DD
    ]
    for pattern in patterns:
        match = re.search(pattern, name)
        if match:
            try:
                g = match.groups()
                if len(g[0]) == 4:  # YYYY first
                    return datetime(int(g[0]), int(g[1]), int(g[2]))
                else:  # MM_DD_YYYY
                    return datetime(int(g[2]), int(g[0]), int(g[1]))
            except:
                continue
    return None


def load_and_merge_folder(raw_folder: str):
    path = Path(raw_folder)
    if not path.exists():
        raise FileNotFoundError(f"Folder '{raw_folder}' not found.")

    csv_files = list(path.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {raw_folder}")

    dfs = []
    for file in csv_files:
        try:
            date = extract_date_from_filename(file)
            
            # Key fix: truncate_ragged_lines=True
            df = pl.read_csv(
                file,
                infer_schema_length=100000,      # Increased for safety
                truncate_ragged_lines=True,      # ← THIS IS THE FIX
                ignore_errors=True
            )
            
            if date:
                df = df.with_columns(pl.lit(date.date()).alias("snapshot_date"))
            else:
                df = df.with_columns(pl.lit(None).cast(pl.Date).alias("snapshot_date"))
            
            df = df.with_columns(pl.lit(file.name).alias("source_file"))
            dfs.append(df)
            
            print(f"✅ Loaded {file.name} ({date.date() if date else 'no date'})")
            
        except Exception as e:
            print(f"❌ Failed to load {file.name}: {e}")

    if not dfs:
        raise ValueError("No files could be loaded.")

    # Combine all snapshots
    combined = pl.concat(dfs, how="diagonal")

    # Standardize Stock Name
    if "Name" in combined.columns:
        combined = combined.with_columns(pl.col("Name").alias("Stock_Name"))
    elif "Company Name" in combined.columns:
        combined = combined.with_columns(pl.col("Company Name").alias("Stock_Name"))

    # Create long format for time series
    id_cols = ["snapshot_date", "Stock_Name"]
    if "Ticker" in combined.columns:
        id_cols.append("Ticker")
    
    value_vars = [c for c in combined.columns if c not in id_cols + ["source_file"]]

    long_df = combined.melt(
        id_vars=id_cols,
        value_vars=value_vars,
        variable_name="Metric",
        value_name="Value"
    ).with_columns(pl.col("Value").cast(pl.Float64, strict=False))

    return long_df, combined