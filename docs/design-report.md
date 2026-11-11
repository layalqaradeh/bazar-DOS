# Bazar.com — Design Report

## 1. Introduction

Bazar.com is a small online bookstore developed for the Distributed and Operating Systems (DOS) course. The project demonstrates how independent services communicate using HTTP REST APIs. Users can search for books, view book information, and purchase books. The system is implemented using Python, Flask, SQLite, and Docker.

## 2. System Architecture

The system consists of three independent microservices, each running in a separate Docker container.

**Frontend Service (Port 5000):** Receives requests from the command-line client and forwards them to Catalog or Order. It returns the responses and error messages to the client.

**Catalog Service (Port 5001):** Manages book information, including titles, topics, prices, and quantities. It supports searching, retrieving book details, and updating prices or stock. The data is stored in SQLite.

**Order Service (Port 5002):** Processes purchases by checking book availability through Catalog, requesting a stock reduction, and saving successful purchases in its own SQLite database.

**Communication Flow:** The client communicates with Frontend. Frontend sends search and information requests to Catalog and purchase requests to Order. Order communicates with Catalog to check and update stock. Services communicate through HTTP REST APIs without directly accessing each other's databases.

## 3. Implementation and Design Decisions

**Python and Flask:** Python was chosen for its simplicity, while Flask provides a lightweight way to implement REST APIs.

**SQLite:** Separate SQLite databases are used for Catalog and Order. This keeps the services independent and provides persistent storage without requiring a large database system.

**Docker Compose:** The three services run in separate Linux containers. Docker Compose manages networking, service dependencies, and persistent volumes. Health checks help ensure that dependent services start after the required services become ready.

**Concurrency:** Catalog rejects stock updates that would result in negative quantities. Order handles rejected stock reductions when multiple purchases happen at the same time, preventing overselling in the tested scenarios.

**Error Handling:** The services return HTTP status codes and JSON error messages for invalid requests, missing books, insufficient stock, and service failures. HTTP timeouts prevent requests from waiting indefinitely.

## 4. Testing and Results

The system was tested using HTTP requests, the command-line client, and concurrency test scripts. Search, book information lookup, purchasing, inventory updates, and invalid book ID handling were tested successfully.

For the Catalog concurrency test, ten requests attempted to reduce a stock of three books. Three updates succeeded, seven were rejected, and the final quantity was zero. The original stock was restored after the test.

The purchase concurrency test also sent ten simultaneous requests with three books available. Three purchases succeeded and seven were rejected, confirming that stock was not oversold during the test.

The command-line client successfully performed search, info, and purchase operations. Purchasing book number 2 created order number 5 and reduced its quantity from four to three.

Recorded test results are available in the `docs` directory.

## 5. Limitations and Trade-offs

The main limitation is the lack of a distributed transaction between Catalog and Order. If stock is reduced successfully but Order fails before saving the purchase, the two databases may become inconsistent.

The system also depends on synchronous HTTP requests, so an unavailable service can prevent some operations from completing. SQLite is suitable for this small project but may become a limitation with larger workloads.

A command-line interface was used instead of a graphical interface to keep the project simple.

## 6. Future Improvements

Possible improvements include adding a recovery mechanism for failed purchases and idempotency keys to prevent duplicate orders during retries.

The system could also be extended with authentication, better logging and monitoring, a graphical interface, a more scalable database, and additional tests for service failures and recovery.

## 7. Conclusion

Bazar.com demonstrates a distributed bookstore built with three independent REST microservices. Docker Compose simplifies deployment, while SQLite provides persistent storage.

The tests confirmed that the main operations work correctly and that concurrent requests do not oversell stock in the tested scenarios. The project also highlights challenges such as service failures and maintaining consistency across separate databases.
