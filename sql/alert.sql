-- Weekly alert on active visitors: a complete week raises the alert when its visitors are
-- more than 15 percent above (or below) the average of the four complete weeks before it.
CREATE OR REPLACE TABLE weekly_alert AS
WITH complete_weeks AS (
    SELECT week, active_visitors, orders, session_conversion
    FROM weekly_metrics
    WHERE complete
),
with_baseline AS (
    SELECT *,
           AVG(active_visitors) OVER (ORDER BY week ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) AS baseline_visitors,
           COUNT(*)             OVER (ORDER BY week ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) AS baseline_weeks
    FROM complete_weeks
)
SELECT week,
       active_visitors,
       baseline_visitors,
       active_visitors / baseline_visitors - 1                       AS change_from_baseline,
       (baseline_weeks = 4
        AND ABS(active_visitors / baseline_visitors - 1) > 0.15)     AS alert,
       orders,
       session_conversion
FROM with_baseline
ORDER BY week;
