import os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
st.set_page_config(
    page_title="Urban Pulse — NYC 311 Intelligence",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown(
    """
    <style>
        .stApp { background-color: #0b0f17; color: #e5e7eb; }
        section[data-testid="stSidebar"] {
            background-color: #0f172a;
            border-right: 1px solid #1e293b;
        }
        .brand-box { padding: 6px 0 12px 0; border-bottom: 1px solid #1e293b; margin-bottom: 14px; }
        .brand-title { font-size: 1.35rem; font-weight: 800; letter-spacing: 0.08em; color: #f8fafc; }
        .brand-sub { font-size: 0.8rem; color: #94a3b8; }
        .kpi-card {
            background: #111827;
            border: 1px solid #1f2937;
            border-radius: 10px;
            padding: 14px 16px;
            height: 100%;
        }
        .kpi-label { font-size: 0.78rem; color: #94a3b8; font-weight: 600; }
        .kpi-val { font-size: 1.75rem; font-weight: 800; margin: 4px 0; }
        .kpi-sub { font-size: 0.75rem; color: #64748b; }
        .conn-dot { color: #10b981; font-size: 0.8rem; margin-top: 10px; font-weight: 600; }
    </style>
    """,
    unsafe_allow_html=True,
)
def _build_agency_view(df: pd.DataFrame) -> pd.DataFrame:
    if "agency" not in df.columns:
        return pd.DataFrame(columns=["agency", "total_requests", "closure_rate"])
    grouped = df.groupby("agency", dropna=False).agg(
        total_requests=("agency", "size"),
        closure_rate=("is_closed", "mean"),
    )
    return grouped.reset_index().sort_values("total_requests", ascending=False)
@st.cache_data(ttl=300, show_spinner="Loading 100,000 NYC 311 records...")
def load_data():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    cleaned_gz_path = os.path.join(base_dir, "nyc_311_cleaned.csv.gz")
    cloud_path = os.path.join(base_dir, "nyc_311_cloud.csv.gz")
    csv_path = os.path.join(base_dir, "nyc_311_cleaned.csv")
    gz_path = cleaned_gz_path if os.path.exists(cleaned_gz_path) else cloud_path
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
    if "created_date" in df.columns:
        df["created_date"] = pd.to_datetime(df["created_date"], errors="coerce")
    for col in ["latitude", "longitude", "resolution_hours", "is_closed"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "is_closed" in df.columns:
        df["is_closed"] = df["is_closed"].fillna(0)
    if "created_month" not in df.columns and "created_date" in df.columns:
        df["created_month"] = df["created_date"].dt.to_period("M").astype(str)
    if "created_weekday" not in df.columns and "created_date" in df.columns:
        df["created_weekday"] = df["created_date"].dt.day_name()
    if "created_hour" not in df.columns and "created_date" in df.columns:
        df["created_hour"] = df["created_date"].dt.hour
    view_df = _build_agency_view(df)
    return df, view_df
df, view_df = load_data()
total_loaded = len(df)
with st.sidebar:
    st.markdown(
        '<div class="brand-box"><div class="brand-title">URBAN PULSE</div>'
        '<div class="brand-sub">NYC 311 Intelligence</div></div>',
        unsafe_allow_html=True,
    )
    page = st.radio(
        "Navigation",
        [
            "Executive Dashboard",
            "15 Analyst Investigations",
            "Geographic Heatmaps",
            "Data Quality & Dictionary",
        ],
        label_visibility="collapsed",
    )
    st.divider()
    st.markdown("### Filters")
    borough_opts = sorted(df["borough"].dropna().astype(str).unique().tolist()) if "borough" in df.columns else []
    agency_opts = sorted(df["agency"].dropna().astype(str).unique().tolist()) if "agency" in df.columns else []
    complaint_opts = sorted(df["complaint_type"].dropna().astype(str).unique().tolist()) if "complaint_type" in df.columns else []
    sel_borough = st.multiselect("Borough", borough_opts, default=[], placeholder="All Boroughs")
    sel_agency = st.multiselect("Agency", agency_opts, default=[], placeholder="All Agencies")
    sel_complaint = st.multiselect("Complaint Category", complaint_opts, default=[], placeholder="All Complaints")
    st.markdown(
        f'<div class="conn-dot">● Connected • {total_loaded:,} / {total_loaded:,} records</div>',
        unsafe_allow_html=True,
    )
work_df = df
if sel_borough:
    work_df = work_df[work_df["borough"].astype(str).isin(sel_borough)]
if sel_agency:
    work_df = work_df[work_df["agency"].astype(str).isin(sel_agency)]
if sel_complaint:
    work_df = work_df[work_df["complaint_type"].astype(str).isin(sel_complaint)]
n_rows = len(work_df)
distinct_keys = int(work_df["unique_key"].nunique()) if "unique_key" in work_df.columns else n_rows
closed_cnt = int((work_df["is_closed"] == 1).sum()) if "is_closed" in work_df.columns else 0
open_cnt = max(n_rows - closed_cnt, 0)
closure_rate = (closed_cnt / n_rows * 100) if n_rows else 0.0
open_rate = (open_cnt / n_rows * 100) if n_rows else 0.0
res = work_df["resolution_hours"].dropna() if "resolution_hours" in work_df.columns else pd.Series(dtype=float)
median_res = float(res.median()) if len(res) else 0.0
mean_res = float(res.mean()) if len(res) else 0.0
over_72_cnt = int((res > 72).sum()) if len(res) else 0
over_72_pct = (over_72_cnt / len(res) * 100) if len(res) else 0.0
if page == "Executive Dashboard":
    k1, k2, k3, k4, k5 = st.columns(5)
    cards = [
        (k1, "Total Requests", f"{n_rows:,}", f"{distinct_keys:,} Distinct 311 Keys", "#f8fafc"),
        (k2, "Recorded Closure Rate", f"{closure_rate:.1f}%", f"{closed_cnt:,} Closed cases", "#10b981"),
        (k3, "Open / Pending Requests", f"{open_cnt:,}", f"{open_rate:.1f}% Active tickets", "#f59e0b"),
        (k4, "Median Resolution Duration", f"{median_res:.1f} hrs", f"Mean: {mean_res:.1f} hrs (skewed)", "#38bdf8"),
        (k5, "Over 72-Hour Threshold", f"{over_72_pct:.1f}%", f"{over_72_cnt:,} cases exceeding 72h", "#ef4444"),
    ]
    for col, label, val, sub, color in cards:
        col.markdown(
            f'<div class="kpi-card"><div class="kpi-label">{label}</div>'
            f'<div class="kpi-val" style="color:{color};">{val}</div>'
            f'<div class="kpi-sub">{sub}</div></div>',
            unsafe_allow_html=True,
        )
    c_left, c_right = st.columns(2)
    with c_left:
        st.subheader("Top 10 Complaint Categories by Request Volume")
        if "complaint_type" in work_df.columns and n_rows:
            top_c = work_df["complaint_type"].value_counts().head(10).sort_values()
            fig_c = px.bar(
                x=top_c.values, y=top_c.index, orientation="h", text=top_c.values,
                labels={"x": "Requests", "y": "Complaint Type"}, template="plotly_dark",
            )
            fig_c.update_traces(texttemplate="%{text:,}", textposition="outside", cliponaxis=False)
            fig_c.update_layout(
                height=370,
                xaxis=dict(range=[0, float(top_c.max()) * 1.18]),
                margin=dict(l=10, r=60, t=20, b=35),
            )
            st.plotly_chart(fig_c, use_container_width=True)
    with c_right:
        st.subheader("Agency Workload & Request Volume")
        if "agency" in work_df.columns and n_rows:
            top_a = work_df["agency"].value_counts().head(6)
            fig_a = px.bar(
                x=top_a.index, y=top_a.values, text=top_a.values,
                labels={"x": "Agency", "y": "Requests"}, template="plotly_dark",
            )
            fig_a.update_traces(texttemplate="%{text:,}", textposition="outside", cliponaxis=False)
            fig_a.update_layout(
                height=370,
                yaxis=dict(range=[0, float(top_a.max()) * 1.18]),
                margin=dict(l=10, r=25, t=20, b=45),
            )
            st.plotly_chart(fig_a, use_container_width=True)
    t_left, t_right = st.columns(2)
    with t_left:
        st.subheader("Monthly Demand Trend")
        if "created_month" in work_df.columns and n_rows:
            m_df = work_df["created_month"].dropna().astype(str).value_counts().sort_index()
            fig_m = px.line(x=m_df.index, y=m_df.values, markers=True, template="plotly_dark")
            fig_m.update_layout(height=280, margin=dict(l=10, r=20, t=20, b=20))
            st.plotly_chart(fig_m, use_container_width=True)
    with t_right:
        st.subheader("Hourly & Weekly Demand Distribution")
        if {"created_weekday", "created_hour"}.issubset(work_df.columns) and n_rows:
            days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
            piv = (
                work_df.pivot_table(index="created_weekday", columns="created_hour", values="agency", aggfunc="count", fill_value=0)
                .reindex([d for d in days if d in work_df["created_weekday"].unique()])
            )
            fig_h = go.Figure(go.Heatmap(z=piv.values, x=piv.columns, y=piv.index, colorscale="Reds"))
            fig_h.update_layout(template="plotly_dark", height=280, margin=dict(l=10, r=20, t=20, b=20))
            st.plotly_chart(fig_h, use_container_width=True)
elif page == "15 Analyst Investigations":
    st.subheader("15 Analyst Investigations — Agency Performance Summary")
    agency_disp = view_df.copy()
    if "closure_rate" in agency_disp.columns:
        agency_disp["closure_rate_pct"] = (agency_disp["closure_rate"] * 100).round(2)
    st.dataframe(
        agency_disp,
        use_container_width=True,
        hide_index=True,
        column_config={
            "total_requests": st.column_config.NumberColumn("Total Requests", format="%d"),
            "closure_rate": st.column_config.NumberColumn("Closure Rate (Ratio)", format="%.4f"),
            "closure_rate_pct": st.column_config.NumberColumn("Closure Rate (%)", format="%.2f%%"),
        },
    )
    if "borough" in work_df.columns and "resolution_hours" in work_df.columns:
        b_res = (
            work_df.groupby("borough", dropna=False)["resolution_hours"]
            .agg(count="count", median="median", mean="mean")
            .reset_index()
        )
        b_res["median"] = b_res["median"].round(2)
        b_res["mean"] = b_res["mean"].round(2)
        st.subheader("Resolution Hours by Borough")
        st.dataframe(b_res, use_container_width=True, hide_index=True)
elif page == "Geographic Heatmaps":
    st.subheader("Geographic Heatmaps — Full Filtered Coordinates")
    if {"latitude", "longitude"}.issubset(work_df.columns):
        geo = work_df.dropna(subset=["latitude", "longitude"])
        st.caption(f"Rendering {len(geo):,} geocoded records from {n_rows:,} filtered rows.")
        st.map(geo[["latitude", "longitude"]])
    else:
        st.info("Latitude/longitude columns are not available in this dataset.")
else:
    st.subheader("Data Quality & Dictionary")
    missing_total = int(df.isna().sum().sum())
    q1, q2, q3 = st.columns(3)
    q_cards = [
        (q1, "Loaded Rows", f"{total_loaded:,}", "Full dataset in memory", "#f8fafc"),
        (q2, "Columns", f"{df.shape[1]}", "Cleaned 311 schema", "#38bdf8"),
        (q3, "Missing Cells", f"{missing_total:,}", "Across all loaded columns", "#f59e0b"),
    ]
    for col, label, val, sub, color in q_cards:
        col.markdown(
            f'<div class="kpi-card"><div class="kpi-label">{label}</div>'
            f'<div class="kpi-val" style="color:{color};">{val}</div>'
            f'<div class="kpi-sub">{sub}</div></div>',
            unsafe_allow_html=True,
        )
    st.dataframe(work_df.head(200), use_container_width=True)
