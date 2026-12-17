# Waad Dweikat - Lab 2 Verification Report

Date: 2026-12-17
Branch: waad-lab2

## Implementation and Verification

The initial implementation was prepared collaboratively with AI assistance. I independently executed the local verification tests on my machine.

## Test Command

python tests/lab2.py

## Actual Results

- Concurrent purchases: 16 requests, 10 accepted and 6 rejected.
- Final stock after purchases: 0.
- Concurrent restocks: 12 requests - PASS.
- Final quantity: 12.
- Updated price: 42.
- Catalog replication: All 7 rows matched.
- Order replication: All 50 rows matched.
- Round Robin: PASS.
- Cache Invalidation: PASS.

## Performance Results

| Metric | Result |
|---|---:|
| Warm lookup without cache | 21.715 ms |
| Warm lookup with cache | 9.288 ms |
| Latency reduction | 57.2% |

## Conclusion

All automated local verification tests passed successfully without Docker.