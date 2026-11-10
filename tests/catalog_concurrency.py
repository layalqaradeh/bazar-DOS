from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import requests

BASE_URL = "http://localhost:5001"
BOOK_ID = 2
TEST_STOCK = 3
REQUEST_COUNT = 10


def get_book():
    response = requests.get(
        f"{BASE_URL}/info/{BOOK_ID}",
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def change_stock(amount):
    response = requests.patch(
        f"{BASE_URL}/update/{BOOK_ID}",
        json={"quantity_change": amount},
        timeout=30,
    )
    response.raise_for_status()


def main():
    original_quantity = get_book()["quantity"]
    print(f"Original quantity: {original_quantity}")

    try:
        # Set up a known stock level before starting concurrent requests.
        change_stock(TEST_STOCK - original_quantity)
        print(f"Test stock: {TEST_STOCK}")

        barrier = Barrier(REQUEST_COUNT)

        def decrement_stock(_):
            barrier.wait(timeout=15)

            response = requests.patch(
                f"{BASE_URL}/update/{BOOK_ID}",
                json={"quantity_change": -1},
                timeout=30,
            )
            return response.status_code

        with ThreadPoolExecutor(max_workers=REQUEST_COUNT) as executor:
            statuses = list(
                executor.map(decrement_stock, range(REQUEST_COUNT))
            )

        counts = Counter(statuses)
        final_quantity = get_book()["quantity"]

        print(f"Concurrent requests: {REQUEST_COUNT}")
        print(f"Successful updates (200): {counts[200]}")
        print(f"Rejected updates (409): {counts[409]}")
        print(f"Final quantity: {final_quantity}")

        if (
            counts[200] != TEST_STOCK
            or counts[409] != REQUEST_COUNT - TEST_STOCK
            or final_quantity != 0
        ):
            raise AssertionError(
                f"Unexpected results: statuses={dict(counts)}, "
                f"quantity={final_quantity}"
            )

        print("PASS: concurrent updates did not oversell stock.")

    finally:
        # Restore the quantity saved before the test.
        current_quantity = get_book()["quantity"]
        change_stock(original_quantity - current_quantity)
        restored_quantity = get_book()["quantity"]

        print(f"Restored quantity: {restored_quantity}")

        if restored_quantity != original_quantity:
            raise AssertionError("Original stock was not restored.")


if __name__ == "__main__":
    main()