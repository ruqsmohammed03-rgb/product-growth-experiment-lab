WITH variant_stats AS (
    SELECT
        e.variant,
        COUNT(*) AS users,
        SUM(
            EXISTS (
                SELECT 1
                FROM events ev
                WHERE ev.user_id = e.user_id
                  AND ev.event_name = 'purchased'
                  AND ev.event_timestamp >= e.assigned_at
            )
        ) AS conversions
    FROM experiments e
    WHERE e.experiment_name = 'checkout_redesign'
    GROUP BY e.variant
)
SELECT
    variant,
    users,
    conversions,
    ROUND(conversions * 1.0 / users, 4) AS conversion_rate
FROM variant_stats
ORDER BY variant;
