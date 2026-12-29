"""One reproducible synthetic inbox. All input is packaged locally."""

import hashlib
import hmac
import secrets
from pathlib import Path

from . import business, matrix, sms
from .engine import poll
from .model import Source, require, strict_json

ROOT = Path(__file__).resolve().parent.parent / "fixtures"
SOURCES = (
    Source("business-sms", "twilio", "AC" + "a" * 32, sms.TWILIO, ("+12025550100",)),
    Source("phone", "smsgate", "fixture-android", "https://device.invalid", ("+12025550199", "1")),
    Source(
        "rooms",
        "matrix",
        "@self:fixture.invalid",
        "https://matrix.invalid",
        tuple(f"!room{index}:fixture.invalid" for index in range(4)),
    ),
    Source("orders", "whatsapp-business", "10000000001", business.ORIGIN, ("300000003",)),
    Source("workshop", "messenger-page", "100010001", business.ORIGIN, ("100010001",)),
)


class Files:
    def __init__(self, src):
        self.src = src
        self.origin = src.origin

    def get(self, path):
        if self.src.kind == "twilio":
            return (
                strict_json((ROOT / "sms.json").read_bytes())
                if "To=" in path
                else {"messages": [], "next_page_uri": None}
            ), {}
        if self.src.kind == "smsgate":
            rows = strict_json((ROOT / "android.json").read_bytes())
            return rows, {"x-total-count": str(len(rows))}
        if path.endswith("/whoami"):
            return {"user_id": self.src.owner}, {}
        require(path.startswith(matrix.BASE + "/sync?"), "bad_fixture")
        return strict_json((ROOT / "matrix.json").read_bytes()), {}


def seed(db):
    require(
        db.execute("SELECT value FROM settings WHERE name='profile'").fetchone()[0] == "demo",
        "demo_only",
    )
    result = []
    for source in SOURCES:

        def fetch(cursor, src=source):
            fixture = Files(src)
            if src.kind == "twilio":
                return sms.twilio(src, fixture, cursor)
            if src.kind == "smsgate":
                return sms.smsgate(src, fixture, cursor)
            if src.kind == "matrix":
                return matrix.sync(db, src, fixture, cursor)
            body = (
                ROOT / ("business.json" if src.kind == "whatsapp-business" else "page.json")
            ).read_bytes()
            key = secrets.token_bytes(32)
            signature = "sha256=" + hmac.new(key, body, hashlib.sha256).hexdigest()
            return business.receive(src, body, signature, key)

        result.append(poll(db, source, fetch, resume=True))
    return {"synthetic": True, "batches": result, "outbound": "disabled"}
