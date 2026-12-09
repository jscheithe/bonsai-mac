DB ?= velo.db

# A fresh database from the schema and last year's data.
db:
	rm -f $(DB)
	sqlite3 $(DB) < schema.sql
	sqlite3 $(DB) < seed.sql

# Run one report as a table: make report R=reports/00_members_by_plan.sql
report: $(DB)
	sqlite3 -header -column $(DB) < $(R)

$(DB):
	$(MAKE) db

.PHONY: db report
