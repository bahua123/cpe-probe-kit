# Seed Script Batch Size Note

The `scripts/seed-data.py` uses **batch_size=500** for HTTP POST to InfluxDB.

The `## Bulk Import` section in SKILL.md shows **BATCH_SIZE = 5000** — that example targets CSV file imports (larger datasets like the 139K transformer_oil records) where bigger batches are efficient. The seed script uses 500 because its records are generated inline and the total is only ~2000.

**If creating a new seed script**, match batch_size to record size:
- Small inline generation (<10K records): 500
- Large CSV file import (>50K records): 5000
