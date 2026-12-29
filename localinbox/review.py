"""Offline approval model. No network dependency and no send operation, even for the owner."""

from .api import chat_context, context_ready, envelope
from .engine import audit
from .model import now, require
from .vault import transaction


def snapshot(db, did, clock=now):
    """Pure data for testing the future trusted human review surface."""
    require(
        db.execute("SELECT value FROM settings WHERE name='profile'").fetchone()[0] == "demo",
        "simulation_only",
    )
    d = db.execute("SELECT * FROM drafts WHERE id=?", (did,)).fetchone()
    require(d and d["state"] == "draft", "not_pending")
    c = chat_context(db, d["chat"])
    context_ready(c, clock)
    require(d["created"] <= clock() < d["expires"] and c["rev"] == d["rev"], "review_expired")
    bound = envelope(c, d["body"], d["reply_to"], d["expires"])
    require(d["envelope"] == bound, "envelope_changed")
    return {
        "draft": did,
        "source": c["source"],
        "account": c["owner"],
        "network": c["kind"],
        "recipient": c["room"],
        "title": c["title"],
        "chat": d["chat"],
        "revision": d["rev"],
        "body": d["body"],
        "reply_to": d["reply_to"],
        "attachments": [],
        "expires": d["expires"],
        "bound": bound,
        "simulation_only": True,
    }


def reserve_simulation(db, shown, typed, *, clock=now):
    """Model exactly one human-approved decision. No route here from agent or desktop."""
    require(typed == "send", "approval_required")
    with transaction(db):
        current = snapshot(db, shown["draft"], clock)
        require(current == shown, "review_changed")
        conflict = db.execute(
            """SELECT 1 FROM receipts r JOIN drafts d ON d.id=r.draft
                             WHERE d.chat=? AND (r.state IN ('unknown','reserved') OR d.body=?)""",
            (current["chat"], current["body"]),
        ).fetchone()
        require(not conflict, "repeat_or_unknown")
        did = current["draft"]
        db.execute(
            "INSERT INTO receipts VALUES(?,?,?,?,?)",
            (did, "reserved", current["bound"], clock(), clock()),
        )
        db.execute("UPDATE drafts SET state='reserved' WHERE id=?", (did,))
        audit(db, "laboratory_reservation", current["source"], did)
        return did


def observe_simulation(db, did, matched, *, clock=now):
    """Uncertain results can only move forward with independent, matching synthetic evidence."""
    with transaction(db):
        row = db.execute("SELECT * FROM receipts WHERE draft=?", (did,)).fetchone()
        require(row and row["state"] in ("unknown", "reserved"), "no_open_attempt")
        state = "simulated" if matched == row["bound"] else "unknown"
        db.execute("UPDATE receipts SET state=?,updated=? WHERE draft=?", (state, clock(), did))
        db.execute("UPDATE drafts SET state=? WHERE id=?", (state, did))
        audit(db, "laboratory_observation", ref=did, result=state)
        return state
