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

## Practice booking website

`site/` is a small static booking site for the same fictional company, instrumented with
Amplitude (Browser Unified SDK via script tag). Run it locally with:

```bash
python -m http.server 8000 --directory site      # then open http://localhost:8000
```

See [docs/data_dictionary.md](docs/data_dictionary.md) for the tables.
