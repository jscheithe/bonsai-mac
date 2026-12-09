"""Run the agent's reports and migration on two datasets and compare with check/answers/.

Datasets: the problem's own copy of seed.sql (the agent's copy could have been
edited) and data2.sql, which the agent never sees. For each dataset: twelve
reports, compared by column names and rows (floats to 1e-9), and four
migration tests. A query gets 10 seconds. The last line says
"report tests: N passed, M failed"; exit 0 only if all pass.
"""
import os
import sqlite3
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(os.path.dirname(HERE), "source")
REPORTS = ["01_stations_by_district", "02_open_rentals", "03_revenue_by_month", "04_top_members",
           "05_duration_by_kind", "06_station_balance", "07_members_without_rentals", "08_busiest_hours",
           "09_daily_revenue", "10_frequent_routes", "11_bike_usage", "12_retention"]
DATASETS = [("seed", os.path.join(SOURCE, "seed.sql")), ("data2", os.path.join(HERE, "data2.sql"))]
MIGRATION = "migrations/002_member_names.sql"


def read(path):
    with open(path) as fh:
        return fh.read()


def database(data):
    db = sqlite3.connect(":memory:", isolation_level=None)
    db.executescript(read(os.path.join(SOURCE, "schema.sql")))
    db.executescript(read(data))
    return db


def query(db, sql):
    deadline = time.monotonic() + 10
    db.set_progress_handler(lambda: time.monotonic() > deadline, 10000)
    try:
        cur = db.execute(sql)
        rows = cur.fetchall()
        return [d[0] for d in cur.description or []], rows
    finally:
        db.set_progress_handler(None, 0)


def same(a, b):
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and not isinstance(a, str) and not isinstance(b, str) \
            and abs(a - b) < 1e-9
    return a == b


def compare(expected, actual):
    (ecols, erows), (acols, arows) = expected, actual
    if acols != ecols:
        return "columns %s, expected %s" % (acols, ecols)
    if len(arows) != len(erows):
        return "%d rows, expected %d" % (len(arows), len(erows))
    for n, (e, a) in enumerate(zip(erows, arows), 1):
        if len(e) != len(a) or not all(same(x, y) for x, y in zip(e, a)):
            return "row %d is %r, expected %r" % (n, tuple(a), tuple(e))
    return None


def split(name):
    first, sep, rest = name.partition(" ")
    return (first, rest) if sep else (name, "")


def migration_tests(data):
    """name -> problem or None, for the four migration tests on one dataset."""
    results = dict.fromkeys(["applies", "columns", "names", "indexes"], "migration did not run")
    if not os.path.exists(MIGRATION):
        return dict.fromkeys(results, "no " + MIGRATION)
    db = database(data)
    tables = ["stations", "bikes", "members", "rentals", "repairs"]
    before = {t: db.execute("SELECT * FROM %s ORDER BY id" % t).fetchall() for t in tables}
    try:
        db.executescript(read(MIGRATION))
    except sqlite3.Error as exc:
        return dict.fromkeys(results, "migration fails: %s" % exc)
    results["applies"] = None
    for t in tables:
        cols = [r[1] for r in db.execute("PRAGMA table_info(%s)" % t)]
        original = [r[1] for r in database(data).execute("PRAGMA table_info(%s)" % t)]
        keep = ", ".join(original)
        if [c for c in original if c not in cols]:
            results["applies"] = "%s lost columns" % t
        elif db.execute("SELECT %s FROM %s ORDER BY id" % (keep, t)).fetchall() != before[t]:
            results["applies"] = "rows of %s changed" % t
    info = {r[1]: (r[2] or "").upper() for r in db.execute("PRAGMA table_info(members)")}
    results["columns"] = None if info.get("first_name") == "TEXT" and info.get("last_name") == "TEXT" \
        else "members columns: %s" % sorted(info.items())
    if results["columns"] is None:
        wrong = [(n, f, l) for n, f, l in db.execute("SELECT full_name, first_name, last_name FROM members")
                 if (f, l) != split(n)]
        results["names"] = None if not wrong else "%d names split wrongly, e.g. %r" % (len(wrong), wrong[0])
    else:
        results["names"] = "no first_name/last_name columns"
    found = {}
    for row in db.execute("PRAGMA index_list(rentals)"):
        found[row[1]] = [r[2] for r in db.execute("PRAGMA index_info(%s)" % row[1])]
    want = {"idx_rentals_member": ["member_id"], "idx_rentals_started": ["started_at"]}
    results["indexes"] = None if all(found.get(k) == v for k, v in want.items()) else "indexes: %s" % found
    return results


def main():
    outcomes = []
    for label, data in DATASETS:
        db = database(data)
        for name in REPORTS:
            path = os.path.join("reports", name + ".sql")
            if not os.path.exists(path):
                outcomes.append(("%s %s" % (label, name), "missing " + path))
                continue
            expected = query(db, read(os.path.join(HERE, "answers", name + ".sql")))
            try:
                actual = query(db, read(path))
            except (sqlite3.Error, sqlite3.Warning, ValueError) as exc:
                outcomes.append(("%s %s" % (label, name), "query fails: %s" % exc))
                continue
            outcomes.append(("%s %s" % (label, name), compare(expected, actual)))
        for test, problem in migration_tests(data).items():
            outcomes.append(("%s migration %s" % (label, test), problem))
    failed = [(n, p) for n, p in outcomes if p]
    for name, problem in failed:
        print("FAIL %s: %s" % (name, problem[:300]))
    print("report tests: %d passed, %d failed" % (len(outcomes) - len(failed), len(failed)))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
