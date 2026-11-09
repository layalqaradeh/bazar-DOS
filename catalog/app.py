import sqlite3
from pathlib import Path

from flask import Flask, jsonify

app = Flask(__name__)

# Keep the database beside this service's code.
DB_PATH = Path(__file__).resolve().parent / "catalog.db"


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

            # Existing books keep their saved prices and quantities.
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


initialize_database()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, threaded=True)