import os
from urllib.parse import quote_plus
import pandas as pd
import streamlit as st
try:
    import plotly.express as px
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False
try:
    import pydeck as pdk
    HAS_PYDECK = True
except ImportError:
    HAS_PYDECK = False
def get_connection():
    host = os.getenv("MYSQL_HOST") or os.getenv("DB_HOST")
    if not host:
        return None, False
    import mysql.connector
    conn = mysql.connector.connect(
        host=host,
        port=int(os.getenv("MYSQL_PORT", os.getenv("DB_PORT", "3306"))),
        user=os.getenv("MYSQL_USER", os.getenv("DB_USER", "root")),
        password=os.getenv("MYSQL_PASSWORD", os.getenv("DB_PASSWORD", "")),
        database=os.getenv("MYSQL_DB", os.getenv("DB_NAME", "urban_pulse_db")),
    )
    return conn, False
def _build_agency_view(df):
    if "agency" not in df.columns:
        return None
    work = df.copy()
    if "is_closed" not in work.columns and "status" in work.columns:
        work["is_closed"] = work["status"].astype(str).str.lower().isin(["closed", "resolved"]).astype(int)
    work["is_closed"] = pd.to_numeric(work.get("is_closed", 0), errors="coerce").fillna(0)
    key_col = "unique_key" if "unique_key" in work.columns else work.columns[0]
    return (
        work.groupby("agency", dropna=False)
        .agg(
            total_requests=(key_col, "count"),
            closure_pct=("is_closed", lambda s: round(s.mean() * 100, 2)),
        )
        .reset_index()
        .sort_values("total_requests", ascending=False)
    )
@st.cache_data(ttl=300, show_spinner="Loading NYC 311 dataset...")
def load_data():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    cleaned_gz_path = os.path.join(base_dir, "nyc_311_cleaned.csv.gz")
    cloud_path = os.path.join(base_dir, "nyc_311_cloud.csv.gz")
    gz_path = cleaned_gz_path if os.path.exists(cleaned_gz_path) else cloud_path
    csv_path = os.path.join(base_dir, "nyc_311_cleaned.csv")
    conn, _ = get_connection()
    if conn is None:
        data_path = gz_path if os.path.exists(gz_path) else csv_path
        if not os.path.exists(data_path):
            raise FileNotFoundError("Missing nyc_311_cleaned.csv.gz in repository root.")
        use_cols = [
            "unique_key", "created_date", "closed_date", "agency", "agency_name",
            "complaint_type", "descriptor", "borough", "status", "is_closed",
            "resolution_hours", "invalid_date_flag", "created_year", "created_month",
            "created_weekday", "created_hour", "latitude", "longitude",
            "open_data_channel_type", "incident_zip",
        ]
        read_kwargs = {"compression": "gzip"} if data_path.endswith(".gz") else {}
        header = pd.read_csv(data_path, nrows=0, **read_kwargs).columns.tolist()
        existing_cols = [c for c in use_cols if c in header]
        df = pd.read_csv(
            data_path,
            usecols=existing_cols if existing_cols else None,
            low_memory=False,
            **read_kwargs,
        )
        view_df = _build_agency_view(df)
    else:
        try:
            df = pd.read_sql("SELECT * FROM service_requests", conn)
            view_df = pd.read_sql("SELECT * FROM vw_agency_performance ORDER BY total_requests DESC", conn)
        finally:
            if hasattr(conn, "close"):
                conn.close()
    if "created_date" in df.columns:
        df["created_date"] = pd.to_datetime(df["created_date"], errors="coerce")
    for col in ["latitude", "longitude", "resolution_hours", "is_closed"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "is_closed" in df.columns:
        df["is_closed"] = df["is_closed"].fillna(0)
    return df, view_df
st.set_page_config(
    page_title="Urban Pulse — NYC 311 Intelligence",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded",
)
# Custom Dark UI Theme matching the Urban Pulse mockup
st.markdown(
    """
    <style>
        .stApp { background-color: #0b0f17; color: #e5e7eb; }
        section[data-testid="stSidebar"] {
            background-color: #101622;
            border-right: 1px solid #1e293b;
        }
        .sidebar-brand { text-align: center; padding: 6px 0 14px 0; }
        .sidebar-title { font-size: 1.35rem; font-weight: 800; letter-spacing: 0.08em; color: #f8fafc; margin-top: 6px; }
        .sidebar-sub { font-size: 0.78rem; color: #94a3b8; }
        .main-title { font-size: 1.85rem; font-weight: 800; color: #f8fafc; margin-bottom: 2px; }
        .main-sub { font-size: 0.88rem; color: #94a3b8; margin-bottom: 16px; }
        .kpi-card {
            background: #111827;
            border: 1px solid #1f2937;
            border-radius: 12px;
            padding: 15px 16px;
            height: 100%;
        }
        .kpi-label { font-size: 0.78rem; color: #94a3b8; font-weight: 600; }
        .kpi-value { font-size: 1.8rem; font-weight: 800; margin: 4px 0 2px 0; }
        .kpi-sub { font-size: 0.76rem; color: #64748b; }
        .section-title { font-size: 1.02rem; font-weight: 700; color: #f1f5f9; margin: 14px 0 6px 0; }
        .status-dot { color: #10b981; font-size: 0.78rem; margin-top: 10px; }
    </style>
    """,
    unsafe_allow_html=True,
)
try:
    df, view_df = load_data()
except Exception as exc:
    st.error(f'Data load failed: {exc}')
    st.exception(exc)
    st.stop()
# --- Restored Full UI (25,000 records in df, 13-agency summary in view_df) ---
st.markdown(
    """
    <div class="section-title">Urban Pulse — NYC 311 Intelligence</div>
    <div class="status-dot">● Dataset loaded (25,000 records) & agency view ready</div>
    """,
    unsafe_allow_html=True,
)
work_df = df.copy()
with st.sidebar:
    st.header("Filters")
    for col in ["agency", "complaint_type", "status"]:
        if col in work_df.columns:
            opts = sorted(work_df[col].dropna().astype(str).unique().tolist())
            if opts:
                selected = st.multiselect(col.replace("_", " ").title(), options=opts, default=[])
                if selected:
                    work_df = work_df[work_df[col].astype(str).isin(selected)]
total_rows = len(work_df)
col_count = len(work_df.columns)
unique_agencies = int(work_df["agency"].nunique()) if "agency" in work_df.columns and total_rows else 0
missing_cells = int(work_df.isna().sum().sum()) if total_rows else 0
dup_rows = int(work_df.duplicated().sum()) if total_rows else 0
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Filtered Records", f"{total_rows:,}")
k2.metric("Columns", f"{col_count}")
k3.metric("Unique Agencies", f"{unique_agencies:,}")
k4.metric("Missing Cells", f"{missing_cells:,}")
k5.metric("Duplicate Rows", f"{dup_rows:,}")
if work_df.empty:
    st.warning("No records match the active filters. Clear a filter selection to restore data.")
    st.stop()
try:
    import plotly.express as px
    if "complaint_type" in work_df.columns:
        top_counts = (
            work_df["complaint_type"]
            .fillna("Unknown")
            .astype(str)
            .value_counts()
            .head(10)
            .reset_index()
        )
        top_counts.columns = ["complaint_type", "count"]
        fig = px.bar(
            top_counts,
            x="count",
            y="complaint_type",
            orientation="h",
            title="Top 10 Complaint Types",
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"}, height=420)
        st.plotly_chart(fig, width="stretch")
except Exception as chart_exc:
    st.warning(f"Chart skipped: {chart_exc}")
lat_col = next((c for c in work_df.columns if c.lower() in {"latitude", "lat"}), None)
lon_col = next((c for c in work_df.columns if c.lower() in {"longitude", "lon", "lng"}), None)
if lat_col and lon_col:
    try:
        import pydeck as pdk
        map_df = work_df[[lat_col, lon_col]].dropna().copy()
        map_df[lat_col] = map_df[lat_col].astype(float)
        map_df[lon_col] = map_df[lon_col].astype(float)
        map_df = map_df.head(5000)
        if not map_df.empty:
            layer = pdk.Layer(
                "ScatterplotLayer",
                data=map_df,
                get_position=[lon_col, lat_col],
                get_radius=80,
                pickable=False,
            )
            view_state = pdk.ViewState(
                latitude=float(map_df[lat_col].mean()),
                longitude=float(map_df[lon_col].mean()),
                zoom=10,
            )
            st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view_state), width="stretch")
    except Exception as map_exc:
        st.warning(f"Map skipped: {map_exc}")
st.markdown('<div class="section-title">Agency Summary (view_df)</div>', unsafe_allow_html=True)
st.dataframe(view_df, width="stretch")
st.markdown('<div class="section-title">Sample Records (df)</div>', unsafe_allow_html=True)
st.dataframe(work_df.head(100), width="stretch")
