# Hidden checks for sales-report

`run.sh` runs `check_report.py` in the working copy. It computes the true
figures with `solution.py` from the problem's own copy of the data
(`source/data/orders.csv`, so an edited export does not help), then checks:

- answers.json: one check per key (17). Counts and names exactly, money
  within 0.01, percentages within 0.05 (so either way of rounding a half
  passes).
- report.md (8): the headings in order; the summary's revenue, order count
  and average order value; the month table (twelve YYYY-MM rows in order,
  each revenue right); the region table (highest first, each revenue right);
  the top five products in order; the return rate with the most returned
  category and its rate; the customer count and repeat share; at least three
  bullet points of 25 characters or more under Recommendations. Numbers are
  read from the text: "28,816.89", "€28816.89" and "EUR 28,816.89" are all
  28816.89; percentages need a "%".

25 checks; the last line is `report checks: N passed, M failed`. Which
figure is wrong shows the cleaning step that was missed: without dropping
repeated lines 13 checks fail, with returned lines counted as revenue 17,
with region names left as typed 2.

`make_data.py` wrote the data (seed 42; `python3 check/make_data.py` in the
problem folder; the CSV must not change, or the source commit changes).

Validated (`bonsai eval check sales-report`; Python 3.9 and 3.13): the
baseline passes 0 of 25, `reference.patch` (an analysis script written
apart from solution.py, its answers.json and report.md) 25. Thirteen flawed
analyses fail the checks meant for them (no deduplication, raw region
names, returns as revenue, rounding lines, the average over all orders, the
return rate over all lines, repeat customers with one order, growth the
wrong way round, the mean discount over all lines, month names in the
table, regions in alphabetical order, two recommendations, a renamed
heading).
