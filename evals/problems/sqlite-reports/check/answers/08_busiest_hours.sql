WITH counts AS (
  SELECT CAST(strftime('%w', started_at) AS INTEGER) AS weekday,
         CAST(strftime('%H', started_at) AS INTEGER) AS hour,
         COUNT(*) AS rentals
  FROM rentals
  GROUP BY weekday, hour
),
ranked AS (
  SELECT weekday, hour, rentals,
         ROW_NUMBER() OVER (PARTITION BY weekday ORDER BY rentals DESC, hour) AS n
  FROM counts
)
SELECT weekday, hour, rentals FROM ranked WHERE n = 1 ORDER BY weekday;
