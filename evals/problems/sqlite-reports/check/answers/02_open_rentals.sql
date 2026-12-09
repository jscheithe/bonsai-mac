SELECT r.id AS rental_id, m.full_name AS member_name, r.bike_id, s.name AS start_station, r.started_at
FROM rentals r
JOIN members m ON m.id = r.member_id
JOIN stations s ON s.id = r.start_station_id
WHERE r.ended_at IS NULL
ORDER BY r.started_at, r.id;
