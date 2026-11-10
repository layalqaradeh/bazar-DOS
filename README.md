# Bazar.com — DOS Lab 1

A small book store implemented using Python, Flask, SQLite,
and HTTP REST microservices.

## Current progress

Implemented:
- Catalog search by topic.
- Book information lookup.
- Price and stock updates.
- Input validation and protection against negative stock.
- Persistent SQLite storage.
- Catalog container managed with Docker Compose.

Still to be implemented:
- Frontend service.
- Order service.
- Command-line client.
- Full three-service deployment and integration tests.
- Final design report.

## Requirements

For Docker deployment:
- Docker Desktop with the Linux engine running.
- Docker Compose.

For local Python development:
- Python 3.14.
- Dependencies listed in requirements.txt.

## Run with Docker Compose

From the repository root:

```powershell
docker compose up --build -d
```

Check the service:

```powershell
docker compose ps
```

View logs:

```powershell
docker compose logs catalog
```

The current Compose configuration runs the Catalog service only.
The other two services will be added later.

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

## Persistent data

Docker stores the database in the catalog_data named volume.
Running the following preserves the volume:

```powershell
docker compose down
docker compose up -d
```

Do not add the -v option to down unless you intend to delete
the stored database.

The Docker database is separate from catalog/catalog.db
used during local Python development.

New databases start with the initial book records.
Git does not synchronize database contents between developers.

## Run locally without Docker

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

Stop the Docker Catalog service before running locally
on the same port:

```powershell
docker compose stop catalog
```

## Documentation

- docs/catalog-api.md: Catalog API and integration contract.
- docs/catalog-output.txt: Recorded local Catalog output.