"""Offline receiver for signed, owner-supplied business webhook bodies. No HTTP listener."""

import hashlib
import hmac
import re

from .model import Batch, Event, digest, integer, require, strict_json

ORIGIN = "meta-signed-v1"


def _identity(value):
    require(
        isinstance(value, str) and re.fullmatch("[0-9A-Za-z._:-]{1,130}", value), "invalid_identity"
    )
    return value


def _whatsapp(src, entry, batch):
    for change in entry["changes"]:
        if change["field"] != "messages":
            batch.note("unhandled_field")
            continue
        value = change["value"]
        require(
            value["metadata"]["phone_number_id"] == src.scope[0]
            and value["messaging_product"] == "whatsapp",
            "wrong_business_number",
        )
        if "statuses" in value:
            batch.note("delivery_status_not_imported")
        for m in value.get("messages", []):
            batch.scanned += 1
            if "group_id" in m or "group_id" in value:
                batch.note("unsupported_group")
                continue
            # A business-scoped user ID is valid without a phone number.
            if "from_user_id" in m:
                sender = "bsuid:" + _identity(m["from_user_id"])
            else:
                sender = "wa:" + _identity(m["from"])
                batch.note("phone_identity_only")
            medium = m["type"]
            media = int(medium in {"image", "audio", "document", "video", "sticker"})
            form = "text" if medium == "text" else ("media" if media else "unsupported")
            body = m["text"]["body"] if form == "text" else ""
            if form != "text":
                batch.note("content_incomplete")
            batch.events.append(
                Event(
                    sender,
                    sender,
                    m["id"],
                    sender,
                    body,
                    integer(int(m["timestamp"]), 1) * 1000,
                    form=form,
                    reply_to=m.get("context", {}).get("id", ""),
                    media=media,
                )
            )


def _messenger(src, entry, batch):
    require(src.scope == (src.owner,), "wrong_page")
    for event in entry.get("messaging", []):
        batch.scanned += 1
        if "message" not in event:
            batch.note("unhandled_field")
            continue
        m = event["message"]
        echo = m.get("is_echo", False)
        require(type(echo) is bool)
        page, peer = ("sender", "recipient") if echo else ("recipient", "sender")
        require(event[page]["id"] == src.owner, "wrong_page")
        sender = _identity(event["sender"]["id"])
        who = _identity(event[peer]["id"])
        require(who != src.owner, "wrong_page")
        attachments = m.get("attachments", [])
        require(type(attachments) is list)
        media = len(attachments)
        body = m.get("text") or ""
        form = "media" if media else ("text" if body.strip() else "unsupported")
        if m.get("is_deleted"):
            form, body, media = "deleted", "", 0
        if form != "text":
            batch.note("content_incomplete")
        batch.events.append(
            Event(
                who,
                who,
                m["mid"],
                sender,
                body,
                integer(event["timestamp"], 1),
                "out" if echo else "in",
                form,
                reply_to=m.get("reply_to", {}).get("mid", ""),
                media=media,
            )
        )


def receive(src, raw, signature, secret):
    require(src.origin == ORIGIN and len(src.scope) == 1, "source_mismatch")
    require(type(raw) is bytes and 0 < len(raw) <= 1024 * 1024, "invalid_size")
    require(type(secret) is bytes and len(secret) >= 16, "invalid_app_secret")
    require(
        type(signature) is str
        and re.fullmatch("sha256=[0-9a-f]{64}", signature)
        and hmac.compare_digest(signature[7:], hmac.new(secret, raw, hashlib.sha256).hexdigest()),
        "invalid_signature",
    )
    data = strict_json(raw.decode("utf-8"))
    kind = {"whatsapp-business": "whatsapp_business_account", "messenger-page": "page"}.get(src.kind)
    require(kind and kind == data["object"], "wrong_event_kind")
    result = Batch(checkpoint=digest(signature), notes={"single_signed_delivery", "history_unverified"})
    require(type(data["entry"]) is list and 0 < len(data["entry"]) <= 100)
    _identity(src.owner)
    for entry in data["entry"]:
        require(entry["id"] == src.owner, "source_mismatch")
        if kind == "page":
            _messenger(src, entry, result)
        else:
            _whatsapp(src, entry, result)
    return result
