import logging
import os
import sqlite3
from pathlib import Path

import requests
from flask import Flask, jsonify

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


@app.post("/purchase/<int:item_number>")
def purchase(item_number):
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