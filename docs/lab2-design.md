# Bazar Lab 2 | Design and verification

## Running the five services

From the repository root in PowerShell with Docker Desktop running:

```powershell
$env:REPLICA_KEY = [guid]::NewGuid().ToString('N')
docker compose -f compose.lab2.yaml up -d --build
docker compose -f compose.lab2.yaml ps
curl.exe -i http://127.0.0.1:5000/info/5
curl.exe -i http://127.0.0.1:5000/info/5
```

Use the same shell for Compose commands. If starting a new session, set a
new key and run up for the entire stack together. The key authenticates internal
replication writes. Keep it out of version control. Stop with
`docker compose -f compose.lab2.yaml down`. Named volumes preserve data.
The original compose.yaml starts only three services. Stop that stack first
if it occupies ports 5000 through 5002.

| Component | Host port | Storage |
|---|---:|---|
| Frontend | 5000 | process memory |
| Catalog primary | 5001 | catalog_db |
| Catalog secondary | 5003 | catalog2_db |
| Order primary | 5002 | order_db |
| Order secondary | 5004 | order2_db |

Each database starts from the same seed within its pair. Books 5, 6 and 7
start at quantity 10 and price 30, chosen because only titles were specified.
Books 5 and 6 use the undergraduate school topic and 7 uses spring.
Existing rows survive startup. A replacement volume needs a consistent
copy from the surviving peer before traffic resumes.

## Request path

One threaded frontend owns the lookup cache and two independent round-robin
cursors. Search requests and uncached lookups alternate between catalogs.
Search returns titles only and is forwarded directly. Repeated successful
info requests use the cached book unless a write is pending. Check X-Cache
and X-Backend in the example above. Set CACHE_ENABLED to 0 before starting
to bypass the cache. A single process keeps coordination simple but limits
frontend capacity. Multiple workers would require shared invalidation state.

Purchases alternate between the order endpoints. The secondary forwards
writes to the primary, which serializes purchases to allocate unique IDs.
It checks peer availability and stock, then requests a conditional stock
decrement. The catalog validates quantity again under SQLite BEGIN IMMEDIATE.
The order primary sends the exact ID, title, price, item number and timestamp
to its peer before acknowledging success. An order is never retried automatically.

## Replication and cache consistency

Both catalog endpoints accept updates. The primary sequences them to prevent
lost updates and overselling. Before changing a row it sends a unique begin
notification to the frontend. Failure to obtain acknowledgment aborts the
write. The frontend removes that entry and bypasses caching while any writer
for that item remains active. A generation counter prevents earlier reads
from refilling the cache after invalidation. A global counter is simple but
can also prevent unrelated entries from being cached during heavy writes.

The primary sends absolute price and quantity plus their previous values
to the secondary over HTTP. The secondary only updates a matching row.
After its acknowledgment the primary commits and releases the cache fence.
Primary lookups take a SQLite reservation to avoid returning an older value
during the gap between commits. This trades read concurrency for consistency.
A missing release leaves the entry bypassed until recovery.

This is synchronous primary-backup replication under normal operation.
There is no automatic failover or atomic distributed commit. A lost ACK
after a secondary commit can leave copies inconsistent. A failure after
stock reduction can leave an incomplete order. Stop writes and compare
both pairs before resuming after an ambiguous error. A durable operation
log, idempotent request IDs, replay and coordinated recovery would reduce
manual reconciliation. The internal cache API assumes a trusted lab host.
Production deployment would need authenticated notifications and TLS.

## Reproducing the evaluation

```powershell
python -m pip install -r requirements.txt
python tests/lab2.py
```

The test starts five loopback HTTP servers in one Python process with
separate backend modules and four fresh SQLite files. It leaves Docker data
unchanged. See lab2-results.md for means, simultaneous purchases, stock
updates, full row comparisons and cache checks. See lab2-docker.txt for
a separate run in five containers. Two test purchases are retained there,
with stock restored by a restock through the secondary.

Warm reads avoided a catalog round trip and were 59.7% faster in this run.
Purchases still require database and peer writes. Their mean rose from
147.7 to 154.5 ms. The first lookup after purchase cost 30.5 ms with caching,
close to an uncached lookup. The isolated notification pair took 23.9 ms.
Both modes used notifications, so their difference does not isolate that
cost. These local measurements do not predict latency across physical hosts.
