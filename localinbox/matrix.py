"""Narrow Matrix Client-Server reader. No login, device management, join or send requests."""

from dataclasses import replace
from urllib.parse import quote, urlencode

from .engine import thread_id
from .model import Batch, Event, Fault, canonical, integer, require, strict_json, text

BASE = "/_matrix/client/v3"
HISTORY_PAGES = 20
KINDS = [
    "m.room.message",
    "m.room.redaction",
    "m.room.encrypted",
    "m.room.encryption",
    "m.room.member",
    "m.room.name",
    "m.room.tombstone",
]


def _backfill(reader, room, token, anchor):
    """Walk backwards until the last committed event is observed. Never silently skip a gap."""
    seen, found = set(), []
    while token and len(seen) < HISTORY_PAGES:
        require(token not in seen, "history_loop")
        seen.add(token)
        query = urlencode({"dir": "b", "from": token, "limit": 100})
        page, _ = reader.get(BASE + "/rooms/" + quote(room, safe="") + "/messages?" + query)
        chunk = page["chunk"]
        require(type(chunk) is list and len(chunk) <= 100, "invalid_history")
        for event in chunk:
            if event["event_id"] == anchor:
                return list(reversed(found))
            if event["type"] in KINDS:
                found.append(event)
        token = page.get("end")
    raise Fault("history_gap")


def _existing(db, source, room, mid):
    row = db.execute(
        """SELECT i.*,c.title FROM items i JOIN chats c ON c.id=i.chat
                     WHERE i.chat=? AND i.remote=?""",
        (thread_id(source, room), mid),
    ).fetchone()
    if not row:
        return None
    return Event(
        room,
        row["title"],
        mid,
        row["sender"],
        row["body"],
        row["ms"],
        row["direction"],
        row["form"],
        row["version"],
        reply_to=row["reply_to"],
        media=row["media"],
    )


def _timeline(db, batch, source, room, title, events):
    known = {}

    def lookup(mid):
        return known.get(mid) or _existing(db, source, room, mid)

    def append(event):
        batch.events.append(event)
        known[event.mid] = event

    for evt in events:
        batch.scanned += 1
        kind = evt["type"]
        mid = text(evt["event_id"], identifier=True)
        require(evt.get("room_id", room) == room, "wrong_room")
        sender = text(evt["sender"], identifier=True)
        ms = integer(evt["origin_server_ts"], 1)
        direction = "out" if sender == source.owner else "in"
        content = evt["content"]
        require(type(content) is dict)
        unsigned = evt.get("unsigned", {})
        if kind in ("m.room.encryption", "m.room.name", "m.room.member", "m.room.tombstone"):
            batch.invalidated.add(room)
            if kind == "m.room.encryption":
                batch.note("encrypted_unsupported")
            continue
        if kind == "m.room.redaction":
            target = text(content.get("redacts", evt.get("redacts")), identifier=True)
            mapped = db.execute(
                "SELECT target FROM edit_targets WHERE chat=? AND event=?",
                (thread_id(source, room), target),
            ).fetchone()
            edit_target = batch.edit_targets.get((room, target)) or (mapped[0] if mapped else None)
            if edit_target:
                # This prototype retains no old text. Suppress the item until authoritative refetch.
                target = edit_target
                batch.note("redacted_edit_hidden")
            original = lookup(target)
            if not original:
                batch.note("redaction_target_unknown")
            append(Event(room, title, target, sender, "", ms, direction, "deleted", ms))
            batch.invalidated.add(room)
            continue
        if kind == "m.room.encrypted":
            batch.note("encrypted_unsupported")
            append(Event(room, title, mid, sender, "", ms, direction, "encrypted"))
            continue
        if kind != "m.room.message":
            batch.note("unsupported_event")
            continue
        if "redacted_because" in unsigned or not content:
            append(Event(room, title, mid, sender, "", ms, direction, "deleted", ms))
            continue
        relation = content.get("m.relates_to", {})
        if relation.get("rel_type") == "m.replace":
            target = text(relation["event_id"], identifier=True)
            old = lookup(target)
            new = content.get("m.new_content", {})
            if not old or old.sender != sender or old.form != "text" or new.get("msgtype") != "m.text":
                batch.invalidated.add(room)
                batch.note("unresolved_edit")
                continue
            batch.edit_targets[(room, mid)] = target
            append(replace(old, body=text(new["body"], 65536), version=ms))
            continue
        reply = relation.get("m.in_reply_to", {}).get("event_id", "")
        msgtype = content.get("msgtype")
        if msgtype in ("m.text", "m.notice", "m.emote") and (content.get("body") or "").strip():
            form, body = "text", content["body"]
        elif msgtype in ("m.file", "m.image", "m.audio", "m.video"):
            form, body = "media", content.get("body") or ""
            batch.note("media_metadata_only")
        else:
            form, body = "unsupported", ""
            batch.note("unsupported_event")
        append(
            Event(
                room,
                title,
                mid,
                sender,
                body,
                ms,
                direction,
                form,
                reply_to=reply,
                media=int(form == "media"),
            )
        )
        replacement = unsigned.get("m.relations", {}).get("m.replace")
        if replacement:
            if (
                replacement.get("sender") == sender
                and form == "text"
                and replacement.get("content", {}).get("m.relates_to", {}).get("event_id") == mid
                and replacement["content"].get("m.new_content", {}).get("msgtype") == "m.text"
            ):
                batch.edit_targets[(room, text(replacement["event_id"], identifier=True))] = mid
                append(
                    replace(
                        known[mid],
                        body=text(replacement["content"]["m.new_content"]["body"], 65536),
                        version=integer(replacement["origin_server_ts"], 1),
                    )
                )
            else:
                batch.note("unresolved_edit")
                batch.invalidated.add(room)


def sync(db, source, reader, since=""):
    require(source.kind == "matrix" and source.origin == reader.origin, "wrong_origin")
    require(
        source.owner.startswith("@") and all(r.startswith("!") and ":" in r for r in source.scope),
        "stable_ids_required",
    )
    who, _ = reader.get(BASE + "/account/whoami")
    require(who["user_id"] == source.owner and not who.get("is_guest"), "source_mismatch")
    old = strict_json(since) if since else {"since": "", "heads": {}, "notes": []}
    opts = {
        "presence": {"types": []},
        "account_data": {"types": []},
        "room": {
            "rooms": list(source.scope),
            "timeline": {"limit": 50, "types": KINDS},
            "state": {"types": ["m.room.name", "m.room.encryption", "m.room.member"]},
            "ephemeral": {"types": []},
            "account_data": {"types": []},
        },
    }
    params = {"filter": canonical(opts), "timeout": 0, "set_presence": "offline"}
    if since:
        params["since"] = old["since"]
    data, _ = reader.get(BASE + "/sync?" + urlencode(params))
    token = text(data["next_batch"], 4096, identifier=True)
    rooms = data.get("rooms", {})
    joined = rooms.get("join", {})
    heads = old["heads"].copy()
    batch = Batch(notes=set(old["notes"]) | {"bounded_history", "text_subset", "membership_unverified"})
    for room in source.scope:
        require(room not in rooms.get("leave", {}), "access_lost")
        if room not in joined:
            require(since, "room_not_joined")
            continue
        details = joined[room]
        title_row = db.execute(
            "SELECT title FROM chats WHERE id=?", (thread_id(source, room),)
        ).fetchone()
        title = title_row[0] if title_row else room
        tl = details.get("timeline", {})
        events = tl.get("events", [])
        require(isinstance(events, list) and len(events) <= 200, "invalid_timeline")
        for state in details.get("state", {}).get("events", []) + events:
            if state.get("type") == "m.room.name":
                title = text(state["content"].get("name") or room, 512)
                if since:
                    batch.invalidated.add(room)
            elif state.get("type") == "m.room.encryption":
                batch.note("encrypted_unsupported")
            elif state.get("type") == "m.room.member" and since:
                batch.invalidated.add(room)
        if tl.get("limited"):
            if since:
                require(room in heads, "history_gap")
                if not any(item["event_id"] == heads[room] for item in events):
                    events = _backfill(reader, room, tl.get("prev_batch"), heads[room]) + events
            else:
                batch.note("initial_window_limited")
        _timeline(db, batch, source, room, title, events)
        batch.titles[room] = title
        if events:
            heads[room] = events[-1]["event_id"]
    batch.checkpoint = canonical({"since": token, "heads": heads, "notes": sorted(batch.notes)})
    return batch
