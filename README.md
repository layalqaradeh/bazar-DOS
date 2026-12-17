# Bazar.com | Lab 2

[Design and performance report (PDF)](docs/lab2-report.pdf) · [Setup and architecture](docs/lab2-design.md) · [Results](docs/lab2-results.md) · [Docker output](docs/lab2-docker.txt)

## Run Lab 2

Start Docker Desktop and free ports 5000–5004. In PowerShell at the repository root:

```powershell
$env:REPLICA_KEY = [guid]::NewGuid().ToString('N')
docker compose -f compose.lab2.yaml up -d --build
docker compose -f compose.lab2.yaml ps
curl.exe -i http://localhost:5000/info/5
curl.exe -i http://localhost:5000/info/5
```

Expect five services and a MISS followed by a HIT on a cold cache.
Keep the key in the same shell. Stop with `docker compose -f compose.lab2.yaml down`.

## Verify with temporary databases

```powershell
python -m pip install -r requirements.txt
python tests/lab2.py
python tests/layal_frontend.py
```

The first test exercises four independent databases. The second isolates frontend
routing and caching. See [frontend measurements](docs/layal-results.md) and
[replication verification](docs/waad-review.md) for separate runs.

## Lab 1 archive

The instructions below apply to the original three-service configuration.

# Bazar.com — DOS Lab 1

A small online bookstore implemented using Python, Flask, SQLite, and HTTP REST microservices.

## Project Overview

Bazar.com is a small online bookstore developed using a three-tier microservices architecture. The system is implemented with Python, Flask, SQLite, and REST APIs.

The project consists of three independent services:

- **Frontend Service:** Receives client requests and forwards them to the appropriate service.
- **Catalog Service:** Manages book information, searching, prices, and inventory.
- **Order Service:** Processes book purchases and stores order records.

A command-line client allows users to search for books, view book details, and purchase books.

## Implemented Features

- Search for books by topic.
- Retrieve book details using the book ID.
- Update book prices and quantities.
- Purchase books and automatically decrease inventory.
- Prevent purchases when stock is insufficient.
- Handle concurrent inventory updates and purchase requests.
- Store catalog and order data in persistent SQLite databases.
- Run all three services using Docker Compose.
- Communicate between services using HTTP REST APIs.
- Handle invalid requests and service errors.

## Testing

The following operations were tested successfully:

- Book search and information lookup.
- Book purchasing and inventory updates.
- Invalid book ID handling.
- Concurrent purchase requests.
- Concurrent catalog stock updates.
- Command-line client operations.

Test results and documentation are available in the `docs` directory.

## Requirements

For Docker deployment:

- Docker Desktop with the Linux engine running.
- Docker Compose.

For local Python development:

- Python 3.
- Dependencies listed in `requirements.txt`.

## Run with Docker Compose

From the repository root:

```powershell
docker compose up --build -d
```

Check the services:

```powershell
docker compose ps
```

View Catalog logs:

```powershell
docker compose logs catalog
```

View Order logs:

```powershell
docker compose logs order
```

View Frontend logs:

```powershell
docker compose logs frontend
```

Docker Compose runs all three services in separate containers:

- Frontend: http://localhost:5000
- Catalog: http://localhost:5001
- Order: http://localhost:5002

The services communicate using HTTP REST APIs. Docker Compose uses health checks to make sure dependent services start after the required services become healthy.

## Try the Catalog API

Book information:

```powershell
Invoke-RestMethod -Uri "http://localhost:5001/info/2"
```

Search:

```powershell
Invoke-RestMethod -Uri "http://localhost:5001/search/distributed%20systems" | Format-List
```

Add one copy to stock:

```powershell
Invoke-RestMethod -Method Patch -Uri "http://localhost:5001/update/2" -ContentType "application/json" -Body '{"quantity_change":1}'
```

Each successful stock update changes the saved quantity.

## Persistent Data

The system uses SQLite databases to store data persistently.

- **Catalog Service:** Stores book information, prices, and stock quantities in the `catalog_data` Docker volume.
- **Order Service:** Stores purchase records in the `order_data` Docker volume.

Docker Compose preserves both volumes when containers are stopped or restarted.

To stop and restart the services without deleting stored data:

```powershell
docker compose down
docker compose up -d
```

Do not use `docker compose down -v` unless you want to delete the stored databases.

The Docker databases are separate from databases used during local Python development.

New Catalog databases start with the initial book records. Git does not synchronize database contents between developers.

## Run Locally without Docker

Create a virtual environment:

```powershell
python -m venv .venv
```

Install dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start Catalog:

```powershell
.\.venv\Scripts\python.exe catalog\app.py
```

Stop the Docker Catalog service before running it locally on the same port:

```powershell
docker compose stop catalog
```

These commands describe running the Catalog service locally. To run the complete three-service system, use Docker Compose as described above.

## Command-Line Client

The command-line client runs on the host machine and communicates with the Frontend service on port 5000.

Make sure all three Docker containers are running before using the client.

Search for books:

```powershell
python client/client.py search "distributed systems"
```

View book information:

```powershell
python client/client.py info 2
```

Purchase a book:

```powershell
python client/client.py purchase 2
```

A successful purchase creates an order and decreases the available stock by one.

## Documentation

The `docs` directory contains the project documentation and recorded test results.

- `catalog-api.md`: Catalog API documentation.
- `integration.md`: Communication between the three services.
- `catalog-output.txt`: Catalog test results.
- `docker-catalog-output.txt`: Docker Catalog test results.
- `purchase-output.txt`: Purchase test results.
- `purchase-errors-output.txt`: Purchase error handling results.
- `catalog-concurrency-output.txt`: Existing Catalog concurrency test output.
- `purchase-concurrency-output.txt`: Existing purchase concurrency test output.
- `catalog_concurrency_output.txt`: Additional concurrent Catalog update test results.
- `purchase_concurrency_output.txt`: Additional concurrent purchase test results.
- `order-persistence-output.txt`: Order persistence test results.

The project design report describes the architecture, implementation decisions, limitations, and possible improvements.
