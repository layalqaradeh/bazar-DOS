import os

import requests
from flask import Flask, jsonify, request
from threading import Lock
from itertools import cycle

app = Flask(__name__)

# Local defaults; Docker Compose will supply container addresses.
CATALOG_URL = os.environ.get(
    "CATALOG_URL",
    "http://localhost:5001",
).rstrip("/")

ORDER_URL = os.environ.get(
    "ORDER_URL",
    "http://localhost:5002",
).rstrip("/")

# Connection timeout and response timeout, in seconds.
HTTP_TIMEOUT = (5, 40)


def pool(name, default):
    return cycle([u.strip().rstrip("/") for u in os.getenv(name, default).split(",") if u.strip()] or [default])


catalogs = pool("CATALOG_URLS", CATALOG_URL)
orders = pool("ORDER_URLS", ORDER_URL)
lock = Lock()
cache = {}
pending = {}
generation = 0
enabled = os.getenv("CACHE_ENABLED", "1") == "1"


@app.post("/internal/cache/<int:item>/<action>")
def invalidate(item, action):
    global generation
    token = request.headers.get("X-Write-ID")
    if not token or action not in ("begin", "end"):
        return jsonify(error="Invalid write notification"), 400
    with lock:
        generation += 1
        cache.pop(item, None)
        if action == "begin":
            pending.setdefault(item, set()).add(token)
        elif item in pending:
            pending[item].discard(token)
            if not pending[item]:
                del pending[item]
    return "", 204


def forward_request(method, url, service_name):
    try:
        # Do not automatically retry requests, especially purchases.
        response = requests.request(
            method=method,
            url=url,
            timeout=HTTP_TIMEOUT,
            allow_redirects=False,
        )
    except requests.exceptions.Timeout:
        return jsonify({
            "error": (
                f"{service_name} request timed out. "
                "For purchases, the outcome may be unknown; "
                "do not retry automatically."
            )
        }), 504
    except requests.exceptions.ConnectionError:
        return jsonify({
            "error": (
                f"Could not communicate with {service_name}. "
                "For purchases, verify the outcome before retrying."
            )
        }), 503
    except requests.exceptions.RequestException:
        app.logger.exception("Request to %s failed", service_name)

        return jsonify({
            "error": f"Request to {service_name} failed"
        }), 502

    try:
        data = response.json()
    except ValueError:
        return jsonify({
            "error": f"{service_name} returned invalid JSON"
        }), 502

    return jsonify(data), response.status_code


@app.get("/")
def home():
    return jsonify({
        "service": "frontend",
        "message": "Frontend service is running",
    })


def route_to(pool, path, service, method="GET"):
    with lock:
        base = next(pool)
    response, status = forward_request(method, base + path, service)
    response.headers["X-Backend"] = base
    return response, status


@app.get("/search/<topic>")
def search(topic):
    return route_to(catalogs, "/search/" + requests.utils.quote(topic, safe=""), "Catalog")


@app.get("/info/<int:item_number>")
def info(item_number):
    with lock:
        version = generation
        use_cache = enabled and item_number not in pending
        if use_cache and item_number in cache:
            return jsonify(cache[item_number]), 200, {"X-Cache": "HIT"}

    response, status = route_to(catalogs, f"/info/{item_number}", "Catalog")
    response.headers["X-Cache"] = "MISS" if use_cache else "BYPASS"
    with lock:
        # A lookup started before a write must never refill the cache afterwards.
        if use_cache and status == 200 and generation == version:
            cache[item_number] = response.get_json()
    return response, status


@app.post("/purchase/<int:item_number>")
def purchase(item_number):
    return route_to(orders, f"/purchase/{item_number}", "Order", "POST")


if __name__ == "__main__":
    import logging

    app.logger.setLevel(logging.INFO)
    app.run(host="0.0.0.0", port=5000, threaded=True)