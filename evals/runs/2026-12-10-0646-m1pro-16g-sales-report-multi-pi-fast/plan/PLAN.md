# Plan

Goal:
Work in this repository: last year's sales export of a small online shop,
data/orders.csv, described in README.md (read its list of known problems with
the export). The owner wants a sales report for 2025. Deliver two files in
the repository root: answers.json with the figures below, and report.md, the
report itself. Any scripts you write for the analysis go in analysis/. Don't
change the data.

Rules for every figure:
- Clean the data as README.md says: identical lines count once, region names
  are trimmed and capitalised (East, North, South, West), a leading "€" is
  not part of the price, a blank discount is 0.
- A line's revenue is quantity * unit_price * (100 - discount_pct) / 100.
  Revenue means the revenue of completed lines only; returned and cancelled
  lines bring none. Don't round lines: round only the final figure.
- Money: euros rounded to cents (a number like 1234.57). Percentages: rounded
  to one decimal (a number like 12.3, not a string, no % sign). Round half up.
- An order "with revenue" is an order with at least one completed line.

answers.json is one JSON object with exactly these keys:
  orders                      number of distinct order_ids, any status
  revenue                     total revenue
  revenue_by_month            object: "2025-01" ... "2025-12" (all twelve) to
                              the revenue of lines ordered in that month
  best_month                  the "YYYY-MM" with the highest revenue
  revenue_by_region           object: region to revenue, for the four regions
  top_products                the five products with the highest revenue, as
                              [[product, revenue], ...], highest first
  return_rate_pct             returned lines / (completed + returned lines) * 100
  highest_return_category     {"category": ..., "return_rate_pct": ...}: the
                              category with the highest return rate (same formula)
  average_order_value         revenue / number of orders with revenue
  median_order_value          the median of the orders with revenue, each
                              order's value being the revenue of its lines (with
                              an even count, the mean of the middle two)
  customers                   customers with at least one order with revenue
  repeat_customers            of those, customers with two or more orders with revenue
  repeat_customer_pct         repeat_customers / customers * 100
  q4_vs_q3_growth_pct         (revenue of Oct-Dec - revenue of Jul-Sep) / revenue
                              of Jul-Sep * 100
  discounted_revenue_share_pct  revenue of lines with a discount above 0 /
                              revenue * 100
  average_discount_pct        the mean discount_pct of completed lines with a
                              discount above 0
  busiest_weekday             the weekday ("Monday" ... "Sunday") on which the
                              most orders with revenue were placed

report.md is for the owner, in Markdown, and has these headings, in this
order: "# Sales report 2025", then "## Summary", "## Revenue by month",
"## Regions", "## Products", "## Returns", "## Customers",
"## Recommendations". Its figures must be the true ones (the same as in
answers.json), written as plain numbers with a decimal point (thousands
separators "," and a "€" or "EUR" are fine; percentages with a "%"):
- Summary: total revenue, the number of orders and the average order value.
- Revenue by month: a Markdown table with columns Month and Revenue, one row
  per month, 2025-01 to 2025-12 in that order, months written as YYYY-MM.
- Regions: a Markdown table with columns Region and Revenue, highest first.
- Products: the top five products, highest first.
- Returns: the return rate, and the category that is returned most with its
  rate.
- Customers: the number of customers and the share of repeat customers.
- Recommendations: at least three bullet points, each a full sentence, based
  on the figures.

Status: done
Next: (none)

## Acceptance criteria
- `answers.json` in the repo root: one JSON object with exactly the 17 keys from the goal, money rounded to cents and percentages to one decimal, round half up, numbers not strings.
- `report.md` in the repo root: headings in the exact order "# Sales report 2025", "## Summary", "## Revenue by month", "## Regions", "## Products", "## Returns", "## Customers", "## Recommendations"; monthly table 2025-01..2025-12 with Month/Revenue columns; regions table highest first; top five products highest first; return rate + highest-return category; customer count + repeat share; at least three bullet recommendations as full sentences.
- All figures in report.md equal the figures in answers.json.
- Data untouched: `data/orders.csv` unchanged; analysis scripts only in `analysis/`.
- Cleaning per README: identical lines counted once, region trimmed and capitalised (East/North/South/West), leading "€" stripped from unit_price, blank discount = 0; revenue only for completed lines; line revenue = quantity * unit_price * (100 - discount_pct) / 100, no per-line rounding.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - load and clean the export (analysis/analyze.py) [verify: python3 analysis/analyze.py clean]
- [x] T2 - revenue aggregates: total, by month, by region, top products [verify: python3 analysis/analyze.py revenue]
- [x] T3 - order-level metrics: order count, AOV, median, busiest weekday [verify: python3 analysis/analyze.py orders]
- [x] T4 - returns and discount metrics [verify: python3 analysis/analyze.py returns]
- [x] T5 - write answers.json with all 17 keys (round half up) [verify: python3 analysis/analyze.py answers && python3 -m json.tool answers.json]
- [x] T6 - write report.md and run full final check on both deliverables [verify: python3 analysis/analyze.py report && grep -n '^##' report.md && python3 -m json.tool answers.json]

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
