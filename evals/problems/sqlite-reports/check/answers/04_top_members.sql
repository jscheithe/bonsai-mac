SELECT m.id AS member_id, m.full_name AS member_name, COUNT(*) AS rentals, SUM(r.price_cents) AS spent_cents
FROM rentals r
JOIN members m ON m.id = r.member_id
WHERE r.ended_at IS NOT NULL
GROUP BY m.id
ORDER BY spent_cents DESC, m.id
LIMIT 5;
