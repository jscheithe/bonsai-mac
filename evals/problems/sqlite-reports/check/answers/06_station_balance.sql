SELECT s.name AS station,
       (SELECT COUNT(*) FROM rentals r WHERE r.start_station_id = s.id) AS departures,
       (SELECT COUNT(*) FROM rentals r WHERE r.end_station_id = s.id AND r.ended_at IS NOT NULL) AS arrivals,
       (SELECT COUNT(*) FROM rentals r WHERE r.end_station_id = s.id AND r.ended_at IS NOT NULL)
         - (SELECT COUNT(*) FROM rentals r WHERE r.start_station_id = s.id) AS net
FROM stations s
ORDER BY net, station;
