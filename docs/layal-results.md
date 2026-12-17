# Frontend measurements

Local threaded HTTP, two listeners per backend sharing temporary SQLite files.
No independent replication. Each mean uses 20 sequential samples in milliseconds.

| Operation | Cache off | Cache on |
|---|---:|---:|
| Warm lookup | 28.078 | 10.747 |
| Purchase | 101.916 | 113.882 |
| First lookup after purchase | 30.836 | 29.148 |
| Restock | 40.573 | 40.087 |
| First lookup after restock | 27.249 | 29.419 |

Warm lookup latency reduction: 61.7%.
Mean begin + end HTTP time: 21.614 ms (standalone, excluding reads).
Both modes retain notifications. Purchases always reach the order service.

- PASS: price invalidation, uncached 404s and rollback on notification failure.
- PASS: round robin on both pools, stock 10 → 9 → 10, bypass during writes, misses after writes.
