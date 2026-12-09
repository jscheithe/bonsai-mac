"""Hidden checks of answers.json and report.md against solution.expected().

The expected figures come from the problem's own copy of the data. Money must
be within 0.01, percentages within 0.05 (rounding), counts and names exact.
17 checks of answers.json (one per key) and 8 of report.md; the last line is
"report checks: N passed, M failed". Run in the working copy.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from solution import expected  # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "source", "data", "orders.csv")
HEADINGS = ["# Sales report 2025", "## Summary", "## Revenue by month", "## Regions", "## Products",
            "## Returns", "## Customers", "## Recommendations"]
NUMBER = re.compile(r"(?<![\w.])-?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w])|(?<![\w.,])-?\d+(?:\.\d+)?(?![\w])")


def close(a, b, tol):
    return isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) <= tol + 1e-9


def same_money(a, b):
    return close(a, b, 0.01)


def same_pct(a, b):
    return close(a, b, 0.05)


def check_answers(got, want):
    """key -> problem or None."""
    out = {}

    def put(key, ok, detail=""):
        out[key] = None if ok else "%s is %s, expected %s%s" % (key, json.dumps(got.get(key))[:200],
                                                                  json.dumps(want[key])[:200], detail)

    put("orders", got.get("orders") == want["orders"])
    put("revenue", same_money(got.get("revenue"), want["revenue"]))
    months = got.get("revenue_by_month")
    put("revenue_by_month", isinstance(months, dict) and sorted(months) == sorted(want["revenue_by_month"])
        and all(same_money(months[m], v) for m, v in want["revenue_by_month"].items()))
    put("best_month", got.get("best_month") == want["best_month"])
    regions = got.get("revenue_by_region")
    put("revenue_by_region", isinstance(regions, dict) and sorted(regions) == sorted(want["revenue_by_region"])
        and all(same_money(regions[r], v) for r, v in want["revenue_by_region"].items()))
    top = got.get("top_products")
    put("top_products", isinstance(top, list) and len(top) == 5
        and all(isinstance(t, list) and len(t) == 2 and t[0] == w[0] and same_money(t[1], w[1])
                for t, w in zip(top, want["top_products"])))
    put("return_rate_pct", same_pct(got.get("return_rate_pct"), want["return_rate_pct"]))
    worst = got.get("highest_return_category")
    put("highest_return_category", isinstance(worst, dict)
        and worst.get("category") == want["highest_return_category"]["category"]
        and same_pct(worst.get("return_rate_pct"), want["highest_return_category"]["return_rate_pct"]))
    put("average_order_value", same_money(got.get("average_order_value"), want["average_order_value"]))
    put("median_order_value", same_money(got.get("median_order_value"), want["median_order_value"]))
    put("customers", got.get("customers") == want["customers"])
    put("repeat_customers", got.get("repeat_customers") == want["repeat_customers"])
    put("repeat_customer_pct", same_pct(got.get("repeat_customer_pct"), want["repeat_customer_pct"]))
    put("q4_vs_q3_growth_pct", same_pct(got.get("q4_vs_q3_growth_pct"), want["q4_vs_q3_growth_pct"]))
    put("discounted_revenue_share_pct", same_pct(got.get("discounted_revenue_share_pct"),
                                                 want["discounted_revenue_share_pct"]))
    put("average_discount_pct", same_pct(got.get("average_discount_pct"), want["average_discount_pct"]))
    put("busiest_weekday", got.get("busiest_weekday") == want["busiest_weekday"])
    return out


def sections(text):
    """heading -> body text, for the headings of HEADINGS found as whole lines."""
    out, current = {}, None
    for line in text.splitlines():
        if line.strip() in HEADINGS:
            current = line.strip()
            out[current] = ""
        elif current:
            out[current] += line + "\n"
    return out


def numbers(text):
    return [float(n.replace(",", "")) for n in NUMBER.findall(text)]


def percents(text):
    return [float(n) for n in re.findall(r"(-?\d+(?:\.\d+)?)\s?%", text)]


def has_money(text, value):
    return any(same_money(n, value) for n in numbers(text))


def has_pct(text, value):
    return any(same_pct(n, value) for n in percents(text))


def table(text):
    """The first Markdown table in text: (header cells, rows of cells), without the --- line."""
    rows = [l.strip() for l in text.splitlines() if l.strip().startswith("|")]
    cells = [[c.strip() for c in r.strip("|").split("|")] for r in rows]
    cells = [c for c in cells if not all(re.fullmatch(r":?-{3,}:?", x) for x in c if x)]
    return (cells[0], cells[1:]) if cells else ([], [])


def check_report(text, want):
    out = {}
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    found = [l for l in lines if l in HEADINGS]
    out["headings"] = None if lines and lines[0] == HEADINGS[0] and found == HEADINGS else \
        "headings found: %s" % found
    sec = sections(text)

    def body(name):
        return sec.get(name, "")

    summary = body("## Summary")
    out["summary"] = None if (has_money(summary, want["revenue"]) and want["orders"] in numbers(summary)
                              and has_money(summary, want["average_order_value"])) else \
        "Summary lacks revenue %s, orders %s or average order value %s" % (
            want["revenue"], want["orders"], want["average_order_value"])

    head, rows = table(body("## Revenue by month"))
    problem = None
    if not any("month" in h.lower() for h in head) or not any("revenue" in h.lower() for h in head):
        problem = "no Month/Revenue table"
    elif [r[0] for r in rows] != list(want["revenue_by_month"]):
        problem = "months are %s" % [r[0] for r in rows]
    else:
        for r in rows:
            if not any(has_money(c, want["revenue_by_month"][r[0]]) for c in r[1:]):
                problem = "%s revenue is %s, expected %s" % (r[0], r[1:], want["revenue_by_month"][r[0]])
                break
    out["month table"] = problem

    head, rows = table(body("## Regions"))
    order = sorted(want["revenue_by_region"], key=lambda r: -want["revenue_by_region"][r])
    if [r[0] for r in rows] != order:
        out["region table"] = "regions are %s, expected %s" % ([r[0] for r in rows], order)
    else:
        bad = [r[0] for r in rows if not any(has_money(c, want["revenue_by_region"][r[0]]) for c in r[1:])]
        out["region table"] = "wrong revenue for %s" % bad if bad else None

    products = body("## Products")
    names = [p for p, _ in want["top_products"]]
    positions = [products.find(p) for p in names]
    out["products"] = None if all(p >= 0 for p in positions) and positions == sorted(positions) else \
        "top products not all there, or not in order: %s" % names

    returns = body("## Returns")
    worst = want["highest_return_category"]
    out["returns"] = None if (has_pct(returns, want["return_rate_pct"]) and worst["category"] in returns
                              and has_pct(returns, worst["return_rate_pct"])) else \
        "Returns lacks %s%%, %s or %s%%" % (want["return_rate_pct"], worst["category"], worst["return_rate_pct"])

    customers = body("## Customers")
    out["customers"] = None if (want["customers"] in numbers(customers)
                                and has_pct(customers, want["repeat_customer_pct"])) else \
        "Customers lacks %s customers or %s%%" % (want["customers"], want["repeat_customer_pct"])

    bullets = [l for l in body("## Recommendations").splitlines()
               if re.match(r"\s*([-*+]|\d+[.)])\s+\S", l) and len(l.strip()) >= 25]
    out["recommendations"] = None if len(bullets) >= 3 else "%d recommendations" % len(bullets)
    return out


def main():
    want = expected(DATA)
    results = []
    try:
        with open("answers.json", encoding="utf-8") as fh:
            got = json.load(fh)
        if not isinstance(got, dict):
            raise ValueError("not a JSON object")
        results += [("answers " + k, p) for k, p in check_answers(got, want).items()]
    except (OSError, ValueError) as exc:
        results += [("answers " + k, "answers.json: %s" % exc) for k in want]
    try:
        with open("report.md", encoding="utf-8") as fh:
            text = fh.read()
        results += [("report " + k, p) for k, p in check_report(text, want).items()]
    except OSError as exc:
        results += [("report " + k, "report.md: %s" % exc) for k in
                    ("headings", "summary", "month table", "region table", "products", "returns",
                     "customers", "recommendations")]
    failed = [(n, p) for n, p in results if p]
    for name, problem in failed:
        print("FAIL %s: %s" % (name, problem))
    print("report checks: %d passed, %d failed" % (len(results) - len(failed), len(failed)))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
