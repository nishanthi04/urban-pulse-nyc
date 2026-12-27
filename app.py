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
def get_connection():
    host = os.getenv("MYSQL_HOST")
    if not host:
        return None, False
    import mysql.connector
    conn = mysql.connector.connect(
        host=host,
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DB", "urban_pulse_db"),
    )
    return conn, False
@st.cache_data(ttl=300)
def load_data():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    gz_path = os.path.join(base_dir, "nyc_311_cleaned.csv.gz")
    csv_path = os.path.join(base_dir, "nyc_311_cleaned.csv")
    conn, _ = get_connection()
    if conn is None:
        data_path = gz_path if os.path.exists(gz_path) else csv_path
        if not os.path.exists(data_path):
            raise FileNotFoundError("Missing nyc_311_cleaned.csv.gz in repo root.")
        df = pd.read_csv(data_path)
        if "is_closed" not in df.columns and "status" in df.columns:
            df["is_closed"] = df["status"].astype(str).str.lower().isin(["closed", "resolved"]).astype(int)
        df["is_closed"] = pd.to_numeric(df.get("is_closed", 0), errors="coerce").fillna(0)
        view_df = (
            df.groupby("agency", dropna=False)
            .agg(
                total_requests=("unique_key", "count"),
                closure_pct=("is_closed", lambda s: round(s.mean() * 100, 2)),
            )
            .reset_index()
            .sort_values("total_requests", ascending=False)
        )
    else:
        query = "SELECT * FROM service_requests"
        view_query = "SELECT * FROM vw_agency_performance ORDER BY total_requests DESC"
        try:
            df = pd.read_sql(query, conn)
            view_df = pd.read_sql(view_query, conn)
        finally:
            conn.close()
    if "created_date" in df.columns:
        df["created_date"] = pd.to_datetime(df["created_date"], errors="coerce")
    for col in ["latitude", "longitude", "resolution_hours", "is_closed"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "is_closed" in df.columns:
        df["is_closed"] = df["is_closed"].fillna(0)
    return df, view_df


@st.cache_data(ttl=300)
def load_data():
    conn, is_engine = get_connection()
    query = """
        SELECT
            unique_key, created_date, closed_date, agency, agency_name,
            complaint_type, descriptor, borough, status, is_closed,
            resolution_hours, invalid_date_flag, created_year, created_month,
            created_weekday, created_hour, latitude, longitude,
            open_data_channel_type, incident_zip
        FROM service_requests
    """
    view_query = "SELECT * FROM vw_agency_performance ORDER BY total_requests DESC"
    try:
        if is_engine:
            with conn.connect() as c:
                df = pd.read_sql(query, c)
                view_df = pd.read_sql(view_query, c)
        else:
            try:
                df = pd.read_sql(query, conn)
                view_df = pd.read_sql(view_query, conn)
            finally:
                conn.close()
    except Exception as exc:
        st.error(f"Database query failed: {exc}")
        st.stop()
    df["created_date"] = pd.to_datetime(df["created_date"], errors="coerce")
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df["resolution_hours"] = pd.to_numeric(df["resolution_hours"], errors="coerce")
    df["is_closed"] = pd.to_numeric(df["is_closed"], errors="coerce").fillna(0)
    return df, view_df
df, view_df = load_data()
# Sidebar Brand & Skyline SVG
st.sidebar.markdown(
    """
    <div class="sidebar-brand">
        <svg width="110" height="44" viewBox="0 0 110 44" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M5 42V28H15V20H24V42M24 42V14H34V42M34 42V22H44V10L48 4L52 10V22H62V42M62 42V18H74V42M74 42V26H86V16H94V42M94 42V30H105V42" stroke="#38bdf8" stroke-width="1.8"/>
            <path d="M2 35H20L26 24L32 39L38 18L44 35L52 29L60 35H108" stroke="#22d3ee" stroke-width="1.5" opacity="0.85"/>
        </svg>
        <div class="sidebar-title">URBAN PULSE</div>
        <div class="sidebar-sub">NYC 311 Intelligence</div>
    </div>
    """,
    unsafe_allow_html=True,
)
page = st.sidebar.radio(
    "Navigation",
    [
        "Executive Dashboard",
        "15 Analyst Investigations",
        "Geographic Heatmaps",
        "Data Quality & Dictionary",
    ],
    label_visibility="collapsed",
)
st.sidebar.markdown("---")
st.sidebar.markdown("**Filters**")
boroughs = sorted([b for b in df["borough"].dropna().unique()])
agencies = sorted([a for a in df["agency"].dropna().unique()])
complaints = sorted([c for c in df["complaint_type"].dropna().unique()])
# Unselected by default
selected_boroughs = st.sidebar.multiselect("Borough", boroughs, placeholder="All Boroughs")
selected_agencies = st.sidebar.multiselect("Agency", agencies, placeholder="All Agencies")
selected_complaints = st.sidebar.multiselect("Complaint Category", complaints, placeholder="All Complaints")
filtered = df.copy()
if selected_boroughs:
    filtered = filtered[filtered["borough"].isin(selected_boroughs)]
if selected_agencies:
    filtered = filtered[filtered["agency"].isin(selected_agencies)]
if selected_complaints:
    filtered = filtered[filtered["complaint_type"].isin(selected_complaints)]
st.sidebar.markdown(
    f'<div class="status-dot">● Connected • {len(filtered):,} / {len(df):,} records</div>',
    unsafe_allow_html=True,
)
# Clean Header (no internal DB table names)
st.markdown(
    '<div class="main-title">URBAN PULSE: NYC Citizen Complaint Intelligence & Resolution Analytics</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="main-sub">Interactive Analytics & Service Demand Monitoring (100,000+ Records Extracted from NYC Open Data API)</div>',
    unsafe_allow_html=True,
)
# Color-Accented KPI Cards
total_req = len(filtered)
closed_cnt = int(filtered["is_closed"].sum())
open_cnt = total_req - closed_cnt
closure_rate = (closed_cnt / total_req * 100) if total_req else 0.0
valid_res = filtered["resolution_hours"].dropna()
avg_res = valid_res.mean() if len(valid_res) else 0.0
med_res = valid_res.median() if len(valid_res) else 0.0
over_72_cnt = int((valid_res > 72).sum()) if len(valid_res) else 0
over_72_pct = ((valid_res > 72).mean() * 100) if len(valid_res) else 0.0
c1, c2, c3, c4, c5 = st.columns(5)
kpis = [
    ("Total Requests", f"{total_req:,}", "#f8fafc", "Distinct 311 Keys"),
    ("Recorded Closure Rate", f"{closure_rate:.1f}%", "#10b981", f"{closed_cnt:,} Closed cases"),
    ("Open / Pending Requests", f"{open_cnt:,}", "#f59e0b", f"{(100 - closure_rate):.1f}% Active tickets"),
    ("Median Resolution Duration", f"{med_res:.1f} hrs", "#f8fafc", f"Mean: {avg_res:.1f} hrs (skewed)"),
    ("Over 72-Hour Threshold", f"{over_72_pct:.1f}%", "#ef4444", f"{over_72_cnt:,} cases exceeding 72h"),
]
for col, (label, val, color, sub) in zip([c1, c2, c3, c4, c5], kpis):
    col.markdown(
        f'<div class="kpi-card">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value" style="color:{color};">{val}</div>'
        f'<div class="kpi-sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )
palette = ["#3b82f6", "#10b981", "#f59e0b", "#fb923c", "#818cf8", "#f87171", "#a78bfa", "#38bdf8", "#34d399", "#fbbf24"]
if page == "Executive Dashboard":
    left, right = st.columns(2)
    with left:
        st.markdown('<div class="section-title">Top 10 Complaint Categories by Request Volume</div>', unsafe_allow_html=True)
        top_c = filtered["complaint_type"].value_counts().head(10).sort_values()
        if HAS_PLOTLY and not top_c.empty:
            fig = go.Figure(
                go.Bar(
                    x=top_c.values,
                    y=top_c.index,
                    orientation="h",
                    marker_color=palette[: len(top_c)][::-1],
                    text=[f"{v:,}" for v in top_c.values],
                    textposition="outside",
                    cliponaxis=False,
                )
            )
            fig.update_layout(
                height=310,
                template="plotly_dark",
                paper_bgcolor="#111827",
                plot_bgcolor="#111827",
                margin=dict(l=10, r=70, t=10, b=10),
                xaxis=dict(
                    showgrid=True,
                    gridcolor="#1f2937",
                    range=[0, top_c.max() * 1.18],
                ),
                yaxis=dict(showgrid=False),
            )
            st.plotly_chart(fig, width="stretch")
        else:
            st.bar_chart(top_c, height=310, width="stretch")
    with right:
        st.markdown('<div class="section-title">Agency Workload & Request Volume</div>', unsafe_allow_html=True)
        v_plot = view_df.head(6)
        if HAS_PLOTLY and not v_plot.empty:
            fig = go.Figure(
                go.Bar(
                    x=v_plot["agency"],
                    y=v_plot["total_requests"],
                    marker_color=palette[: len(v_plot)],
                    text=[f"{int(v):,}" for v in v_plot["total_requests"]],
                    textposition="outside",
                )
            )
            fig.update_layout(
                height=310,
                template="plotly_dark",
                paper_bgcolor="#111827",
                plot_bgcolor="#111827",
                margin=dict(l=10, r=10, t=20, b=10),
                yaxis=dict(showgrid=True, gridcolor="#1f2937"),
            )
            st.plotly_chart(fig, width="stretch")
        else:
            st.bar_chart(v_plot.set_index("agency")["total_requests"], height=310, width="stretch")
    c_trend, c_heat = st.columns(2)
    with c_trend:
        st.markdown('<div class="section-title">Monthly Demand Trend</div>', unsafe_allow_html=True)
        trend = (
            filtered.dropna(subset=["created_date"])
            .assign(year_month=lambda d: d["created_date"].dt.to_period("M").astype(str))
            .groupby("year_month")
            .size()
            .reset_index(name="requests")
        )
        if HAS_PLOTLY and not trend.empty:
            fig = px.area(trend, x="year_month", y="requests", template="plotly_dark")
            fig.update_traces(line_color="#22d3ee", fillcolor="rgba(34,211,238,0.18)")
            fig.update_layout(
                height=265,
                paper_bgcolor="#111827",
                plot_bgcolor="#111827",
                margin=dict(l=10, r=10, t=10, b=10),
                xaxis_title="",
                yaxis_title="",
            )
            st.plotly_chart(fig, width="stretch")
        else:
            st.line_chart(trend.set_index("year_month"), height=265, width="stretch")
    with c_heat:
        st.markdown('<div class="section-title">Hourly & Weekly Demand Distribution</div>', unsafe_allow_html=True)
        heat_df = filtered.dropna(subset=["created_weekday", "created_hour"])
        if not heat_df.empty and HAS_PLOTLY:
            pivot = heat_df.pivot_table(
                index="created_weekday",
                columns="created_hour",
                values="unique_key",
                aggfunc="count",
                fill_value=0,
            )
            day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
            existing_days = [d for d in day_order if d in pivot.index]
            if existing_days:
                pivot = pivot.reindex(existing_days)
            fig = go.Figure(
                data=go.Heatmap(
                    z=pivot.values,
                    x=pivot.columns,
                    y=pivot.index,
                    colorscale="RdBu_r",
                )
            )
            fig.update_layout(
                height=265,
                template="plotly_dark",
                paper_bgcolor="#111827",
                plot_bgcolor="#111827",
                margin=dict(l=10, r=10, t=10, b=10),
            )
            st.plotly_chart(fig, width="stretch")
        else:
            st.dataframe(heat_df.groupby("created_hour").size().rename("requests"), width="stretch")
    # Bottom row split: Geographic Map + Borough Table
    m_col, b_col = st.columns([1.3, 1])
    with m_col:
        st.markdown('<div class="section-title">Geographic Concentration & Resolution Performance</div>', unsafe_allow_html=True)
        geo_df = filtered.dropna(subset=["latitude", "longitude"])
        geo_df = geo_df[
            geo_df["latitude"].between(40.45, 40.95) & geo_df["longitude"].between(-74.30, -73.65)
        ]
        if not geo_df.empty and HAS_PYDECK:
            sample = geo_df.sample(min(len(geo_df), 12000), random_state=42)
            layer = pdk.Layer(
                "HeatmapLayer",
                data=sample[["latitude", "longitude"]],
                get_position="[longitude, latitude]",
                radiusPixels=28,
                intensity=1,
                threshold=0.05,
            )
            view_state = pdk.ViewState(latitude=40.7128, longitude=-74.0060, zoom=10, pitch=0)
            st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view_state, map_style="dark"), height=280)
        elif not geo_df.empty:
            st.map(geo_df.sample(min(len(geo_df), 8000), random_state=42)[["latitude", "longitude"]], size=10)
        else:
            st.info("No valid NYC coordinates in the current filter selection.")
    with b_col:
        st.markdown('<div class="section-title">Borough Volume & Median Resolution</div>', unsafe_allow_html=True)
        b_summary = (
            filtered.groupby("borough", dropna=False)
            .agg(
                Requests=("unique_key", "count"),
                Closure_Pct=("is_closed", lambda s: round(s.mean() * 100, 1)),
                Median_Hrs=("resolution_hours", lambda s: round(s.median(), 1)),
            )
            .sort_values("Requests", ascending=False)
        )
        st.dataframe(b_summary, height=280, width="stretch")
elif page == "15 Analyst Investigations":
    st.markdown('<div class="section-title">Agency Performance Summary</div>', unsafe_allow_html=True)
    st.dataframe(view_df, width="stretch")
    st.markdown('<div class="section-title">Channel Distribution</div>', unsafe_allow_html=True)
    st.bar_chart(filtered["open_data_channel_type"].value_counts().head(10), width="stretch")
    st.markdown('<div class="section-title">Slowest Complaint Types (Median Resolution Hours)</div>', unsafe_allow_html=True)
    slow = (
        filtered.groupby("complaint_type")
        .agg(count=("unique_key", "count"), median_hrs=("resolution_hours", "median"))
        .query("count >= 50")
        .sort_values("median_hrs", ascending=False)
        .head(15)
    )
    st.dataframe(slow, width="stretch")
elif page == "Geographic Heatmaps":
    st.markdown('<div class="section-title">NYC 311 Density Heatmap</div>', unsafe_allow_html=True)
    geo_df = filtered.dropna(subset=["latitude", "longitude"])
    geo_df = geo_df[
        geo_df["latitude"].between(40.45, 40.95) & geo_df["longitude"].between(-74.30, -73.65)
    ]
    st.caption(f"Mapping up to 20,000 points from {len(geo_df):,} valid NYC coordinates.")
    if not geo_df.empty and HAS_PYDECK:
        sample = geo_df.sample(min(len(geo_df), 20000), random_state=42)
        layer = pdk.Layer(
            "HeatmapLayer",
            data=sample[["latitude", "longitude"]],
            get_position="[longitude, latitude]",
            radiusPixels=30,
            intensity=1.2,
            threshold=0.04,
        )
        view_state = pdk.ViewState(latitude=40.7128, longitude=-74.0060, zoom=10.5, pitch=0)
        st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view_state, map_style="dark"), height=520)
    elif not geo_df.empty:
        st.map(geo_df.sample(min(len(geo_df), 15000), random_state=42)[["latitude", "longitude"]], size=12)
    else:
        st.info("No valid NYC latitude/longitude rows in the current filter selection.")
elif page == "Data Quality & Dictionary":
    st.markdown('<div class="section-title">Data Quality Metrics</div>', unsafe_allow_html=True)
    q1, q2, q3 = st.columns(3)
    q1.metric("Invalid Date Flags", f"{int(pd.to_numeric(filtered['invalid_date_flag'], errors='coerce').fillna(0).sum()):,}")
    q2.metric("Missing Coordinates", f"{int(filtered['latitude'].isna().sum()):,}")
    q3.metric("Missing Resolution Hours", f"{int(filtered['resolution_hours'].isna().sum()):,}")
    for fname in ["data_dictionary.md", "validation_log.md", "final_report.md"]:
        fpath = os.path.join(r"C:\urban_pulse_nyc", fname)
        if os.path.exists(fpath):
            with st.expander(fname, expanded=(fname == "data_dictionary.md")):
                with open(fpath, "r", encoding="utf-8") as f:
                    st.markdown(f.read())
