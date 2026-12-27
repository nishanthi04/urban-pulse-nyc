# Urban Pulse NYC 311 — Final Summary Report
## Executive Overview
Urban Pulse integrates NYC 311 service request data into MySQL (`urban_pulse_db`) and exposes an interactive Streamlit (1.69.0) dashboard at `http://localhost:8501`. Across 100,000 requests, overall closure is 69.21%, with a sharp gap between median (2.79 hrs) and mean (19.08 hrs) resolution times—confirming heavy right-skew driven by 9,528 outliers above 54.96 hours.
## Key Agency Findings (`vw_agency_performance`)
- **Volume Leaders:** NYPD (42,146 requests, 98.84% closure, 2.63 avg hrs, 0 outliers) and HPD (30,352 requests, 36.99% closure, 71.6 avg hrs, 7,334 outliers) dominate total demand and backlog risk.
- **Operational Takeaway:** Prioritize SLA monitoring and escalation workflows on long-tail housing/inspection agencies (HPD, TLC, DOHMH) rather than relying solely on average resolution hours.
