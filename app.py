import streamlit as st
import polars as pl
from pathlib import Path
import shutil

from src.data_loader import load_and_merge_folder
from src.data_processor import calculate_derived_metrics

st.set_page_config(page_title="Nifty500 Tracker", layout="wide")
st.title("📈 Nifty 500 Screener History Tracker")

# ====================== SIDEBAR ======================
with st.sidebar:
    st.header("📂 Data Management")
    
    load_tab1, load_tab2 = st.tabs(["📁 Load from Folder", "⬆️ Upload CSVs"])

    with load_tab1:
        raw_folder = st.text_input("Raw CSVs Folder Path", "data/raw")
        if st.button("🔄 Load from Folder", type="primary", use_container_width=True):
            try:
                with st.spinner("Loading CSVs from folder..."):
                    long_df, wide_df = load_and_merge_folder(raw_folder)
                    wide_df = calculate_derived_metrics(wide_df)
                    
                    st.session_state.long_df = long_df
                    st.session_state.wide_df = wide_df
                    
                    st.success(f"✅ Loaded **{long_df['snapshot_date'].n_unique()}** snapshots")
            except Exception as e:
                st.error(f"Failed to load from folder: {e}")

    with load_tab2:
        uploaded_files = st.file_uploader(
            "Upload Tickertape Screener CSVs", 
            type=["csv"],
            accept_multiple_files=True,
            help="You can upload multiple historical files at once"
        )
        
        if uploaded_files and st.button("Process Uploaded Files", type="primary", use_container_width=True):
            try:
                with st.spinner("Processing uploaded files..."):
                    temp_dir = Path("temp_uploads")
                    if temp_dir.exists():
                        shutil.rmtree(temp_dir)
                    temp_dir.mkdir(exist_ok=True)

                    for uploaded_file in uploaded_files:
                        with open(temp_dir / uploaded_file.name, "wb") as f:
                            f.write(uploaded_file.getbuffer())

                    long_df, wide_df = load_and_merge_folder(str(temp_dir))
                    wide_df = calculate_derived_metrics(wide_df)

                    st.session_state.long_df = long_df
                    st.session_state.wide_df = wide_df
                    
                    st.success(f"✅ Successfully processed **{len(uploaded_files)}** file(s)")
            except Exception as e:
                st.error(f"Upload processing failed: {e}")

# ====================== MAIN APP ======================
if "long_df" not in st.session_state:
    st.info("👈 Please load data using the sidebar (Folder or Upload)")
    st.stop()

long_df: pl.DataFrame = st.session_state.long_df
wide_df: pl.DataFrame = st.session_state.wide_df

# Filters
col1, col2 = st.columns([1, 3])
with col1:
    metrics = sorted(long_df["Metric"].unique().to_list())
    selected_metric = st.selectbox("Select Indicator", metrics, index=metrics.index("Close Price") if "Close Price" in metrics else 0)

with col2:
    stock_list = sorted(wide_df["Stock_Name"].unique().to_list())
    selected_stocks = st.multiselect(
        "Select Stocks (by Name)", 
        stock_list, 
        default=stock_list[:8] if len(stock_list) > 8 else stock_list
    )

# Tabs
tab1, tab2, tab3 = st.tabs(["📋 Latest Overview", "📈 Time Evolution", "🔍 Raw Data Explorer"])

with tab1:
    st.subheader("Latest Snapshot")
    latest = wide_df.filter(pl.col("snapshot_date") == wide_df["snapshot_date"].max())
    
    if selected_stocks:
        latest = latest.filter(pl.col("Stock_Name").is_in(selected_stocks))
    
    display_cols = ["Stock_Name", "Close Price", "Target Price", "Percentage Upside", 
                   "PE Ratio", "Market Cap", "Sector"] if "Target Price" in latest.columns else \
                  ["Stock_Name", "Close Price", "PE Ratio", "Market Cap"]
    
    display_cols = [c for c in display_cols if c in latest.columns]
    st.dataframe(latest.select(display_cols), use_container_width=True, hide_index=True)

with tab2:
    st.subheader(f"📈 {selected_metric} Over Time")
    
    if selected_stocks:
        data = long_df.filter(
            (pl.col("Metric") == selected_metric) & 
            (pl.col("Stock_Name").is_in(selected_stocks))
        )
        
        if not data.is_empty():
            import plotly.express as px
            fig = px.line(
                data.to_pandas(),
                x="snapshot_date",
                y="Value",
                color="Stock_Name",
                markers=True,
                title=f"{selected_metric} Trend"
            )
            fig.update_layout(hovermode="x unified", height=650)
            st.plotly_chart(fig, use_container_width=True)
            
            if selected_metric in ["Percentage Upside", "Target Price", "Close Price"]:
                st.caption("💡 Tip: Compare Target Price vs actual Close Price to evaluate forecast accuracy.")
        else:
            st.warning("No data available for selected stocks and metric.")
    else:
        st.info("Select one or more stocks to see the time evolution chart.")

with tab3:
    st.subheader("Raw Data Explorer")
    dates = sorted(long_df["snapshot_date"].unique().to_list())
    selected_date = st.selectbox("Select Snapshot Date", dates, index=len(dates)-1)
    
    snapshot = wide_df.filter(pl.col("snapshot_date") == selected_date)
    if selected_stocks:
        snapshot = snapshot.filter(pl.col("Stock_Name").is_in(selected_stocks))
    
    st.dataframe(snapshot, use_container_width=True, hide_index=True)

st.caption(f"Total Snapshots: **{long_df['snapshot_date'].n_unique()}** | "
           f"Stocks: **{long_df['Stock_Name'].n_unique()}** | "
           f"Metrics: **{long_df['Metric'].n_unique()}**")