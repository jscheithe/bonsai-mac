SELECT m.id AS member_id, m.full_name AS member_name, m.plan, m.joined_on
FROM members m
WHERE NOT EXISTS (SELECT 1 FROM rentals r WHERE r.member_id = m.id)
ORDER BY m.joined_on, m.id;
