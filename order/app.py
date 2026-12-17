import logging
from threading import Lock
import os
import sqlite3
from pathlib import Path

import requests
from flask import Flask, jsonify, request

app = Flask(__name__)
app.logger.setLevel(logging.INFO)

CATALOG_URL = os.environ.get(
    "CATALOG_URL",
    "http://localhost:5001",
).rstrip("/")

DB_PATH = Path(
    os.environ.get(
        "ORDER_DB_PATH",
        str(Path(__file__).resolve().parent / "orders.db"),
    )
)

HTTP_TIMEOUT = (3, 15)


def get_connection():
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = get_connection()

    try:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_number INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    price REAL NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
    finally:
        connection.close()


def catalog_request(method, path, **kwargs):
    try:
        # Never automatically retry stock decrements.
        response = requests.request(
            method,
            f"{CATALOG_URL}{path}",
            timeout=HTTP_TIMEOUT,
            allow_redirects=False,
            **kwargs,
        )
    except requests.exceptions.Timeout:
        return None, (
            jsonify({
                "error": (
                    "Catalog timed out. If a stock update was sent, "
                    "the purchase outcome may be unknown. "
                    "Do not retry automatically."
                )
            }),
            504,
        )
    except requests.exceptions.RequestException:
        app.logger.exception("Catalog communication failed")

        return None, (
            jsonify({
                "error": (
                    "Catalog communication failed. "
                    "Verify the purchase outcome before retrying."
                )
            }),
            503,
        )

    try:
        data = response.json()
    except ValueError:
        return None, (
            jsonify({"error": "Catalog returned invalid JSON"}),
            502,
        )

    if response.status_code != 200:
        return None, (jsonify(data), response.status_code)

    if not isinstance(data, dict):
        return None, (
            jsonify({"error": "Catalog returned an unexpected response"}),
            502,
        )

    return data, None


@app.get("/")
def home():
    return jsonify({
        "service": "order",
        "message": "Order service is running",
    })


PRIMARY = os.getenv("PRIMARY_URL")
PEER = os.getenv("PEER_URL")
KEY = os.getenv("REPLICA_KEY")
writer = Lock()


@app.put("/internal/orders")
def replicate():
    if not PRIMARY or not KEY or request.headers.get("X-Replica-Key") != KEY:
        return jsonify(error="Forbidden"), 403
    row = request.get_json()
    db = get_connection()
    try:
        with db:
            db.execute("""
                INSERT INTO orders (id, item_number, title, price, created_at)
                VALUES (:id, :item_number, :title, :price, :created_at)
            """, row)
    except sqlite3.IntegrityError:
        return jsonify(error="Order ID conflict"), 409
    finally:
        db.close()
    return jsonify(ok=True)


@app.post("/purchase/<int:item_number>")
def purchase(item_number):
    if PRIMARY:
        try:
            response = requests.post(f"{PRIMARY}/purchase/{item_number}", timeout=(3, 32))
            return jsonify(response.json()), response.status_code
        except (requests.RequestException, ValueError):
            return jsonify(error="Purchase outcome unknown; do not retry"), 503

    # One sequencer allocates order IDs and prevents competing stock checks.
    with writer:
        return record_purchase(item_number)


def record_purchase(item_number):
    if PEER:
        try:
            requests.get(PEER + "/", timeout=2).raise_for_status()
        except requests.RequestException:
            return jsonify(error="Order replica offline"), 503
    # First verify that the book exists and is in stock.
    book, error = catalog_request("GET", f"/info/{item_number}")

    if error is not None:
        return error

    if book["quantity"] <= 0:
        return jsonify({"error": "Insufficient stock"}), 409

    # Catalog checks stock again inside its write transaction.
    updated_book, error = catalog_request(
        "PATCH",
        f"/update/{item_number}",
        json={"quantity_change": -1},
    )

    if error is not None:
        return error

    # Stock reduction and order insertion are separate transactions.
    # A failure between them requires reconciliation.
    try:
        connection = get_connection()

        try:
            with connection:
                cursor = connection.execute(
                    """
                    INSERT INTO orders (item_number, title, price)
                    VALUES (?, ?, ?)
                    """,
                    (
                        item_number,
                        updated_book["title"],
                        updated_book["price"],
                    ),
                )
                order_id = cursor.lastrowid
                if PEER:
                    row = connection.execute(
                        "SELECT * FROM orders WHERE id=?", (order_id,)
                    ).fetchone()
                    try:
                        reply = requests.put(
                            PEER + "/internal/orders", json=dict(row),
                            headers={"X-Replica-Key": KEY or ""}, timeout=5,
                        )
                        reply.raise_for_status()
                    except requests.RequestException:
                        # Keep the primary record because stock was already reduced.
                        return jsonify(error="Order replication uncertain; reconcile before retry",
                                       order_id=order_id), 503
        finally:
            connection.close()

    except sqlite3.Error:
        app.logger.exception(
            "Stock reduced but order recording failed for book %s",
            item_number,
        )

        return jsonify({
            "error": (
                "Stock was reduced but the order could not be recorded. "
                "Manual reconciliation is required; do not retry."
            )
        }), 500

    app.logger.info("bought book %s", updated_book["title"])

    return jsonify({
        "order_id": order_id,
        "item_number": item_number,
        "title": updated_book["title"],
        "price": updated_book["price"],
    }), 201


initialize_database()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002, threaded=True)