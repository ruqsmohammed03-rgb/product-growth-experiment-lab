WITH cohorts AS (
    SELECT
        id AS user_id,
        date(signup_date, '-' || strftime('%w', signup_date) || ' days') AS cohort_week,
        signup_date
    FROM users
),
weekly_engagement AS (
    SELECT DISTINCT
        c.user_id,
        c.cohort_week,
        CAST((julianday(DATE(e.event_timestamp)) - julianday(c.signup_date)) / 7 AS INTEGER) AS week_number
    FROM cohorts c
    JOIN events e ON e.user_id = c.user_id
    WHERE e.event_name = 'engaged'
)
SELECT
    cohort_week,
    COUNT(DISTINCT user_id) AS cohort_size,
    ROUND(
        SUM(CASE WHEN week_number = 1 THEN 1 ELSE 0 END) * 1.0
        / COUNT(DISTINCT user_id),
        4
    ) AS week_1,
    ROUND(
        SUM(CASE WHEN week_number = 4 THEN 1 ELSE 0 END) * 1.0
        / COUNT(DISTINCT user_id),
        4
    ) AS week_4
FROM (
    SELECT c.cohort_week, c.user_id, w.week_number
    FROM cohorts c
    LEFT JOIN weekly_engagement w
      ON w.user_id = c.user_id
     AND w.cohort_week = c.cohort_week
)
GROUP BY cohort_week
ORDER BY cohort_week;
