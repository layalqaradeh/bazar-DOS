"""Run with python tests/lab2.py from the repository root."""
import logging
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from unittest.mock import patch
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
    def pair(kind, **settings):
        modules = []
        urls = []
        for index in range(2):
            path = Path(folder) / f"{kind}{index}.db"
            spec = spec_from_file_location(f"{kind}{index}", Path(__file__).resolve().parents[1] / kind / "app.py")
            module = module_from_spec(spec)
            settings[kind.upper() + "_DB_PATH"] = str(path)
            settings["REPLICA_KEY"] = "isolated-test"
            with patch.dict(os.environ, settings):
                spec.loader.exec_module(module)
            module.PEER = module.PRIMARY = None
            modules.append(module)
            urls.append(serve(module.app))
        modules[0].PEER = urls[1]
        modules[1].PRIMARY = urls[0]
        return modules, urls

    catalogs, cats = pair("catalog")
    replicas, orders = pair("order", CATALOG_URL=cats[0])
    os.environ.update(CATALOG_URLS=",".join(cats), ORDER_URLS=",".join(orders))
    import frontend.app as front
    base = serve(front.app)
    os.environ["FRONTEND_URL"] = base
    url = base + "/info/5"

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
            result, ms = call("POST", base + "/purchase/5")
            buys.append(ms)
            assert result.headers["X-Backend"] == orders[i % 2]
            cold.append(lookup(miss, 9))
            _, ms = call("PATCH", cats[i % 2] + "/update/5", json={"quantity_change": 1})
            updates.append(ms)
            refill.append(lookup(miss, 10))
        rows.append(list(map(mean, [reads, buys, cold, updates, refill])))

    # Check routing independently from hits that never leave the frontend.
    targets = [call("GET", base + "/info/" + str(i))[0].headers["X-Backend"]
               for i in (6, 7, 1, 2)]
    assert targets == targets[:2] * 2 and set(targets) == set(cats)
    timings = []
    for i in range(n):
        pair = []
        for action in ("begin", "end"):
            _, ms = call("POST", f"{base}/internal/cache/5/{action}",
                         headers={"X-Write-ID": str(i)})
            pair.append(ms)
            if action == "begin":
                lookup("BYPASS", 10)
        timings.append(sum(pair))
        lookup("MISS", 10)
    def compare(nodes, table):
        snapshots = []
        for node in nodes:
            db = sqlite3.connect(node.DB_PATH)
            try:
                snapshots.append(db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall())
            finally:
                db.close()
        assert snapshots[0] == snapshots[1], table
        return snapshots[0]

    def buy(i):
        return requests.post(base + "/purchase/5", timeout=30).status_code

    with ThreadPoolExecutor(16) as pool:
        codes = list(pool.map(buy, range(16)))
        assert codes.count(201) == 10 and codes.count(409) == 6, codes
        lookup("MISS", 0)
        def restock(i):
            return call("PATCH", cats[i % 2] + "/update/5", json={"quantity_change": 1})

        list(pool.map(restock, range(12)))
    lookup("MISS", 12)
    call("PATCH", cats[1] + "/update/5", json={"price": 42})
    result, _ = call("GET", url)
    assert result.json()["price"] == 42 and result.headers["X-Cache"] == "MISS"
    assert len(compare(catalogs, "books")) == 7
    assert len(compare(replicas, "orders")) == 2*n + 10
    print("# Replicated Lab 2 measurements\n")
    print("Local threaded HTTP, five listeners and four independent temporary SQLite files.")
    print("Each mean uses 20 sequential samples in milliseconds.\n")
    print("| Operation | Cache off | Cache on |")
    print("|---|---:|---:|")
    for label, off, on in zip(["Warm lookup", "Purchase", "First lookup after purchase",
                               "Restock", "First lookup after restock"], *rows):
        print(f"| {label} | {off:.3f} | {on:.3f} |")
    print(f"\nWarm lookup latency reduction: {100*(1-rows[1][0]/rows[0][0]):.1f}%.")
    print(f"Mean begin + end HTTP time: {mean(timings):.3f} ms (standalone, excluding reads).")
    print("Both modes retain notifications. Purchases always reach the order service.")
    print("PASS: 16 concurrent purchases on 10 copies: 10 accepted, 6 conflicts, stock 0.")
    print("PASS: 12 concurrent restocks across both catalogs, final quantity 12, price update 42.")
    print("PASS: both catalogs match all 7 rows and both order logs match all 50 rows, including timestamps.")
    print("PASS: round robin on both pools, stock 10 → 9 → 10, bypass during writes, misses after writes.")


if __name__ == "__main__":
    logging.disable(logging.INFO)
    with TemporaryDirectory() as folder:
        try:
            run(folder)
        finally:
            for server in servers:
                server.shutdown()
                server.server_close()
