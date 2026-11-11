from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import requests

FRONTEND_URL = "http://localhost:5000"
CATALOG_URL = "http://localhost:5001"

BOOK_ID = 2
TEST_STOCK = 3
REQUEST_COUNT = 10


def get_quantity():
    response = requests.get(
        f"{CATALOG_URL}/info/{BOOK_ID}",
        timeout=15,
    )
    response.raise_for_status()
    return response.json()["quantity"]


def change_stock(amount):
    response = requests.patch(
        f"{CATALOG_URL}/update/{BOOK_ID}",
        json={"quantity_change": amount},
        timeout=30,
    )
    response.raise_for_status()


def main():
    original_quantity = get_quantity()
    print(f"Original quantity: {original_quantity}")

    try:
        change_stock(TEST_STOCK - original_quantity)
        print(f"Test stock: {TEST_STOCK}")

        barrier = Barrier(REQUEST_COUNT)

        def purchase(_):
            barrier.wait(timeout=15)

            # Send each purchase once; do not retry.
            response = requests.post(
                f"{FRONTEND_URL}/purchase/{BOOK_ID}",
                timeout=60,
            )

            return response.status_code, response.json()

        with ThreadPoolExecutor(max_workers=REQUEST_COUNT) as executor:
            results = list(
                executor.map(purchase, range(REQUEST_COUNT))
            )

        counts = Counter(status for status, _ in results)
        successful_orders = [
            data for status, data in results if status == 201
        ]
        order_ids = [
            order["order_id"] for order in successful_orders
        ]
        final_quantity = get_quantity()

        print(f"Concurrent purchase requests: {REQUEST_COUNT}")
        print(f"Successful purchases (201): {counts[201]}")
        print(f"Rejected purchases (409): {counts[409]}")
        print(f"Successful order IDs: {order_ids}")
        print(f"Final quantity: {final_quantity}")

        if (
            counts[201] != TEST_STOCK
            or counts[409] != REQUEST_COUNT - TEST_STOCK
            or final_quantity != 0
            or len(set(order_ids)) != TEST_STOCK
        ):
            raise AssertionError(
                f"Unexpected results: {dict(counts)}"
            )

        print("PASS: concurrent purchases did not oversell stock.")

    finally:
        current_quantity = get_quantity()
        change_stock(original_quantity - current_quantity)

        restored_quantity = get_quantity()
        print(f"Restored quantity: {restored_quantity}")

        if restored_quantity != original_quantity:
            raise AssertionError("Original stock was not restored.")


if __name__ == "__main__":
    main()