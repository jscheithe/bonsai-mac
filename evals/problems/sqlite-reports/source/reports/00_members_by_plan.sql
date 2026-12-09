-- Members per plan.
SELECT plan, COUNT(*) AS members
FROM members
GROUP BY plan
ORDER BY plan;
