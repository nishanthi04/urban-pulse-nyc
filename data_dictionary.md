# Urban Pulse NYC 311 — Data Dictionary
| Column / Field | Type (Expected) | Source / Role | Description & Notes |
| :--- | :--- | :--- | :--- |
| `unique_key` | BIGINT / INT | `service_requests` | Unique NYC 311 service request identifier |
| `agency` | VARCHAR | `service_requests` | Assigned NYC agency (e.g., NYPD, HPD, DSNY, DOT, DEP) |
| `complaint_type` | VARCHAR | `service_requests` | Primary 311 complaint category (e.g., Heat/Hot Water, Illegal Parking) |
| `borough` | VARCHAR | `service_requests` | NYC borough (BRONX, BROOKLYN, MANHATTAN, QUEENS, STATEN ISLAND, Unspecified) |
| `status` | VARCHAR | `service_requests` | Current ticket lifecycle status |
| `is_closed` | TINYINT / BOOL | Derived | Binary closure flag (1 = closed, 0 = open/other) |
| `resolution_hours` | DECIMAL / FLOAT | Derived | Hours from creation to resolution (NULL when unresolved) |
| `created_date` | DATETIME / DATE | `service_requests` | Request creation timestamp/date |
## View: `vw_agency_performance`
- `agency`: Agency code (`GROUP BY agency`)
- `total_requests`: Total rows for the agency (`COUNT(*)`)
- `closed_requests`: Closed ticket count (`SUM(is_closed)`)
- `closure_pct`: Closure rate percentage (`ROUND(AVG(is_closed) * 100, 2)`)
- `avg_resolution_hours`: Mean resolution time (`ROUND(AVG(resolution_hours), 2)`)
- `above_iqr_fence`: Count of requests exceeding the 54.96-hour IQR upper fence
