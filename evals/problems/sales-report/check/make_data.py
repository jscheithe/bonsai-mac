"""Write source/data/orders.csv: a year of a small online shop's order lines.

Deterministic (seed 42). Like a real export it has identical repeated lines,
region names in several spellings, prices with and without a euro sign, and
blank discounts. Run from the problem folder: python3 check/make_data.py
"""
import csv
import random
from datetime import date, timedelta

PRODUCTS = {
    "Coffee": [("Espresso beans 1kg", 24.90), ("Filter coffee 500g", 11.50), ("Decaf beans 500g", 13.20),
               ("Cold brew bottle", 4.80), ("Single origin Kenya 250g", 9.90)],
    "Tea": [("Green tea 100g", 7.40), ("Earl Grey 100g", 6.20), ("Chai mix 250g", 8.90), ("Herbal sampler", 12.00),
            ("Matcha 30g", 18.50)],
    "Equipment": [("Hand grinder", 64.00), ("Pour-over kit", 39.00), ("Milk frother", 29.90),
                  ("Kettle gooseneck", 54.00), ("Scale 0.1g", 22.50)],
    "Snacks": [("Almond biscotti", 5.60), ("Dark chocolate bar", 3.90), ("Granola 400g", 6.80),
               ("Oat cookies", 4.20), ("Dried mango", 5.10)],
}
REGIONS = {"North": ["North", "north", " North", "NORTH ", "North "],
           "South": ["South", "south", "South ", " SOUTH"],
           "East": ["East", "east ", "EAST"],
           "West": ["West", " west", "West  "]}


def main():
    rnd = random.Random(42)
    customers = {c: rnd.choice(list(REGIONS)) for c in range(1001, 1311)}
    rows = []
    order_id = 50000
    day = date(2025, 1, 1)
    while day.year == 2025:
        season = 1.6 if day.month in (11, 12) else 0.7 if day.month in (7, 8) else 1.0
        weekday = 1.3 if day.weekday() in (5, 6) else 1.0
        for _ in range(int(rnd.random() * 4 * season * weekday)):
            order_id += rnd.randint(1, 3)
            customer = rnd.choice(list(customers)[:120]) if rnd.random() < 0.45 else rnd.choice(list(customers))
            status = rnd.choices(["completed", "returned", "cancelled"], [86, 8, 6])[0]
            category_bias = rnd.choice(list(PRODUCTS))
            for _ in range(rnd.choice([1, 1, 1, 2, 2, 3])):
                category = category_bias if rnd.random() < 0.6 else rnd.choice(list(PRODUCTS))
                product, price = rnd.choice(PRODUCTS[category])
                if category == "Equipment" and status == "completed" and rnd.random() < 0.08:
                    line_status = "returned"                  # equipment comes back more often
                else:
                    line_status = status
                discount = rnd.choice([""] * 7 + ["5", "10", "15", "20"])
                if day.month == 11 and day.day >= 24 and rnd.random() < 0.7:
                    discount = "25"                           # Black Friday week
                shown = "%.2f" % price
                if rnd.random() < 0.2:
                    shown = "€" + shown
                rows.append([order_id, day.isoformat(), customer, rnd.choice(REGIONS[customers[customer]]),
                             product, category, rnd.choice([1, 1, 1, 2, 2, 3, 4]), shown, discount, line_status])
        day += timedelta(days=1)
    for i in sorted(rnd.sample(range(len(rows)), 23), reverse=True):   # the export repeats some lines
        rows.insert(i + 1, list(rows[i]))
    with open("source/data/orders.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["order_id", "order_date", "customer_id", "region", "product", "category", "quantity",
                    "unit_price", "discount_pct", "status"])
        w.writerows(rows)
    print(len(rows), "lines")


if __name__ == "__main__":
    main()
