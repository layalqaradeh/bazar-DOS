import argparse
import os
import sys
from urllib.parse import quote

import requests


def send_request(base_url, operation, value):
    if operation == "search":
        path = f"/search/{quote(value, safe='')}"
    else:
        path = f"/{operation}/{value}"

    url = base_url.rstrip("/") + path

    try:
        if operation == "purchase":
            # Send once: retrying a purchase could buy another copy.
            response = requests.post(url, timeout=15)
        else:
            response = requests.get(url, timeout=15)
    except requests.exceptions.Timeout:
        if operation == "purchase":
            print(
                "Purchase result unknown: the request timed out. "
                "Do not retry automatically.",
                file=sys.stderr,
            )
        else:
            print("Error: the service timed out.", file=sys.stderr)
        return 1
    except requests.exceptions.ConnectionError:
        print(
            "Connection failed. For purchases, verify the outcome "
            "before retrying.",
            file=sys.stderr,
        )
        return 1
    except requests.exceptions.RequestException as error:
        print(f"Request failed: {error}", file=sys.stderr)
        return 1

    try:
        data = response.json()
    except ValueError:
        print("Error: the service returned invalid JSON.", file=sys.stderr)
        return 1

    if not response.ok:
        message = (
            data.get("error", data)
            if isinstance(data, dict)
            else data
        )
        print(
            f"Error ({response.status_code}): {message}",
            file=sys.stderr,
        )
        return 1

    if operation == "search":
        if not isinstance(data, list):
            print("Error: expected a list of books.", file=sys.stderr)
            return 1

        print(f"Search results for: {value}")

        if not data:
            print("No matching books.")
            return 0

        for book in data:
            print(f"  [{book['id']}] {book['title']}")

    elif operation == "info":
        print(f"Book number: {data['id']}")
        print(f"Title: {data['title']}")
        print(f"Topic: {data['topic']}")
        print(f"Price: {data['price']}")
        print(f"In stock: {data['quantity']}")

    else:
        print(f"bought book {data['title']}")

        if "order_id" in data:
            print(f"Order number: {data['order_id']}")

    return 0


def main():
    parser = argparse.ArgumentParser(description="Bazar.com client")

    parser.add_argument(
        "--base-url",
        default=os.environ.get(
            "FRONTEND_URL",
            "http://localhost:5000",
        ),
        help="Frontend URL; defaults to http://localhost:5000",
    )

    commands = parser.add_subparsers(dest="operation", required=True)

    search_parser = commands.add_parser("search")
    search_parser.add_argument("topic")

    info_parser = commands.add_parser("info")
    info_parser.add_argument("item_number", type=int)

    purchase_parser = commands.add_parser("purchase")
    purchase_parser.add_argument("item_number", type=int)

    args = parser.parse_args()

    if args.operation == "search":
        value = args.topic
    else:
        if args.item_number < 1:
            parser.error("item_number must be positive.")
        value = args.item_number

    return send_request(args.base_url, args.operation, value)


if __name__ == "__main__":
    sys.exit(main())