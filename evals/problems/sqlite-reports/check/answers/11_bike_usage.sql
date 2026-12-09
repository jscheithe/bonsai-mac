SELECT b.id AS bike_id, b.kind,
       (SELECT COUNT(*) FROM rentals r WHERE r.bike_id = b.id) AS rentals,
       (SELECT COALESCE(SUM((strftime('%s', r.ended_at) - strftime('%s', r.started_at)) / 60), 0)
          FROM rentals r WHERE r.bike_id = b.id AND r.ended_at IS NOT NULL) AS minutes,
       (SELECT MAX(r.started_at) FROM rentals r WHERE r.bike_id = b.id) AS last_started_at,
       (SELECT COUNT(*) FROM repairs p WHERE p.bike_id = b.id) AS repairs,
       CASE WHEN EXISTS (SELECT 1 FROM repairs p WHERE p.bike_id = b.id AND p.fixed_at IS NULL)
            THEN 'yes' ELSE 'no' END AS open_repair
FROM bikes b
ORDER BY minutes DESC, bike_id;
