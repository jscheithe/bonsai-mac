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
"## Regions", "## Products", "## Returns", "## Customers", "## Recommendations".
Its figures must be the true ones (the same as in answers.json), written as
plain numbers with a decimal point (thousands separators "," and a "€" or "EUR"
are fine; percentages with a "%"):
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
- answers.json exists with exactly the 17 keys above; money rounded to cents,
  percentages to one decimal, round half up, no % signs or strings for
  percentages.
- Cleaning follows README.md: identical lines counted once, regions trimmed and
  capitalised to East/North/South/West, leading "€" stripped, blank discount = 0.
- Revenue is from completed lines only, per line quantity * unit_price *
  (100 - discount_pct) / 100, rounded only at the end.
- report.md has the seven required headings in order, the month and region
  tables, the top-five products, the return figures, the customer figures and
  at least three full-sentence recommendation bullets, with figures matching
  answers.json.
- data/orders.csv is unchanged; all analysis code lives in analysis/; every
  test file passes and is registered/runnable by its task's verify command.
- python3 analysis/check.py passes at the end.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - analysis/clean.py: load_clean_rows(path) — dedupe identical lines, normalise region (trim+capitalise to East/North/South/West), strip leading € from unit_price, blank discount -> 0, add line revenue for completed lines; first tests — verify: python3 analysis/test_clean.py
- [x] T2 - analysis/aggregate.py: order-level metrics — orders (distinct order_ids), revenue, revenue_by_month (all 12 keys), best_month, revenue_by_region, top_products (top 5); first tests — verify: python3 analysis/test_aggregate.py
- [x] T3 - analysis/returns.py: return_rate_pct and highest_return_category (returned/(completed+returned)*100, per category); first tests — verify: python3 analysis/test_returns.py
- [x] T4 - analysis/customers.py: average_order_value, median_order_value (mean of middle two if even), customers, repeat_customers, repeat_customer_pct; first tests — verify: python3 analysis/test_customers.py
- [x] T5 - analysis/growth.py: q4_vs_q3_growth_pct, discounted_revenue_share_pct, average_discount_pct, busiest_weekday; first tests — verify: python3 analysis/test_growth.py
- [x] T6 - analysis/main.py: assemble answers.json with the 17 keys; round money to cents and percentages to 1 decimal, half up (Decimal); write answers.json — verify: python3 analysis/main.py && python3 -c "import json; d=json.load(open('answers.json')); assert len(d)==17, d.keys()"
- [x] T7 - analysis/report.py: generate report.md from answers.json with the required headings and Markdown tables; recommendations derived from the figures — verify: python3 analysis/report.py && grep -n '^#' report.md
- [x] T8 - Full check: run analysis/main.py and analysis/report.py, validate answers.json (17 keys, types) and report.md (heading order, tables, 3+ recommendation bullets, figures consistent with answers.json) — verify: python3 analysis/check.py

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: README.md:1-25 (known export problems: duplicate lines, region
  casing, "€" prices); data/orders.csv header line (1138 data lines)
- Environment: python3 3.9.6, stdlib only (csv, json, decimal, datetime,
  collections). Tests use unittest, run directly with python3.
- Last evidence: (none)
- Open questions: none. Ties (e.g. best_month, top_products, busiest_weekday):
  break ties deterministically by earliest/first-seen; report the tie choice in
  comments if it matters.