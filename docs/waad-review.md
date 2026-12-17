# Waad Dweikat - Lab 2 Verification

Date: 2026-12-18
Branch: waad-lab2

The initial implementation was prepared by the team with Codex assistance. I executed the local verification tests on my machine.

Command: python tests/lab2.py

## Actual Results

- 16 concurrent purchases: 10 accepted, 6 rejected.
- Final stock after purchases: 0.
- 12 concurrent restocks: PASS.
- Final quantity: 12.
- Updated price: 42.
- Catalog replication: all 7 rows matched.
- Order replication: all 50 rows matched.
- Round Robin: PASS.
- Cache Invalidation: PASS.
- Warm lookup without cache: 21.715 ms.
- Warm lookup with cache: 9.288 ms.
- Latency reduction: 57.2%.

All automated local tests passed without Docker.
