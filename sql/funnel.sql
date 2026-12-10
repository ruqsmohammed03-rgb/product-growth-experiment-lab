WITH signup AS (
    SELECT DISTINCT user_id
    FROM events
    WHERE event_name = 'signup'
),
activated AS (
    SELECT DISTINCT e.user_id
    FROM events e
    JOIN signup s ON s.user_id = e.user_id
    JOIN events first_signup ON first_signup.user_id = e.user_id
        AND first_signup.event_name = 'signup'
    WHERE e.event_name = 'activated'
      AND e.event_timestamp >= first_signup.event_timestamp
),
engaged AS (
    SELECT DISTINCT e.user_id
    FROM events e
    JOIN activated a ON a.user_id = e.user_id
    WHERE e.event_name = 'engaged'
),
purchased AS (
    SELECT DISTINCT e.user_id
    FROM events e
    JOIN engaged g ON g.user_id = e.user_id
    WHERE e.event_name = 'purchased'
)
SELECT
    (SELECT COUNT(*) FROM signup) AS signup_users,
    (SELECT COUNT(*) FROM activated) AS activated_users,
    (SELECT COUNT(*) FROM engaged) AS engaged_users,
    (SELECT COUNT(*) FROM purchased) AS purchased_users;
