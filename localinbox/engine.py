"""Atomic event application and durable retry checkpoints, independent of the transports."""

import random
import time

from .model import SENSITIVE, Batch, Event, Fault, canonical, digest, normalized, now, require, text
from .vault import transaction


def audit(db, action, source=None, ref=None, result="ok"):
    db.execute(
        "INSERT INTO audit(at,action,source,ref,result) VALUES(?,?,?,?,?)",
        (now(), action, source, ref, result),
    )


def register(db, source):
    with transaction(db):
        row = db.execute("SELECT * FROM sources WHERE name=?", (source.name,)).fetchone()
        if row is None:
            require(
                not db.execute("SELECT 1 FROM sources WHERE binding=?", (source.binding,)).fetchone(),
                "duplicate_source",
            )
            db.execute(
                "INSERT INTO sources(name,kind,owner,binding) VALUES(?,?,?,?)",
                (source.name, source.kind, source.owner, source.binding),
            )
            audit(db, "register", source.name)
        else:
            require(source.binding == row["binding"], "source_mismatch")
        return dict(db.execute("SELECT * FROM sources WHERE name=?", (source.name,)).fetchone())


def thread_id(source, room):
    return "c_" + digest(source.binding, room)[:32]


def changed(db, chat, item, kind):
    seq = db.execute("INSERT INTO changes(chat,item,kind) VALUES(?,?,?)", (chat, item, kind)).lastrowid
    db.execute("UPDATE chats SET rev=? WHERE id=?", (seq, chat))
    db.execute("UPDATE drafts SET state='stale' WHERE chat=? AND state='draft'", (chat,))


def apply_event(db, source, event):
    require(isinstance(event, Event))
    chat = thread_id(source, event.room)
    db.execute(
        "INSERT OR IGNORE INTO chats(id,source,room,title,handling) VALUES(?,?,?,?,?)",
        (chat, source.name, event.room, event.title, event.handling),
    )
    prev = db.execute("SELECT * FROM items WHERE chat=? AND remote=?", (chat, event.mid)).fetchone()
    when = event.ms
    if prev:
        if prev["form"] == "deleted":
            return False
        if event.form == "deleted":
            when = prev["ms"]
        else:
            require(
                prev["sender"] == event.sender and prev["direction"] == event.direction,
                "identity_conflict",
            )
            if event.version < prev["version"]:
                return False
            if event.version == prev["version"]:
                require(
                    all(
                        prev[f] == getattr(event, f)
                        for f in ("body", "form", "ms", "media", "reply_to")
                    ),
                    "ambiguous_event",
                )
                return False
            require(event.ms == prev["ms"], "timestamp_conflict")
    norm = normalized(event.body)
    sensitive = int(bool(SENSITIVE.search(norm)))
    if prev is None:
        item = db.execute(
            """INSERT INTO items(chat,remote,sender,direction,ms,form,body,
                           normalized,sensitive,version,reply_to,media) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                chat,
                event.mid,
                event.sender,
                event.direction,
                when,
                event.form,
                event.body,
                norm,
                sensitive,
                event.version,
                event.reply_to,
                event.media,
            ),
        ).lastrowid
        kind = "new"
    else:
        item = prev["id"]
        db.execute(
            """UPDATE items SET form=?,body=?,normalized=?,sensitive=?,version=?,reply_to=?,
                      media=? WHERE id=?""",
            (event.form, event.body, norm, sensitive, event.version, event.reply_to, event.media, item),
        )
        kind = "redacted" if event.form == "deleted" else "edited"
    db.execute(
        "UPDATE chats SET latest=max(latest,?),title=?,handling=? WHERE id=? AND latest<=?",
        (when, event.title, event.handling, chat, when),
    )
    changed(db, chat, item, kind)
    return True


def _same(db, source, generation):
    row = db.execute("SELECT binding,generation FROM sources WHERE name=?", (source.name,)).fetchone()
    require(row and row[0] == source.binding and row[1] == generation, "concurrent_sync")


def apply_batch(db, source, batch, generation, elapsed=0, clock=now):
    require(isinstance(batch, Batch) and len(batch.events) <= 50000, "invalid_batch")
    text(batch.checkpoint, 8192, blank=True, identifier=True)
    with transaction(db):
        _same(db, source, generation)
        wrote = sum(apply_event(db, source, event) for event in batch.events)
        for (room, edit), target in batch.edit_targets.items():
            chat = thread_id(source, room)
            db.execute("INSERT OR IGNORE INTO edit_targets VALUES(?,?,?)", (chat, edit, target))
            actual = db.execute(
                "SELECT target FROM edit_targets WHERE chat=? AND event=?", (chat, edit)
            ).fetchone()
            require(actual and actual[0] == target, "ambiguous_edit")
        for room, title in batch.titles.items():
            db.execute("UPDATE chats SET title=? WHERE id=?", (title, thread_id(source, room)))
        for room in sorted(batch.invalidated):
            chat = thread_id(source, room)
            if db.execute("SELECT 1 FROM chats WHERE id=?", (chat,)).fetchone():
                changed(db, chat, None, "context_changed")
        seen = len(batch.events)
        notes = sorted(batch.notes)
        instant = clock()
        db.execute(
            """UPDATE sources SET checkpoint=?,warnings=?,generation=generation+1,last_ok=?,
                    last_try=?,error=NULL,failures=0,retry_at=NULL,received=received+?,
                    duplicates=duplicates+?,changes=changes+?,polls=polls+1,duration_ms=? WHERE name=?""",
            (
                batch.checkpoint,
                canonical(notes),
                instant,
                instant,
                seen,
                seen - wrote,
                wrote,
                elapsed,
                source.name,
            ),
        )
        audit(db, "sync", source.name, result="partial" if notes else "bounded")
    return {
        "source": source.name,
        "seen": seen,
        "changed": wrote,
        "duplicates": seen - wrote,
        "notes": notes,
        "scanned": batch.scanned,
        "network_writes": 0,
    }


def fail(db, source, snapshot, error, clock):
    count = snapshot["failures"] + 1
    instant = clock()
    retry = None
    if error.retryable and count < 8:
        interval = min(900, 2**count)
        retry = instant + max(error.delay, interval + random.randint(0, interval // 3))
    with transaction(db):
        _same(db, source, snapshot["generation"])
        db.execute(
            """UPDATE sources SET error=?,failures=?,last_try=?,retry_at=?,
                   generation=generation+1,polls=polls+1 WHERE name=?""",
            (error.code, count, instant, retry, source.name),
        )
        db.execute(
            "UPDATE drafts SET state='stale' WHERE state='draft' AND chat IN "
            "(SELECT id FROM chats WHERE source=?)",
            (source.name,),
        )
        audit(db, "sync", source.name, result=error.code)


def poll(db, source, fetch, *, resume=False, clock=now):
    """One bounded read. A supervisor can re-enter at retry_at. Writes never enter this queue."""
    s = register(db, source)
    if s["error"]:
        require(s["retry_at"] is not None or resume, "paused")
        require(s["retry_at"] is None or s["retry_at"] <= clock(), "backoff")
    start = time.monotonic()
    try:
        batch = fetch(s["checkpoint"])
        return apply_batch(
            db, source, batch, s["generation"], round((time.monotonic() - start) * 1000), clock
        )
    except (ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError, RecursionError):
        error = Fault("invalid_payload")
    except Fault as problem:
        if problem.code == "concurrent_sync":
            raise
        error = problem
    fail(db, source, s, error, clock)
    raise error from None
