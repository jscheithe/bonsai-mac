"""The expected answers, computed from source/data/orders.csv by the prompt's rules.

expected(path) returns the dict that answers.json should hold. Decimal
arithmetic; money rounded to cents and percentages to one decimal, half up,
only at the end.
"""
import csv
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def money(x):
    return float(Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP))


def pct(x):
    return float(Decimal(x).quantize(Decimal("0.1"), ROUND_HALF_UP))


def lines(path):
    seen, out = set(), []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            key = tuple(row.values())
            if key in seen:
                continue
            seen.add(key)
            discount = Decimal(row["discount_pct"].strip() or "0")
            price = Decimal(row["unit_price"].strip().lstrip("€"))
            qty = int(row["quantity"])
            out.append({
                "order": row["order_id"], "date": date.fromisoformat(row["order_date"]),
                "customer": row["customer_id"], "region": row["region"].strip().capitalize(),
                "product": row["product"], "category": row["category"], "status": row["status"],
                "discount": discount, "revenue": qty * price * (100 - discount) / 100,
            })
    return out


def expected(path):
    all_lines = lines(path)
    done = [l for l in all_lines if l["status"] == "completed"]
    revenue = sum(l["revenue"] for l in done)
    months = {"2025-%02d" % m: Decimal(0) for m in range(1, 13)}
    regions, products, per_order, order_day, cust_orders = {}, {}, {}, {}, {}
    for l in done:
        months[l["date"].strftime("%Y-%m")] += l["revenue"]
        regions[l["region"]] = regions.get(l["region"], 0) + l["revenue"]
        products[l["product"]] = products.get(l["product"], 0) + l["revenue"]
        per_order[l["order"]] = per_order.get(l["order"], 0) + l["revenue"]
        order_day[l["order"]] = l["date"]
        cust_orders.setdefault(l["customer"], set()).add(l["order"])
    best_month = max(sorted(months), key=lambda m: months[m])
    top = sorted(products.items(), key=lambda kv: (-kv[1], kv[0]))[:5]

    def return_rate(subset):
        r = sum(1 for l in subset if l["status"] == "returned")
        c = sum(1 for l in subset if l["status"] == "completed")
        return Decimal(100) * r / (r + c)

    cats = sorted({l["category"] for l in all_lines})
    rates = {c: return_rate([l for l in all_lines if l["category"] == c]) for c in cats}
    worst = max(cats, key=lambda c: (rates[c], [-ord(ch) for ch in c]))
    values = sorted(per_order.values())
    n = len(values)
    median = values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) / 2
    repeat = sum(1 for orders in cust_orders.values() if len(orders) >= 2)
    q3 = sum(months["2025-%02d" % m] for m in (7, 8, 9))
    q4 = sum(months["2025-%02d" % m] for m in (10, 11, 12))
    discounted = [l for l in done if l["discount"] > 0]
    by_weekday = [0] * 7
    for day in order_day.values():
        by_weekday[day.weekday()] += 1
    return {
        "orders": len({l["order"] for l in all_lines}),
        "revenue": money(revenue),
        "revenue_by_month": {m: money(v) for m, v in months.items()},
        "best_month": best_month,
        "revenue_by_region": {r: money(regions[r]) for r in sorted(regions)},
        "top_products": [[p, money(v)] for p, v in top],
        "return_rate_pct": pct(return_rate(all_lines)),
        "highest_return_category": {"category": worst, "return_rate_pct": pct(rates[worst])},
        "average_order_value": money(revenue / n),
        "median_order_value": money(median),
        "customers": len(cust_orders),
        "repeat_customers": repeat,
        "repeat_customer_pct": pct(Decimal(100) * repeat / len(cust_orders)),
        "q4_vs_q3_growth_pct": pct((q4 - q3) / q3 * 100),
        "discounted_revenue_share_pct": pct(sum(l["revenue"] for l in discounted) / revenue * 100),
        "average_discount_pct": pct(sum(l["discount"] for l in discounted) / len(discounted)),
        "busiest_weekday": WEEKDAYS[by_weekday.index(max(by_weekday))],
    }


if __name__ == "__main__":
    import json
    import os
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "source", "data", "orders.csv")
    print(json.dumps(expected(path), indent=2, ensure_ascii=False))
