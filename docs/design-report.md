# Bazar.com — Design Report

## 1. Introduction

Bazar.com is a small online bookstore developed for the Distributed and Operating Systems (DOS) course. The main goal of this project is to build a distributed application using independent services that communicate over a network.

The system allows users to search for books, view book information, and purchase books. It also manages book quantities and saves purchase records. The project uses Python, Flask, SQLite, Docker, and REST APIs.

## 2. System Architecture

The system is divided into three main microservices: Frontend, Catalog, and Order. Each service has a specific responsibility and communicates with the other services using HTTP requests.

**Frontend Service (Port 5000)**

The Frontend service receives requests from the command-line client. It forwards search and information requests to the Catalog service and purchase requests to the Order service. It also returns the results and error messages to the client.

**Catalog Service (Port 5001)**

The Catalog service manages the book database. It stores book titles, topics, prices, and available quantities. It supports searching for books, retrieving book information, and updating prices or stock quantities.

The Catalog service uses SQLite to store its data persistently.

**Order Service (Port 5002)**

The Order service is responsible for processing purchases. When a purchase request is received, it checks the book information through the Catalog service and requests a stock reduction.

If the stock update succeeds, the Order service saves the purchase in its own SQLite database and returns the order information.

The Order service does not access the Catalog database directly.

**Communication Flow**

The client sends requests to the Frontend service. For search and information requests, the Frontend communicates with Catalog. For purchases, the Frontend communicates with Order, and Order communicates with Catalog to check and update inventory.

All communication between services uses HTTP REST APIs.

## 3. Implementation and Design Decisions

**Python and Flask**

Python was used because it is easy to develop and test. Flask was selected to implement REST APIs without adding unnecessary complexity.

**SQLite Database**

SQLite was chosen because the project is small and does not require a large database system. It provides persistent storage for books and orders.

Catalog and Order use separate SQLite databases to keep the services independent.

**Docker Compose**

Docker Compose is used to run the three services in separate Linux containers. It also manages service configuration, networking, and persistent storage volumes.

Health checks are used to verify that services are ready before dependent services start.

**Concurrency Handling**

The system must handle multiple requests at the same time without allowing invalid stock quantities.

The Catalog service rejects stock updates that would make the quantity negative. This is important when multiple users try to purchase the same book simultaneously.

The Order service also handles cases where a stock update is rejected because another request has already purchased the remaining copies.

**Error Handling**

The services return HTTP status codes and JSON error messages for invalid requests, missing books, insufficient stock, and communication problems.

Timeouts are used for requests between services to avoid waiting indefinitely.

## 4. Testing and Results

The system was tested using HTTP requests, the command-line client, and concurrency test scripts.

The main tests included:

- Searching for books by topic.
- Retrieving book information.
- Purchasing a book and checking that the stock decreases.
- Requesting information for a book that does not exist.
- Sending multiple purchase requests at the same time.
- Sending multiple Catalog stock updates at the same time.
- Running the command-line client against the Frontend service.

For the Catalog concurrency test, the stock was temporarily set to three copies and ten update requests were sent concurrently. Three requests succeeded and seven were rejected. The final stock was zero, and the original quantity was restored after the test.

The purchase concurrency test produced similar results. Three purchases succeeded and seven were rejected, showing that the system prevented overselling during the test.

The command-line client was also tested successfully. A purchase of book number 2 created order number 5 and reduced its stock from four copies to three.

The recorded test outputs are available in the `docs` directory.

## 5. Limitations and Trade-offs

One limitation is that the system does not use a distributed transaction across the Catalog and Order services.

For example, the Catalog service may successfully reduce the stock, but the Order service could fail before saving the purchase record. This could cause inconsistent data between the two services.

Another limitation is that the services use synchronous HTTP communication. If a required service becomes unavailable, some operations cannot be completed.

SQLite is suitable for this small project, but it may not be the best choice for a larger system with many concurrent users and a high number of transactions.

The project also uses a command-line interface instead of a graphical user interface to keep the implementation simple.

## 6. Future Improvements

The system could be improved by adding a recovery mechanism for purchases that fail between the stock update and order recording.

Idempotency keys could also help prevent duplicate purchases when requests are retried.

Other possible improvements include adding authentication, improving logging and monitoring, creating a graphical user interface, and using a more scalable database for larger workloads.

Additional automated tests could be added to cover service failures and recovery scenarios.

## 7. Conclusion

Bazar.com demonstrates how a small distributed application can be implemented using independent REST microservices.

The project separates book management, order processing, and client communication into different services. Docker Compose makes it easier to deploy and run the system, while SQLite provides persistent storage.

The tests showed that the main operations work correctly and that the system prevents overselling in the tested concurrent request scenarios.

The project also demonstrates some challenges of distributed systems, especially communication failures and maintaining consistency between independent services.
