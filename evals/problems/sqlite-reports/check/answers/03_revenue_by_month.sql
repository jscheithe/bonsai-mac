WITH RECURSIVE
  finished AS (
    SELECT strftime('%Y-%m', ended_at) AS month, price_cents FROM rentals WHERE ended_at IS NOT NULL
  ),
  months(month) AS (
    SELECT MIN(month) FROM finished
    UNION ALL
    SELECT strftime('%Y-%m', date(month || '-01', '+1 month')) FROM months
    WHERE month < (SELECT MAX(month) FROM finished)
  )
SELECT months.month, COUNT(finished.month) AS rentals, COALESCE(SUM(finished.price_cents), 0) AS revenue_cents
FROM months
LEFT JOIN finished ON finished.month = months.month
GROUP BY months.month
ORDER BY months.month;
