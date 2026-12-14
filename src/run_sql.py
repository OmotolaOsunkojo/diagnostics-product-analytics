"""Run a .sql file against the simulated database and print the result.

Usage:  python src/run_sql.py sql/01_booking_funnel.sql
"""
import sys
from pathlib import Path

import duckdb

DB = Path(__file__).resolve().parent.parent / "data" / "lagoon_diagnostics.duckdb"

con = duckdb.connect(str(DB), read_only=True)
query = Path(sys.argv[1]).read_text()
df = con.sql(query).df()
print(df.to_string(index=False))
