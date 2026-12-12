WITH signup AS (
    SELECT user_id, MIN(event_timestamp) AS signup_at
    FROM events
    WHERE event_name = 'signup'
    GROUP BY user_id
),
activated AS (
    SELECT s.user_id, MIN(e.event_timestamp) AS activated_at
    FROM signup s
    JOIN events e ON e.user_id = s.user_id
        AND e.event_name = 'activated'
        AND e.event_timestamp > s.signup_at
    GROUP BY s.user_id
),
engaged AS (
    SELECT a.user_id, MIN(e.event_timestamp) AS engaged_at
    FROM activated a
    JOIN events e ON e.user_id = a.user_id
        AND e.event_name = 'engaged'
        AND e.event_timestamp > a.activated_at
    GROUP BY a.user_id
),
purchased AS (
    SELECT g.user_id, MIN(e.event_timestamp) AS purchased_at
    FROM engaged g
    JOIN events e ON e.user_id = g.user_id
        AND e.event_name = 'purchased'
        AND e.event_timestamp > g.engaged_at
    GROUP BY g.user_id
)
SELECT
    (SELECT COUNT(*) FROM signup) AS signup_users,
    (SELECT COUNT(*) FROM activated) AS activated_users,
    (SELECT COUNT(*) FROM engaged) AS engaged_users,
    (SELECT COUNT(*) FROM purchased) AS purchased_users;
