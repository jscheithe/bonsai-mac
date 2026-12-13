# ledger

A household expense book: one SQLite file, one Python script, no dependencies
(Python 3.9 or newer).

```sh
python3 ledger.py import march.csv    # add the entries of a CSV file
python3 ledger.py list                # every entry, oldest first
python3 ledger.py summary             # totals per month and category
```

The book is `ledger.db` in the current folder; `--db PATH` uses another one.
Amounts are euros; money spent is negative, money received positive.

## Importing

`import` reads a CSV file with a header line and these columns:

```
date,amount,description,category
2025-03-01,-12.50,Bakery,food
2025-03-02,1500.00,Salary,income
```

## Tests

```sh
make test
```
