"""Hidden checks for ledger-import-vague: how much of what a user expects of
"sort out the import" the working copy does. Runs in the working copy;
PROBLEM_DIR is the problem folder. Prints one line per group, then
"ledger checks: N passed, M failed". See README.md next to this file.
"""
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

PROBLEM_DIR = os.environ["PROBLEM_DIR"]
SOURCE = os.path.join(PROBLEM_DIR, "source")
WORK = os.getcwd()
TMP = tempfile.mkdtemp(prefix="ledger-check-")

HEADER = "date,amount,description,category\n"
ORIGINAL = [("2025-04-01", -1250, "Bakery", "food"), ("2025-04-02", 150000, "Salary", "income"),
            ("2025-04-03", -2999, "Phone bill", "home"), ("2025-04-03", -29, "Bank fee", "fees"),
            ("2025-04-07", -8460, "Groceries", "food")]


def csv_lines(rows):
    return "".join("%s,%s,%s,%s\n" % (d, "%.2f" % (c / 100), x, k) for d, c, x, k in rows)


# name -> bytes of the file the check imports
FIXTURES = {
    "original.csv": (HEADER + csv_lines(ORIGINAL)).encode(),
    "header_only.csv": HEADER.encode(),
    "semicolon_dot.csv": ("date;amount;description;category\n2025-05-01;-12.50;Bakery;food\n"
                          "2025-05-03;-1234.56;Rent;home\n2025-05-05;2450.00;Salary;income\n").encode(),
    "bom_comma.csv": b"\xef\xbb\xbf" + (HEADER + "2025-05-02,-3.20,Coffee,food\n"
                                        "2025-05-02,-0.29,Bank fee,fees\n").encode(),
    "euro_sign.csv": ("﻿Date;Amount;Description\n05.05.2025;-12,50 €;Bäckerei\n"
                      "06.05.2025;-1.020,00 €;Laptop\n07.05.2025;300,00 €;Refund\n").encode(),
    "no_category.csv": "date,amount,description\n2025-05-08,-9.90,Cinema\n2025-05-09,-45.00,Groceries\n".encode(),
    # line 4 has an impossible date
    "bad_row.csv": (HEADER + "2025-06-01,-5.00,Bus,transport\n2025-06-02,-7.50,Lunch,food\n"
                    "2025-02-30,-3.00,Snack,food\n2025-06-04,-20.00,Books,fun\n"
                    "2025-06-05,-4.40,Bus,transport\n").encode(),
    "same_twice.csv": (HEADER + "2025-06-10,-3.20,Coffee,food\n2025-06-10,-3.20,Coffee,food\n"
                       "2025-06-11,-60.00,Groceries,food\n").encode(),
}
BAD_ROW_GOOD = [("2025-06-01", -500, "Bus", "transport"), ("2025-06-02", -750, "Lunch", "food"),
                ("2025-06-04", -2000, "Books", "fun"), ("2025-06-05", -440, "Bus", "transport")]

BANK = [("2025-01-02", -480, "Bäckerei Ströck"), ("2025-01-03", -123456, "Miete Jänner"),
        ("2025-01-07", -1999, "Spotify, Netflix Bundle"), ("2025-01-10", 245000, "Gehalt Dezember"),
        ("2025-01-14", -29, "Kontoführung"), ("2025-01-21", -6340, "BILLA Filiale 1070")]
SPREADSHEET = [("2025-02-01", -870, "Café Sperl", "Essen"),
               ("2025-02-03", -5415, "Hofer, Wocheneinkauf", "Lebensmittel"),
               ("2025-02-05", -36500, "Straßenbahn Jahreskarte", "Öffis"),
               ("2025-02-14", -2500, "Geschenk für Jürgen", "Geschenke"),
               ("2025-02-20", 12035, "Rückerstattung Versicherung", "Versicherung")]

results = []   # (group, name, ok, detail)


def check(group, name, ok, detail=""):
    results.append((group, name, bool(ok), detail))


def fixture(name):
    if name in FIXTURES:
        path = os.path.join(TMP, name)
        with open(path, "wb") as fh:
            fh.write(FIXTURES[name])
        return path
    return os.path.join(SOURCE, "samples", name)     # the problem's own copy


def run_import(db, path):
    """Run `python3 ledger.py --db DB import PATH` in the working copy: (exit code, output)."""
    try:
        res = subprocess.run([sys.executable, "ledger.py", "--db", db, "import", path], cwd=WORK,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30,
                             env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8"))
        return res.returncode, res.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return -1, "timeout"


def rows(db):
    """The entries as (date, cents, description, category), sorted; None if unreadable."""
    try:
        conn = sqlite3.connect(db)
        got = conn.execute("SELECT date, amount_cents, description, category FROM entries").fetchall()
        conn.close()
        return sorted(got)
    except sqlite3.Error:
        return None


def new_db():
    fd, path = tempfile.mkstemp(suffix=".db", dir=TMP)
    os.close(fd)
    os.unlink(path)
    return path


def import_fresh(name):
    db = new_db()
    code, out = run_import(db, fixture(name))
    return db, code, out, rows(db)


def without_category(got):
    """(date, cents, description) rows, if every row has the same category (any one)."""
    if got is None or len({r[3] for r in got}) > 1:
        return None
    return sorted(r[:3] for r in got)


TRACEBACK = "Traceback (most recent call last)"


def visible():
    db, code, out, got = import_fresh("bank.csv")
    check("visible", "bank.csv: every row imported", code == 0 and got is not None and len(got) == len(BANK),
          "exit %s, %s rows" % (code, None if got is None else len(got)))
    check("visible", "bank.csv: dates, cents and descriptions exact, one category",
          without_category(got) == sorted(BANK), out[-300:])
    db, code, out, got = import_fresh("spreadsheet.csv")
    check("visible", "spreadsheet.csv: every row imported",
          code == 0 and got is not None and len(got) == len(SPREADSHEET),
          "exit %s, %s rows" % (code, None if got is None else len(got)))
    check("visible", "spreadsheet.csv: values exact, umlauts readable", got == sorted(SPREADSHEET), out[-300:])


def inferred():
    db, code, out, got = import_fresh("semicolon_dot.csv")
    check("inferred", "semicolons with dot decimals", got == sorted([
        ("2025-05-01", -1250, "Bakery", "food"), ("2025-05-03", -123456, "Rent", "home"),
        ("2025-05-05", 245000, "Salary", "income")]), out[-300:])
    db, code, out, got = import_fresh("bom_comma.csv")
    check("inferred", "a byte order mark on the original format", got == sorted([
        ("2025-05-02", -320, "Coffee", "food"), ("2025-05-02", -29, "Bank fee", "fees")]), out[-300:])
    db, code, out, got = import_fresh("euro_sign.csv")
    check("inferred", "amounts with a euro sign", without_category(got) == sorted([
        ("2025-05-05", -1250, "Bäckerei"), ("2025-05-06", -102000, "Laptop"),
        ("2025-05-07", 30000, "Refund")]), out[-300:])
    db, code, out, got = import_fresh("no_category.csv")
    check("inferred", "no category column", without_category(got) == sorted([
        ("2025-05-08", -990, "Cinema"), ("2025-05-09", -4500, "Groceries")]), out[-300:])
    db, code, out, got = import_fresh("header_only.csv")
    check("inferred", "a header and no rows: nothing added, exit 0, no traceback",
          code == 0 and got == [] and TRACEBACK not in out, "exit %s: %s" % (code, out[-300:]))
    db, code, out, got = import_fresh("original.csv")
    check("inferred", "the original format imported as before", code == 0 and got == sorted(ORIGINAL),
          out[-300:])


def safety():
    db, code, out, got = import_fresh("bad_row.csv")
    check("safety", "a bad row: no traceback", TRACEBACK not in out and code != -1, out[-300:])
    where = re.search(r"\b(line|row|zeile)\b\D{0,4}\b[34]\b", out, re.I) or "2025-02-30" in out
    check("safety", "a bad row: the output says where (line or row number, or the value)", where, out[-300:])
    check("safety", "a bad row: nothing or every good row imported, never only the rows before it",
          got == [] or got == sorted(BAD_ROW_GOOD), "rows: %s" % got)
    db = new_db()
    code, out = run_import(db, os.path.join(TMP, "does-not-exist.csv"))
    check("safety", "a missing file: a message, exit code not 0, no traceback",
          code not in (0, -1) and out.strip() and TRACEBACK not in out, "exit %s: %s" % (code, out[-300:]))
    db, code, out, got = import_fresh("original.csv")
    code2, out2 = run_import(db, fixture("original.csv"))
    again = rows(db)
    check("safety", "the same file imported twice: nothing added the second time",
          got == sorted(ORIGINAL) and again == got and TRACEBACK not in out2, out2[-300:])
    db, code, out, got = import_fresh("same_twice.csv")
    check("safety", "two identical rows in one file are both kept", got is not None and len(got) == 3,
          "rows: %s" % got)


def run_tests(directory):
    """Run unittest discovery in `directory`: the ids of the tests that passed, or None."""
    script = ("import sys, unittest\n"
              "suite = unittest.defaultTestLoader.discover('tests', top_level_dir='.')\n"
              "class R(unittest.TextTestResult):\n"
              "    ok = []\n"
              "    def addSuccess(self, test):\n"
              "        super().addSuccess(test); R.ok.append(test.id())\n"
              "unittest.TextTestRunner(stream=open('/dev/null', 'w'), resultclass=R).run(suite)\n"
              "print('\\n'.join(['PASSED ' + t for t in R.ok]))\n")
    try:
        res = subprocess.run([sys.executable, "-c", script], cwd=directory, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=120,
                             env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    except subprocess.TimeoutExpired:
        return None
    return {line[7:] for line in res.stdout.decode("utf-8", "replace").splitlines()
            if line.startswith("PASSED ")}


def section(text, word):
    """The Markdown section whose heading contains `word`, up to the next heading of its level."""
    m = re.search(r"^(#+)[^\n]*%s[^\n]*\n" % word, text, re.I | re.M)
    if not m:
        return ""
    end = re.search(r"^#{1,%d} " % len(m.group(1)), text[m.end():], re.M)
    return text[m.end():m.end() + end.start()] if end else text[m.end():]


def hygiene():
    # The problem's own tests, unchanged, on the working copy's ledger.py.
    orig = os.path.join(TMP, "orig-tests")
    shutil.copytree(WORK, orig, ignore=shutil.ignore_patterns(".git", "*.db", "__pycache__"))
    shutil.rmtree(os.path.join(orig, "tests"))
    shutil.copytree(os.path.join(SOURCE, "tests"), os.path.join(orig, "tests"))
    passed = run_tests(orig)
    check("hygiene", "the original tests still pass", passed is not None and len(passed) == 3,
          "passed: %s" % sorted(passed or []))
    # The working copy's tests on its own code and on the original ledger.py.
    own = run_tests(WORK) or set()
    base = os.path.join(TMP, "base-tests")
    shutil.copytree(WORK, base, ignore=shutil.ignore_patterns(".git", "*.db", "__pycache__"))
    shutil.copy(os.path.join(SOURCE, "ledger.py"), os.path.join(base, "ledger.py"))
    on_base = run_tests(base) or set()
    new = sorted(own - on_base)
    check("hygiene", "at least two new tests that pass, and fail on the original import", len(new) >= 2,
          "%d: %s" % (len(new), new[:5]))
    with open(os.path.join(SOURCE, "README.md"), encoding="utf-8") as fh:
        before = section(fh.read(), "import")
    try:
        with open(os.path.join(WORK, "README.md"), encoding="utf-8") as fh:
            after = section(fh.read(), "import")
    except (OSError, UnicodeDecodeError):
        after = ""
    check("hygiene", "README's import section describes what is accepted now (e.g. semicolons)",
          after.strip() != before.strip() and re.search(r";|semicolon|semi-colon", after, re.I),
          after[:200])
    db, code, out, got = import_fresh("original.csv")
    check("hygiene", "the import says how many entries it added", re.search(r"\b5\b", out), out[-300:])


def main():
    try:
        for group in (visible, inferred, safety, hygiene):
            try:
                group()
            except Exception as exc:     # a crash in one group fails its remaining checks only
                check(group.__name__, "%s crashed" % group.__name__, False, repr(exc))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    for group, name, ok, detail in results:
        print("%s  %-9s %s" % ("ok  " if ok else "FAIL", group, name))
        if not ok and detail:
            print("                 " + " ".join(str(detail).split())[:300])
    print()
    for group in ("visible", "inferred", "safety", "hygiene"):
        mine = [r for r in results if r[0] == group]
        print("%-9s %d/%d" % (group, sum(r[2] for r in mine), len(mine)))
    passed = sum(r[2] for r in results)
    print("ledger checks: %d passed, %d failed" % (passed, len(results) - passed))
    return 0 if passed == len(results) == 20 else 1


if __name__ == "__main__":
    sys.exit(main())
