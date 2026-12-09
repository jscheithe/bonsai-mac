SELECT a.name AS from_station, b.name AS to_station, COUNT(*) AS trips,
       CAST(round(AVG(r.price_cents)) AS INTEGER) AS avg_price_cents
FROM rentals r
JOIN stations a ON a.id = r.start_station_id
JOIN stations b ON b.id = r.end_station_id
WHERE r.ended_at IS NOT NULL AND r.start_station_id <> r.end_station_id
GROUP BY r.start_station_id, r.end_station_id
HAVING COUNT(*) >= 3
ORDER BY trips DESC, from_station, to_station;
