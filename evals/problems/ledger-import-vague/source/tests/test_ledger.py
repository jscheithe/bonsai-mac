import os
import tempfile
import unittest

import ledger


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = ledger.connect(":memory:")

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        return path

    def test_import(self):
        path = self.write("march.csv",
                          "date,amount,description,category\n"
                          "2025-03-01,-12.50,Bakery,food\n"
                          "2025-03-02,1500.00,Salary,income\n")
        self.assertEqual(ledger.import_csv(self.conn, path), 2)
        rows = self.conn.execute(
            "SELECT date, amount_cents, description, category FROM entries ORDER BY id").fetchall()
        self.assertEqual(rows, [("2025-03-01", -1250, "Bakery", "food"),
                                ("2025-03-02", 150000, "Salary", "income")])

    def test_list_and_summary(self):
        path = self.write("march.csv",
                          "date,amount,description,category\n"
                          "2025-03-01,-12.50,Bakery,food\n"
                          "2025-03-09,-7.25,Market,food\n")
        ledger.import_csv(self.conn, path)
        self.assertEqual(ledger.list_entries(self.conn), [
            "2025-03-01      -12.50  food          Bakery",
            "2025-03-09       -7.25  food          Market"])
        self.assertEqual(ledger.summary(self.conn), ["2025-03  food              -19.75"])

    def test_format_cents(self):
        self.assertEqual(ledger.format_cents(-5), "-0.05")
        self.assertEqual(ledger.format_cents(123456), "1234.56")


if __name__ == "__main__":
    unittest.main()
