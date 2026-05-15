import polars as pl

def calculate_derived_metrics(df_wide: pl.DataFrame) -> pl.DataFrame:
    """Add calculated columns"""
    if all(col in df_wide.columns for col in ["Close Price", "Percentage Upside"]):
        df_wide = df_wide.with_columns([
            (pl.col("Close Price") * (1 + pl.col("Percentage Upside") / 100))
            .round(2)
            .alias("Target Price")
        ])
    return df_wide