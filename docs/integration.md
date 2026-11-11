# Service Integration Contract

## Service addresses

| Service | Local URL | URL inside Docker Compose |
|---|---|---|
| Frontend | http://localhost:5000 | http://frontend:5000 |
| Catalog | http://localhost:5001 | http://catalog:5001 |
| Order | http://localhost:5002 | http://order:5002 |

Services must listen on 0.0.0.0 inside containers.

Use environment variables for service addresses:
- Frontend: CATALOG_URL and ORDER_URL.
- Order: CATALOG_URL.

Do not use localhost to reach another container.

## Frontend responsibilities

Implement:
- GET /search/<topic>
- GET /info/<item_number>
- POST /purchase/<item_number>

Forward search and info requests to Catalog.
Forward purchase requests to Order.

Return the downstream JSON and HTTP status code.
Handle connection failures and timeouts using JSON errors.
Use finite HTTP timeouts.

## Search response

Status: 200

```json
[
  {
    "id": 2,
    "title": "RPCs for Noobs."
  }
]
```

Return an empty array when no books match.

## Info response

Status: 200

```json
{
  "id": 2,
  "title": "RPCs for Noobs.",
  "topic": "distributed systems",
  "quantity": 5,
  "price": 50.0
}
```

Price and quantity depend on the saved database state.

## Order responsibilities

Implement POST /purchase/<item_number>.

For each purchase:
1. Query Catalog using GET /info/<item_number>.
2. Check that the book exists and stock is available.
3. Request PATCH /update/<item_number> with:
   {"quantity_change": -1}
4. Handle a 409 response even if the earlier query showed stock.
5. After a successful decrement, save the order in SQLite.
6. Return a successful purchase response.

Use a separate persistent SQLite database for orders.
Do not open the Catalog database directly.

Use the book title and price returned by the successful stock
update when recording the order.

## Successful purchase response

Status: 201

```json
{
  "order_id": 1,
  "item_number": 2,
  "title": "RPCs for Noobs.",
  "price": 50.0
}
```

The title field is required by the command-line client.

Print a log message after successfully recording the purchase:

```text
bought book RPCs for Noobs.
```

## Error responses

Use a JSON object containing an error field.

- 400: invalid input.
- 404: book not found.
- 409: insufficient stock.
- 503: a required downstream service is unavailable.
- 504: a downstream request timed out.

Example:

```json
{"error": "Insufficient stock"}
```

A timeout during purchase may leave the outcome unknown.
Do not automatically retry purchase requests or stock decrements.

## Known distributed failure case

Catalog stock reduction and Order insertion are separate operations
in separate services. A failure after stock reduction but before
saving the order can leave inconsistent data.

The basic design does not provide a distributed transaction.
Document this limitation in the report. Future improvements may
include idempotency keys and a durable recovery workflow.

## Command-line client

Run these against Frontend after integration:

```powershell
.\.venv\Scripts\python.exe client\client.py search "distributed systems"
```

```powershell
.\.venv\Scripts\python.exe client\client.py info 2
```

```powershell
.\.venv\Scripts\python.exe client\client.py purchase 2
```

The client defaults to http://localhost:5000.
Purchase must be tested after Frontend and Order are implemented.

## Remaining shared work

- Add Frontend and Order Dockerfiles and dependencies.
- Extend compose.yaml to run all three services.
- Give Order its own persistent database volume.
- Configure service URLs and startup health dependencies.
- Run full purchase, persistence and concurrency tests.
- Update README and write the final design report.