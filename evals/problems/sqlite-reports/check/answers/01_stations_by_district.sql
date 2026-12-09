SELECT district, COUNT(*) AS stations
FROM stations
GROUP BY district
ORDER BY stations DESC, district;
