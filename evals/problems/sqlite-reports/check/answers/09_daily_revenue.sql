WITH days AS (
  SELECT date(ended_at) AS day, SUM(price_cents) AS revenue_cents
  FROM rentals
  WHERE ended_at IS NOT NULL
  GROUP BY day
)
SELECT day, revenue_cents, SUM(revenue_cents) OVER (ORDER BY day) AS running_cents
FROM days
ORDER BY day;
