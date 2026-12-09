# Velo

The data of Velo, a small bike rental: eight stations, a few dozen bikes,
members, rentals and repairs. `schema.sql` creates the tables, `seed.sql`
holds last year's data.

```sh
make db                                        # velo.db from schema.sql and seed.sql
make report R=reports/00_members_by_plan.sql   # one report as a table
sqlite3 velo.db < reports/00_members_by_plan.sql
```

Reports live in `reports/`, one query per file. Changes to the schema go in
`migrations/`, numbered, one file each.
