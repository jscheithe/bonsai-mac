WITH flagged AS (
  SELECT strftime('%Y-%m', m.joined_on) AS cohort,
         EXISTS (SELECT 1 FROM rentals r WHERE r.member_id = m.id
                 AND r.started_at < date(m.joined_on, '+30 days')) AS active
  FROM members m
)
SELECT cohort, COUNT(*) AS members, SUM(active) AS active,
       round(100.0 * SUM(active) / COUNT(*), 1) AS active_pct
FROM flagged
GROUP BY cohort
ORDER BY cohort;
