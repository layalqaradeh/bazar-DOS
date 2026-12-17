"""Run with python tests/layal_frontend.py from the repository root."""
import logging
import os
import sys
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter

import requests
from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
logging.getLogger("werkzeug").setLevel(logging.ERROR)
servers = []


def serve(app):
    server = make_server("127.0.0.1", 0, app, threaded=True)
    servers.append(server)
    Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}"


def call(method, url, **options):
    start = perf_counter()
    result = requests.request(method, url, timeout=12, **options)
    elapsed = (perf_counter() - start) * 1000
    result.raise_for_status()
    return result, elapsed


def run(folder):
    os.environ["CATALOG_DB_PATH"] = str(Path(folder) / "books.db")
    os.environ["ORDER_DB_PATH"] = str(Path(folder) / "orders.db")
    import catalog.app as catalog
    cats = [serve(catalog.app) for _ in range(2)]
    os.environ["CATALOG_URL"] = cats[0]
    import order.app as order
    orders = [serve(order.app) for _ in range(2)]
    os.environ.update(CATALOG_URLS=",".join(cats), ORDER_URLS=",".join(orders))
    import frontend.app as front
    base = serve(front.app)
    os.environ["FRONTEND_URL"] = base
    url = base + "/info/1"

    def lookup(expected, quantity):
        result, ms = call("GET", url)
        assert result.headers["X-Cache"] == expected
        assert result.json()["quantity"] == quantity
        return ms

    rows = []
    n = 20
    for active in (False, True):
        front.enabled = active
        front.cache.clear()
        hit = "HIT" if active else "BYPASS"
        miss = "MISS" if active else "BYPASS"
        lookup(miss, 10)
        reads, buys, cold, updates, refill = [], [], [], [], []
        for i in range(n):
            reads.append(lookup(hit, 10))
            result, ms = call("POST", base + "/purchase/1")
            buys.append(ms)
            assert result.headers["X-Backend"] == orders[i % 2]
            cold.append(lookup(miss, 9))
            _, ms = call("PATCH", cats[i % 2] + "/update/1", json={"quantity_change": 1})
            updates.append(ms)
            refill.append(lookup(miss, 10))
        rows.append(list(map(mean, [reads, buys, cold, updates, refill])))

    # Check routing independently from hits that never leave the frontend.
    front.cache.clear()
    targets = [call("GET", base + "/info/" + str(i))[0].headers["X-Backend"]
               for i in (2, 3, 4, 1)]
    assert targets == targets[:2] * 2 and set(targets) == set(cats)
    timings = []
    for i in range(n):
        pair = []
        for action in ("begin", "end"):
            _, ms = call("POST", f"{base}/internal/cache/1/{action}",
                         headers={"X-Write-ID": str(i)})
            pair.append(ms)
            if action == "begin":
                lookup("BYPASS", 10)
        timings.append(sum(pair))
        lookup("MISS", 10)
    call("PATCH", cats[1] + "/update/1", json={"price": 42})
    changed, _ = call("GET", url)
    assert changed.json()["price"] == 42 and changed.headers["X-Cache"] == "MISS"
    for _ in range(2):
        missing = requests.get(base + "/info/999", timeout=5)
        assert missing.status_code == 404 and missing.headers["X-Cache"] == "MISS"
    from unittest.mock import patch
    with patch.object(catalog, "notify", side_effect=OSError):
        failed = requests.patch(cats[0] + "/update/1", json={"quantity_change": 3}, timeout=5)
        assert failed.status_code == 503
    assert call("GET", cats[0] + "/info/1")[0].json()["quantity"] == 10
    print("# Frontend measurements\n")
    print("Local threaded HTTP, two listeners per backend sharing temporary SQLite files.")
    print("No independent replication. Each mean uses 20 sequential samples in milliseconds.\n")
    print("| Operation | Cache off | Cache on |")
    print("|---|---:|---:|")
    for label, off, on in zip(["Warm lookup", "Purchase", "First lookup after purchase",
                               "Restock", "First lookup after restock"], *rows):
        print(f"| {label} | {off:.3f} | {on:.3f} |")
    print(f"\nWarm lookup latency reduction: {100*(1-rows[1][0]/rows[0][0]):.1f}%.")
    print(f"Mean begin + end HTTP time: {mean(timings):.3f} ms (standalone, excluding reads).")
    print("Both modes retain notifications. Purchases always reach the order service.")
    print("\n- PASS: price invalidation, uncached 404s and rollback on notification failure.")
    print("- PASS: round robin on both pools, stock 10 → 9 → 10, bypass during writes, misses after writes.")


if __name__ == "__main__":
    logging.disable(logging.INFO)
    with TemporaryDirectory() as folder:
        try:
            run(folder)
        finally:
            for server in servers:
                server.shutdown()
                server.server_close()
