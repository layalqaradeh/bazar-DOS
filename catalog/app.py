import json
import urllib.error
import uuid
import urllib.request
import os
import sqlite3
from pathlib import Path

from flask import Flask, jsonify, request

app = Flask(__name__)

# Use the configured database path in Docker, or a local file by default.
DB_PATH = Path(
    os.environ.get(
        "CATALOG_DB_PATH",
        str(Path(__file__).resolve().parent / "catalog.db"),
    )
)


def get_connection():
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    books = [
        (
            1,
            "How to get a good grade in DOS in 40 minutes a day.",
            "distributed systems",
            10,
            40,
        ),
        (
            2,
            "RPCs for Noobs.",
            "distributed systems",
            5,
            50,
        ),
        (
            3,
            "Xen and the Art of Surviving Undergraduate School.",
            "undergraduate school",
            8,
            35,
        ),
        (
            4,
            "Cooking for the Impatient Undergrad.",
            "undergraduate school",
            6,
            30,
        ),
        (5, "How to finish Project 3 on time", "undergraduate school", 10, 30),
        (6, "Why theory classes are so hard.", "undergraduate school", 10, 30),
        (7, "Spring in the Pioneer Valley", "spring", 10, 30),
    ]

    connection = get_connection()

    try:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS books (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    quantity INTEGER NOT NULL CHECK (quantity >= 0),
                    price REAL NOT NULL CHECK (price >= 0)
                )
            """)

            # Preserve saved prices and quantities when restarting.
            connection.executemany("""
                INSERT OR IGNORE INTO books
                    (id, title, topic, quantity, price)
                VALUES (?, ?, ?, ?, ?)
            """, books)
    finally:
        connection.close()


@app.get("/")
def home():
    return jsonify({
        "service": "catalog",
        "message": "Catalog service is running",
    })


@app.get("/search/<topic>")
def search(topic):
    connection = get_connection()

    try:
        books = connection.execute(
            """
            SELECT id, title
            FROM books
            WHERE topic = ? COLLATE NOCASE
            ORDER BY id
            """,
            (topic,),
        ).fetchall()
    finally:
        connection.close()

    return jsonify([dict(book) for book in books])


@app.get("/info/<int:item_number>")
def info(item_number):
    connection = get_connection()

    try:
        if PEER:
            # Avoid reading the previous primary value after the peer commits.
            connection.execute("BEGIN IMMEDIATE")
        book = connection.execute(
            """
            SELECT id, title, topic, quantity, price
            FROM books
            WHERE id = ?
            """,
            (item_number,),
        ).fetchone()
    finally:
        connection.close()

    if book is None:
        return jsonify({"error": "Book not found"}), 404

    return jsonify(dict(book))


def notify(item, token, action):
    base = os.getenv("FRONTEND_URL", "http://127.0.0.1:5000").rstrip("/")
    req = urllib.request.Request(
        f"{base}/internal/cache/{item}/{action}", method="POST",
        headers={"X-Write-ID": token},
    )
    with urllib.request.urlopen(req, timeout=3) as response:
        if response.status != 204:
            raise OSError("Cache did not acknowledge notification")


PRIMARY = os.getenv("PRIMARY_URL")
PEER = os.getenv("PEER_URL")
KEY = os.getenv("REPLICA_KEY")


def send_json(url, method, data):
    req = urllib.request.Request(
        url, data=json.dumps(data).encode(), method=method,
        headers={"Content-Type": "application/json", "X-Replica-Key": KEY or ""},
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            return jsonify(json.load(response)), response.status
    except urllib.error.HTTPError as exc:
        return jsonify(error="Catalog rejected write"), exc.code
    except (OSError, ValueError):
        return jsonify(error="Catalog unavailable; verify outcome before retry"), 503


@app.put("/internal/books/<int:item>")
def replicate(item):
    if not PRIMARY or not KEY or request.headers.get("X-Replica-Key") != KEY:
        return jsonify(error="Forbidden"), 403
    data = request.get_json()
    db = get_connection()
    try:
        with db:
            # The primary holds its write lock and the cache fence until ACK.
            cursor = db.execute(
                "UPDATE books SET quantity=?, price=? WHERE id=? AND quantity=? AND price=?",
                (data["quantity"], data["price"], item, data["old_quantity"], data["old_price"]),
            )
            if not cursor.rowcount:
                return jsonify(error="Replica state mismatch"), 409
    finally:
        db.close()
    return jsonify(ok=True)


@app.patch("/update/<int:item_number>")
def update(item_number):
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "error": "Send a non-empty JSON object"
        }), 400

    if PRIMARY:
        return send_json(f"{PRIMARY}/update/{item_number}", "PATCH", data)

    allowed_fields = {"price", "quantity_change"}

    if not set(data).issubset(allowed_fields):
        return jsonify({
            "error": "Unsupported update field"
        }), 400

    if "price" in data:
        price = data["price"]

        if (
            isinstance(price, bool)
            or not isinstance(price, (int, float))
            or not (0 <= price < float("inf"))
        ):
            return jsonify({
                "error": "Price must be a finite non-negative number"
            }), 400

    # Positive values restock; negative values reduce stock.
    quantity_change = data.get("quantity_change", 0)

    if (
        isinstance(quantity_change, bool)
        or not isinstance(quantity_change, int)
    ):
        return jsonify({
            "error": "quantity_change must be an integer"
        }), 400

    token = uuid.uuid4().hex
    started = False
    connection = get_connection()

    try:
        with connection:
            # Serialize stock updates to prevent concurrent overselling.
            connection.execute("BEGIN IMMEDIATE")

            book = connection.execute(
                "SELECT * FROM books WHERE id = ?",
                (item_number,),
            ).fetchone()

            if book is None:
                return jsonify({"error": "Book not found"}), 404

            new_quantity = book["quantity"] + quantity_change

            if new_quantity < 0:
                return jsonify({
                    "error": "Insufficient stock"
                }), 409

            # SQLite INTEGER values must fit in a signed 64-bit integer.
            if new_quantity > 9223372036854775807:
                return jsonify({
                    "error": "Resulting quantity is too large"
                }), 400

            try:
                notify(item_number, token, "begin")
                started = True
            except OSError:
                return jsonify(error="Cache invalidation failed"), 503

            new_price = data.get("price", book["price"])

            connection.execute(
                """
                UPDATE books
                SET price = ?, quantity = ?
                WHERE id = ?
                """,
                (new_price, new_quantity, item_number),
            )

            if PEER:
                _, status = send_json(f"{PEER}/internal/books/{item_number}", "PUT", {
                    "quantity": new_quantity, "price": new_price,
                    "old_quantity": book["quantity"], "old_price": book["price"],
                })
                if status != 200:
                    connection.rollback()
                    return jsonify(error="Replica not confirmed; check both databases"), 503

            updated_book = connection.execute(
                "SELECT * FROM books WHERE id = ?",
                (item_number,),
            ).fetchone()
    finally:
        connection.close()
        if started:
            try:
                notify(item_number, token, "end")
            except OSError:
                # The frontend safely bypasses this entry until recovery.
                app.logger.exception("Cache release failed for %s", item_number)

    return jsonify(dict(updated_book))


initialize_database()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, threaded=True)