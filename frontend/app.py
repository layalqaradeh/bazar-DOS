import os

import requests
from flask import Flask, jsonify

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


@app.get("/search/<topic>")
def search(topic):
    # Encode the topic before placing it in the downstream URL.
    encoded_topic = requests.utils.quote(topic, safe="")

    app.logger.info("Search requested: %s", topic)

    return forward_request(
        "GET",
        f"{CATALOG_URL}/search/{encoded_topic}",
        "Catalog",
    )


@app.get("/info/<int:item_number>")
def info(item_number):
    app.logger.info("Book information requested: %s", item_number)

    return forward_request(
        "GET",
        f"{CATALOG_URL}/info/{item_number}",
        "Catalog",
    )


@app.post("/purchase/<int:item_number>")
def purchase(item_number):
    app.logger.info("Purchase requested: %s", item_number)

    return forward_request(
        "POST",
        f"{ORDER_URL}/purchase/{item_number}",
        "Order",
    )


if __name__ == "__main__":
    import logging

    app.logger.setLevel(logging.INFO)
    app.run(host="0.0.0.0", port=5000, threaded=True)