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
    cloud_path = os.path.join(base_dir, "nyc_311_cloud.csv.gz")
    gz_path = cloud_path if os.path.exists(cloud_path) else os.path.join(base_dir, "nyc_311_cleaned.csv.gz")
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
    st.write("DIAG_STEP_1: calling load_data()")
    df, view_df = load_data()
    st.write(f"DIAG_STEP_2: loaded {len(df)} rows")
# DIAG_DOWNSTREAM_GUARD
try:
    except Exception as exc:
        st.error(f'Data load failed: {exc}')
        st.exception(exc)
        st.stop()
except Exception as exc:
    st.error(f'Downstream render failed: {exc}')
    st.exception(exc)

