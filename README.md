# Urban Pulse — NYC 311 Intelligence Dashboard

**Live App:** [https://urban-pulse-nyc.streamlit.app/](https://urban-pulse-nyc.streamlit.app/)

An end-to-end analytics dashboard analyzing **100,000 NYC 311 service requests** to monitor agency workload, closure rates, resolution SLA bottlenecks (including the 72-hour threshold), and geographic demand patterns.

## Project Highlights
- **Full 100k Dataset:** Powered by `nyc_311_cleaned.csv.gz` (100,000 rows, 20 columns) loaded with `@st.cache_data` for fast interactive filtering.
- **4-Page Interactive Streamlit App:**
  1. **Executive Dashboard:** 5 KPI cards (Total Requests, Closure Rate, Open/Pending, Median Resolution Duration, Over 72-Hour Threshold), Top 10 Complaint Categories, Agency Workload, Monthly Demand Trend, and Hourly/Weekly Heatmap.
  2. **15 Analyst Investigations:** Agency performance summary with formatted closure rates and borough-level resolution hour statistics.
  3. **Geographic Heatmaps:** Uncapped map rendering of **98,638 geocoded records** across NYC.
  4. **Data Quality & Dictionary:** Dataset health KPIs, sample record preview, and full column dictionary with null percentages.
- **Dynamic Filters:** Default-empty multiselect filters for **Borough**, **Agency**, and **Complaint Category** that update all views simultaneously.

## Tech Stack & Architecture
- **Language & Data Processing:** Python 3.12, Pandas
- **Database Layer (Local):** MySQL (`urban_pulse_db`, `service_requests` table, `vw_agency_performance` view)
- **Visualization & App Framework:** Streamlit, Plotly
- **Deployment:** Streamlit Community Cloud

Pipeline: `NYC 311 Data → Data Cleaning (Pandas) → nyc_311_cleaned.csv.gz / MySQL → Streamlit Dashboard (app.py)`

## Documentation
- `data_dictionary.md` — Column definitions, data types, and business meanings
- `validation_log.md` — Data quality checks, missing value handling, and date/outlier flags
- `final_report.md` — Key analytical findings and operational recommendations

## Run Locally
    git clone https://github.com/nishanthi04/urban-pulse-nyc.git
    cd urban-pulse-nyc
    pip install -r requirements.txt
    streamlit run app.py
