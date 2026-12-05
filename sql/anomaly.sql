-- Root cause of the July peak in weekly active visitors.
-- Compares the peak weeks with the weeks before, per week, along one dimension at a time.
-- Parameters: $base_start, $base_end, $peak_start, $peak_end (dates, inclusive).
CREATE OR REPLACE TABLE anomaly_sessions AS
WITH first_seen AS (
    SELECT visitor_id, MIN(started_at) AS first_session FROM sessions GROUP BY 1
),
first_item AS (
    SELECT visitor_id, session_no, item_id
    FROM session_events
    WHERE event = 'view'
    QUALIFY ROW_NUMBER() OVER (PARTITION BY visitor_id, session_no ORDER BY ts, item_id) = 1
)
SELECT s.visitor_id,
       s.session_no,
       s.started_at,
       s.started_at::DATE                                        AS day,
       CASE WHEN s.started_at::DATE BETWEEN $base_start::DATE AND $base_end::DATE THEN 'before'
            WHEN s.started_at::DATE BETWEEN $peak_start::DATE AND $peak_end::DATE THEN 'peak' END AS period,
       CASE WHEN date_trunc('week', f.first_session) = date_trunc('week', s.started_at)
            THEN 'new this week' ELSE 'seen in an earlier week' END AS visitor_type,
       CASE WHEN isodow(s.started_at) >= 6 THEN 'weekend' ELSE 'weekday' END AS day_type,
       hour(s.started_at)                                        AS hour_utc,
       (s.views = 1 AND s.carts = 0 AND s.orders = 0)            AS one_view_only,
       s.carts > 0                                               AS has_cart,
       s.orders > 0                                              AS has_order,
       s.orders,
       i.item_id                                                 AS first_item
FROM sessions s
JOIN first_seen f USING (visitor_id)
LEFT JOIN first_item i USING (visitor_id, session_no)
WHERE s.started_at::DATE BETWEEN $base_start::DATE AND $peak_end::DATE;

-- Weeks in each period, to put both on a per-week footing.
CREATE OR REPLACE TABLE anomaly_weeks AS
SELECT period, COUNT(DISTINCT date_trunc('week', day)) AS weeks
FROM anomaly_sessions WHERE period IS NOT NULL GROUP BY 1;

-- Visitors, sessions and orders per week by visitor type.
CREATE OR REPLACE TABLE anomaly_by_visitor_type AS
WITH weekly AS (
    SELECT period, visitor_type, date_trunc('week', day) AS week,
           COUNT(DISTINCT visitor_id)        AS visitors,
           COUNT(*)                          AS sessions,
           SUM(orders)                       AS orders,
           AVG(one_view_only::INT)           AS one_view_share,
           AVG(has_order::INT)               AS session_conversion
    FROM anomaly_sessions WHERE period IS NOT NULL
    GROUP BY 1, 2, 3
)
SELECT period, visitor_type,
       AVG(visitors) AS visitors_per_week, AVG(sessions) AS sessions_per_week, AVG(orders) AS orders_per_week,
       AVG(one_view_share) AS one_view_share, AVG(session_conversion) AS session_conversion
FROM weekly GROUP BY 1, 2 ORDER BY 2, 1;

-- Sessions per day by day type.
CREATE OR REPLACE TABLE anomaly_by_day_type AS
WITH daily AS (
    SELECT period, day_type, day, COUNT(*) AS sessions, COUNT(DISTINCT visitor_id) AS visitors
    FROM anomaly_sessions WHERE period IS NOT NULL GROUP BY 1, 2, 3
)
SELECT period, day_type, AVG(sessions) AS sessions_per_day, AVG(visitors) AS visitors_per_day
FROM daily GROUP BY 1, 2 ORDER BY 2, 1;

-- Sessions per week by hour of the day (UTC).
CREATE OR REPLACE TABLE anomaly_by_hour AS
SELECT a.hour_utc,
       COUNT(*) FILTER (WHERE a.period = 'before') * 1.0 / (SELECT weeks FROM anomaly_weeks WHERE period = 'before') AS before_per_week,
       COUNT(*) FILTER (WHERE a.period = 'peak')   * 1.0 / (SELECT weeks FROM anomaly_weeks WHERE period = 'peak')   AS peak_per_week
FROM anomaly_sessions a WHERE a.period IS NOT NULL
GROUP BY 1 ORDER BY 1;

-- Does a small set of products explain the extra sessions? Sessions per week by the first
-- product viewed, ranked by the gain from before to peak.
CREATE OR REPLACE TABLE anomaly_by_item AS
WITH per_item AS (
    SELECT first_item,
           COUNT(*) FILTER (WHERE period = 'before') * 1.0 / (SELECT weeks FROM anomaly_weeks WHERE period = 'before') AS before_per_week,
           COUNT(*) FILTER (WHERE period = 'peak')   * 1.0 / (SELECT weeks FROM anomaly_weeks WHERE period = 'peak')   AS peak_per_week
    FROM anomaly_sessions WHERE period IS NOT NULL AND first_item IS NOT NULL
    GROUP BY 1
)
SELECT first_item, before_per_week, peak_per_week, peak_per_week - before_per_week AS gain,
       ROW_NUMBER() OVER (ORDER BY peak_per_week - before_per_week DESC) AS gain_rank
FROM per_item;

-- Daily active visitors, for the chart.
CREATE OR REPLACE TABLE anomaly_daily AS
SELECT day, day_type, COUNT(DISTINCT visitor_id) AS visitors, COUNT(*) AS sessions
FROM anomaly_sessions GROUP BY 1, 2 ORDER BY 1;
