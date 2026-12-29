"""Offline Twilio-shaped SMS replay with real transactions, outages and process reopens."""

import argparse
import importlib.metadata
import json
import os
import platform
import random
import secrets
import sys
import tempfile
import time
from datetime import UTC, datetime
from email.utils import format_datetime
from pathlib import Path

from localinbox.api import API, Policy
from localinbox.engine import poll
from localinbox.model import Fault, Source
from localinbox.sms import TWILIO, twilio
from localinbox.vault import copy_store, integrity, open_store

SRC = Source("bench", "twilio", "AC" + "f" * 32, TWILIO, ("+12025550100",))


def payload(index):
    return {
        "account_sid": SRC.owner,
        "sid": f"SM{index:032x}",
        "from": f"+1202555{101 + index % 75:04d}",
        "to": SRC.scope[0],
        "body": "Synthetic parcel sample " + str(index),
        "direction": "inbound",
        "date_sent": format_datetime(datetime.fromtimestamp(1798500000 + index, UTC)),
        "num_media": "0",
        "status": "received",
    }


class Replay:
    origin = TWILIO

    def __init__(self, rows, drop):
        self.rows = rows
        self.drop = drop

    def get(self, path):
        if "From=" in path and self.drop:
            raise Fault("connection_interrupted", retryable=True)
        return {"messages": self.rows if "To=" in path else [], "next_page_uri": None}, {}


def percentile(numbers, pct):
    return round(sorted(numbers)[max(0, (len(numbers) * pct + 99) // 100 - 1)], 3)


def run(cycles, size, interval, secure):
    start = time.monotonic()
    key = secrets.token_hex(24).encode() if secure else None
    rng = random.Random(402)
    latencies, reconnect, searches = [], [], []
    reopened, outages, repeats, worst_count = 0, 0, 0, 0
    logical = [1798700000]

    def clock():
        return logical[0]

    with tempfile.TemporaryDirectory(prefix="li-bench-") as tmp:
        home = Path(tmp).resolve()
        db = open_store(home, key=key, create=True)
        expected = set()
        for cycle in range(cycles):
            if cycle and cycle % 100 == 0:
                db.close()
                db = open_store(home, key=key)
                reopened += 1
            logical[0] += 1
            first = cycle * size
            rows = [payload(i) for i in range(max(0, first - 3), first + size)]
            expected.update(x["sid"] for x in rows)
            rows.extend(rows[:2])
            rng.shuffle(rows)
            if cycle % 41 == 11:
                before = db.execute("SELECT checkpoint FROM sources").fetchone()[0]
                try:
                    poll(
                        db,
                        SRC,
                        lambda cp, rows=rows: twilio(SRC, Replay(rows, True), cp, clock),
                        clock=clock,
                    )
                    raise AssertionError("fault was not detected")
                except Fault as exc:
                    if exc.code != "connection_interrupted":
                        raise
                checkpoint, due = db.execute("SELECT checkpoint,retry_at FROM sources").fetchone()
                if checkpoint != before:
                    raise AssertionError("checkpoint advanced on disconnect")
                outages += 1
                logical[0] = due
                db.close()
                db = open_store(home, key=key)
                reopened += 1
            tick = time.perf_counter()
            result = poll(
                db, SRC, lambda cp, rows=rows: twilio(SRC, Replay(rows, False), cp, clock), clock=clock
            )
            latency = (time.perf_counter() - tick) * 1000
            latencies.append(latency)
            if cycle % 41 == 11:
                reconnect.append(latency)
            repeats += result["duplicates"]
            count = db.execute("SELECT count(*) FROM items").fetchone()[0]
            worst_count = max(worst_count, abs(count - len(expected)))
            if cycle % 20 == 0 or cycle == cycles - 1:
                api = API(db, Policy(None, owner=True), clock)
                tick = time.perf_counter()
                search = api.call({"op": "search", "query": "parcel sample 0", "v": 1})
                searches.append((time.perf_counter() - tick) * 1000)
                if len(search["result"]["items"]) != 1:
                    raise AssertionError("search result mismatch")
            if interval and cycle + 1 < cycles:
                time.sleep(max(0, start + interval * (cycle + 1) - time.monotonic()))
        observed = {r[0] for r in db.execute("SELECT remote FROM items")}
        snapshots = copy_store(db, home / "backup", key)
        db.close()
        saved = open_store(home / "backup", key=key)
        at_rest = {r[0] for r in saved.execute("SELECT remote FROM items")}
        integrity(saved, secure)
        saved.close()
        report = {
            "runtime": platform.python_version(),
            "platform": sys.platform + "-" + platform.machine(),
            "driver": "sqlcipher3 " + importlib.metadata.version("sqlcipher3") if secure else "sqlite3",
            "transport": "synthetic Twilio GET replies, no network",
            "cycles": cycles,
            "size": size,
            "cadence_seconds": interval,
            "elapsed_seconds": round(time.monotonic() - start, 3),
            "unique_expected": len(expected),
            "distinct_found": len(observed),
            "missing": len(expected - observed),
            "unexpected": len(observed - expected),
            "largest_count_mismatch": worst_count,
            "replays_suppressed": repeats,
            "disconnects": outages,
            "database_reopens": reopened,
            "recovered_on_first_retry": len(reconnect),
            "batch_ms": {
                "p50": percentile(latencies, 50),
                "p95": percentile(latencies, 95),
                "p99": percentile(latencies, 99),
                "max": round(max(latencies), 3),
            },
            "first_retry_ms_p95": percentile(reconnect, 95) if reconnect else None,
            "search_ms_p95": percentile(searches, 95),
            "backup_items": snapshots["items"],
            "backup_mismatches": len(at_rest ^ expected),
        }
        if expected != observed or worst_count or at_rest != expected or outages != len(reconnect):
            raise RuntimeError("Fixture coverage failed")
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cycles", type=int, default=250)
    p.add_argument("--size", type=int, default=40)
    p.add_argument("--interval", type=float, default=0.0)
    p.add_argument("--encrypted", action="store_true")
    args = p.parse_args()
    if not 1 <= args.cycles <= 10000 or not 1 <= args.size <= 90 or not 0 <= args.interval <= 10:
        p.error("Use 1..10000 batches, 1..90 new rows and a 0..10 second interval.")
    os.umask(0o077)
    run(args.cycles, args.size, args.interval, args.encrypted)
