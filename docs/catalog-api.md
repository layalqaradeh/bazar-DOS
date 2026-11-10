# Catalog Service API

## Run locally

From the project root on Windows:

```powershell
.\.venv\Scripts\python.exe catalog\app.py
```

Base URL: http://localhost:5001

All responses use JSON.

## Search by topic

GET /search/<topic>

Supported topics:
- distributed systems
- undergraduate school

Example: GET /search/distributed%20systems

Successful response (200):

```json
[
  {
    "id": 1,
    "title": "How to get a good grade in DOS in 40 minutes a day."
  },
  {
    "id": 2,
    "title": "RPCs for Noobs."
  }
]
```

An unmatched topic returns an empty array.

## Get book information

GET /info/<item_number>

Successful response (200), using initial data:

```json
{
  "id": 2,
  "title": "RPCs for Noobs.",
  "topic": "distributed systems",
  "quantity": 5,
  "price": 50.0
}
```

Unknown book: 404 with {"error": "Book not found"}.

## Update price or stock

PATCH /update/<item_number>

Content-Type: application/json

Supported fields:
- price: a finite, non-negative number.
- quantity_change: an integer added to the current quantity.

Examples:

```json
{"price": 45}
```

```json
{"quantity_change": 3}
```

```json
{"quantity_change": -1}
```

Both fields may be supplied in one request.

Successful response (200): the updated book object.

Errors:
- 400: invalid input or resulting quantity exceeds the supported limit.
- 404: book not found.
- 409: insufficient stock; no changes are saved.

Stock updates use a write transaction to prevent concurrent
requests from reducing the quantity below zero.

## Integration with the Order service

1. Query GET /info/<item_number> to check the book and stock.
2. Request PATCH /update/<item_number> with:
   {"quantity_change": -1}
3. Record a successful order only after the update returns 200.
4. Handle 409 even if the earlier query showed available stock:
   another purchase may have taken the last copy.
5. Handle connection errors and timeouts. A timed-out update
   may have completed; do not automatically retry a decrement.

The Order service must access catalog data through HTTP,
rather than opening catalog.db directly.

## Persistence

Books are stored in catalog/catalog.db.
Initial records are inserted only when their IDs are absent.
Restarting the service preserves saved prices and quantities.

Database files are excluded from Git. Each developer therefore
has independent local data; git pull does not synchronize stock.

Docker volume configuration will be added during deployment.