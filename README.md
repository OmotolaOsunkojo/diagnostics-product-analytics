# Diagnostics Booking: Product Analytics Case Study

> Work in progress. A product analytics portfolio project on a **fully simulated** dataset for
> *Lagoon Diagnostics*, a fictional diagnostics chain in Lagos, Nigeria. It's inspired by my
> experience as a product analyst in diagnostics. No real patient or company data is used.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/generate_data.py                       # creates data/lagoon_diagnostics.duckdb
python src/run_sql.py sql/01_booking_funnel.sql   # run any query in sql/
```

See [docs/data_dictionary.md](docs/data_dictionary.md) for the tables.
