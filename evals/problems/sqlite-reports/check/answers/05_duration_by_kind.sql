WITH finished AS (
  SELECT b.kind, (strftime('%s', r.ended_at) - strftime('%s', r.started_at)) / 60 AS minutes
  FROM rentals r JOIN bikes b ON b.id = r.bike_id
  WHERE r.ended_at IS NOT NULL
)
SELECT k.kind, COUNT(f.minutes) AS rentals, round(AVG(f.minutes), 1) AS avg_minutes
FROM (SELECT DISTINCT kind FROM bikes) k
LEFT JOIN finished f ON f.kind = k.kind
GROUP BY k.kind
ORDER BY k.kind;
