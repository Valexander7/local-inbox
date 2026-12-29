"""Equivalent, individually scored synthetic streams through every supported input parser."""

import hashlib
import hmac
import json
import secrets
import tempfile
import time
from pathlib import Path

from localinbox import business, matrix, sms
from localinbox.demo import SOURCES
from localinbox.engine import poll
from localinbox.model import Fault
from localinbox.vault import open_store
from tools.exercise import payload, percentile


class Provider:
    def __init__(self, src, data):
        self.src = src
        self.origin = src.origin
        self.data = data

    def get(self, path):
        if self.src.kind == "twilio":
            return {"messages": [self.data] if "To=" in path else [], "next_page_uri": None}, {}
        if self.src.kind == "smsgate":
            return [self.data], {"x-total-count": "1"}
        if path.endswith("/whoami"):
            return {"user_id": self.src.owner}, {}
        return self.data, {}


def synthetic(db, src, n, label, key, clock):
    when = 1798537000 + n
    if src.kind == "twilio":
        reader = Provider(src, {**payload(n), "account_sid": src.owner, "body": label})
        return lambda cursor: sms.twilio(src, reader, cursor, clock)
    if src.kind == "smsgate":
        obj = {
            "id": "test-" + str(n),
            "type": "SMS",
            "sender": "+12025550117",
            "recipient": src.scope[0],
            "simNumber": int(src.scope[1]),
            "createdAt": "2026-12-29T09:00:00Z",
            "contentPreview": label,
        }
        return lambda cursor: sms.smsgate(src, Provider(src, obj), cursor)
    if src.kind == "matrix":
        evt = {
            "type": "m.room.message",
            "sender": "@fixture:fixture.invalid",
            "event_id": "$synthetic" + str(n),
            "origin_server_ts": when * 1000,
            "content": {"msgtype": "m.text", "body": label},
        }
        rooms = {r: {"timeline": {"events": [evt] if r == src.scope[0] else []}} for r in src.scope}
        obj = {"next_batch": "cursor" + str(n), "rooms": {"join": rooms}}
        return lambda cursor: matrix.sync(db, src, Provider(src, obj), cursor)
    if src.kind == "messenger-page":
        row = {
            "sender": {"id": "100090009"},
            "recipient": {"id": src.owner},
            "timestamp": when * 1000,
            "message": {"mid": f"m_{n}", "text": label},
        }
        obj = {"object": "page", "entry": [{"id": src.owner, "messaging": [row]}]}
    else:
        val = {
            "messaging_product": "whatsapp",
            "metadata": {"phone_number_id": src.scope[0]},
            "messages": [
                {
                    "id": f"wamid.sim.{n}",
                    "from_user_id": "ZZ.100090009",
                    "type": "text",
                    "text": {"body": label},
                    "timestamp": str(when),
                }
            ],
        }
        obj = {
            "object": "whatsapp_business_account",
            "entry": [{"id": src.owner, "changes": [{"field": "messages", "value": val}]}],
        }
    raw = json.dumps(obj).encode()
    signature = "sha256=" + hmac.new(key, raw, hashlib.sha256).hexdigest()
    return lambda _: business.receive(src, raw, signature, key)


def run():
    result = []
    for src in SOURCES:
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve()
            secret = secrets.token_hex().encode()
            db = open_store(home, create=True, key=secret)
            ticks = [1798700000]

            def clock(ticks=ticks):
                return ticks[0]

            def drop(_):
                raise Fault("connection_interrupted", retryable=True)

            tried = 0
            recoveries = 0
            timings = []
            repeated = 0
            labels = [f"Fixture sample {n}" for n in range(1, 101)]
            try:
                for n, label in enumerate(labels, 1):
                    ticks[0] += 1
                    reopen = n % 20 == 0
                    if reopen:
                        tried += 1
                        before = db.execute("SELECT checkpoint FROM sources").fetchone()[0]
                        try:
                            poll(db, src, drop, clock=clock)
                        except Fault as exc:
                            if exc.code != "connection_interrupted":
                                raise
                        db.close()
                        db = open_store(home, key=secret)
                        current, retry = db.execute(
                            "SELECT checkpoint,retry_at FROM sources"
                        ).fetchone()
                        if current != before or not retry:
                            raise RuntimeError("Unrecoverable checkpoint")
                        ticks[0] = retry
                    fetch = synthetic(db, src, n, label, secret, clock)
                    start = time.perf_counter()
                    applied = poll(db, src, fetch, clock=clock)
                    timings.append((time.perf_counter() - start) * 1000)
                    if applied["changed"] != 1:
                        raise RuntimeError("Missed observation")
                    if reopen:
                        recoveries += 1
                    replay = poll(db, src, fetch, clock=clock)
                    repeated += replay["duplicates"]
                rows = [r[0] for r in db.execute("SELECT body FROM items")]
                missing = len(set(labels) - set(rows))
                extra = len(set(rows) - set(labels))
                if missing or extra or len(rows) != 100 or repeated != 100 or recoveries != tried:
                    raise RuntimeError("Reference mismatch")
                result.append(
                    {
                        "reader": src.kind,
                        "observed": len(rows),
                        "expected": len(labels),
                        "unexpected": extra,
                        "missing": missing,
                        "replays_suppressed": repeated,
                        "forced_interruptions": tried,
                        "recovered": recoveries,
                        "batch_p50_ms": percentile(timings, 50),
                        "batch_p95_ms": percentile(timings, 95),
                    }
                )
            finally:
                db.close()
    print(
        json.dumps(
            {
                "scope": "Synthetic parsing and commit only. Forced interruptions at the reader boundary.",
                "readers": result,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    run()
