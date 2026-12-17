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
- T0: plan written to state.json and PLAN.md, T0 marked done.
- T1: `python3 analysis/test_clean.py` passes: load() dedupes identical lines,
  normalises regions to East/North/South/West, strips leading € from prices,
  treats blank discount as 0.
- T2: `python3 analysis/test_metrics.py` passes: completed-line revenue
  computed without per-line rounding; revenue_by_month has all 12 months;
  best_month, revenue_by_region (4 regions), top_products (5, descending),
  return_rate_pct and highest_return_category correct on synthetic data.
- T3: `python3 analysis/test_metrics2.py` passes: order-value and customer
  metrics (including median with even count, q4_vs_q3_growth_pct,
  discounted_revenue_share_pct, average_discount_pct, busiest_weekday)
  correct on synthetic data.
- T4: `python3 analysis/main.py && python3 analysis/check_answers.py` passes:
  answers.json exists with exactly the 17 keys, money rounded to cents,
  percentages to one decimal (round half up), revenue cross-check recomputed.
- T5: `python3 analysis/report.py && python3 analysis/check_report.py` passes:
  report.md has the 8 headings in exact order, monthly table 2025-01..2025-12,
  regions highest first, top-5 products, returns, customers, >=3 full-sentence
  recommendation bullets, all figures matching answers.json.
- T6: full pipeline rerun: all tests green, answers.json and report.md agree,
  data/ untouched (git status clean for data/).

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Cleaning module: analysis/clean.py loads orders.csv, dedupes identical lines, normalises regions (trim + capitalise to East/North/South/West), strips leading € from unit_price, blank discount -> 0; first tests in analysis/test_clean.py
- [x] T2 - Revenue metrics in analysis/metrics.py: completed-line revenue, revenue_by_month (12 months), best_month, revenue_by_region (4 regions), top_products (top 5), return_rate_pct, highest_return_category; first tests in analysis/test_metrics.py
- [x] T3 - Order and customer metrics in analysis/metrics.py: average_order_value, median_order_value, customers, repeat_customers, repeat_customer_pct, q4_vs_q3_growth_pct, discounted_revenue_share_pct, average_discount_pct, busiest_weekday; first tests in analysis/test_metrics2.py
- [x] T4 - answers.json: analysis/main.py runs clean + metrics, rounds only final figures (money to cents, percentages to one decimal, round half up via Decimal), writes answers.json with exactly the 17 keys; schema check in analysis/check_answers.py
- [x] T5 - report.md: analysis/report.py writes the report from answers.json (headings in exact order, monthly table, regions table highest first, top-5 products, returns, customers, >=3 recommendation bullets); format check in analysis/check_report.py
- [x] T6 - Final check: rerun whole pipeline, verify answers.json and report.md figures agree, verify all headings in order, verify data/ untouched, all tests green

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
