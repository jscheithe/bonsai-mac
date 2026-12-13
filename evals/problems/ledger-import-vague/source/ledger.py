"""ledger: a household expense book in SQLite.

    python3 ledger.py import FILE     add the entries of a CSV file
    python3 ledger.py list            every entry, oldest first
    python3 ledger.py summary         totals per month and category

The book is ledger.db in the current folder (--db PATH for another one).
"""
import argparse
import csv
import datetime
import sqlite3
import sys
from decimal import Decimal

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY,
    date TEXT NOT NULL,             -- YYYY-MM-DD
    amount_cents INTEGER NOT NULL,  -- negative: money spent
    description TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT ''
)
"""


def connect(path):
    conn = sqlite3.connect(path)
    conn.execute(SCHEMA)
    return conn


def parse_amount(text):
    """'12.50' -> 1250 (cents)."""
    return int(Decimal(text) * 100)


def parse_date(text):
    """'2025-03-01' -> '2025-03-01'; anything else raises ValueError."""
    return datetime.date.fromisoformat(text).isoformat()


def import_csv(conn, path):
    """Add the rows of a CSV file with the columns date,amount,description,category.
    Returns the number of entries added."""
    added = 0
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            conn.execute(
                "INSERT INTO entries (date, amount_cents, description, category) VALUES (?, ?, ?, ?)",
                (parse_date(row["date"]), parse_amount(row["amount"]),
                 row["description"], row["category"]))
            conn.commit()
            added += 1
    return added


def format_cents(cents):
    sign = "-" if cents < 0 else ""
    return "%s%d.%02d" % (sign, abs(cents) // 100, abs(cents) % 100)


def list_entries(conn):
    rows = conn.execute(
        "SELECT date, amount_cents, category, description FROM entries ORDER BY date, id")
    return ["%s  %10s  %-12s  %s" % (d, format_cents(a), c, desc) for d, a, c, desc in rows]


def summary(conn):
    rows = conn.execute(
        "SELECT substr(date, 1, 7) AS month, category, SUM(amount_cents) FROM entries "
        "GROUP BY month, category ORDER BY month, category")
    return ["%s  %-12s  %10s" % (m, c or "-", format_cents(total)) for m, c, total in rows]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ledger", description="A household expense book.")
    parser.add_argument("--db", default="ledger.db", help="the book (default: ledger.db)")
    sub = parser.add_subparsers(dest="command", required=True)
    imp = sub.add_parser("import", help="add the entries of a CSV file")
    imp.add_argument("file")
    sub.add_parser("list", help="every entry, oldest first")
    sub.add_parser("summary", help="totals per month and category")
    args = parser.parse_args(argv)

    conn = connect(args.db)
    if args.command == "import":
        print("imported %d entries" % import_csv(conn, args.file))
    elif args.command == "list":
        for line in list_entries(conn):
            print(line)
    elif args.command == "summary":
        for line in summary(conn):
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
