# Replicated Lab 2 measurements

Local threaded HTTP, five listeners and four independent temporary SQLite files.
Each mean uses 20 sequential samples in milliseconds.

| Operation | Cache off | Cache on |
|---|---:|---:|
| Warm lookup | 31.533 | 12.723 |
| Purchase | 147.723 | 154.497 |
| First lookup after purchase | 29.763 | 30.533 |
| Restock | 71.962 | 61.860 |
| First lookup after restock | 32.157 | 29.049 |

Warm lookup latency reduction: 59.7%.
Mean begin + end HTTP time: 23.901 ms (standalone, excluding reads).
Both modes retain notifications. Purchases always reach the order service.
PASS: 16 concurrent purchases on 10 copies: 10 accepted, 6 conflicts, stock 0.
PASS: 12 concurrent restocks across both catalogs, final quantity 12, price update 42.
PASS: both catalogs match all 7 rows and both order logs match all 50 rows, including timestamps.
PASS: round robin on both pools, stock 10 → 9 → 10, bypass during writes, misses after writes.
