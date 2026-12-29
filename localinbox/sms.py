"""Twilio business number history and SMSGate Android inbox previews. Both only issue GET."""

import re
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qs, urlencode, urlsplit

from .model import Batch, Event, Fault, digest, integer, now, require, text, timestamp

TWILIO = "https://api.twilio.com"
MAX_PAGES = 40


def phone(value):
    require(
        isinstance(value, str) and re.fullmatch(r"\+[1-9]\d{6,14}", value, re.ASCII), "invalid_number"
    )
    return value


def twilio_date(value):
    parsed = parsedate_to_datetime(text(value))
    require(parsed.tzinfo is not None, "invalid_timestamp")
    return int(parsed.timestamp() * 1000)


def twilio_event(src, row, side):
    require(row["account_sid"] == src.owner, "source_mismatch")
    require(re.fullmatch(r"(SM|MM)[a-fA-F0-9]{32}", row["sid"]), "invalid_message_id")
    inbound = row["direction"] == "inbound"
    require(
        inbound or row["direction"] in {"outbound-api", "outbound-call", "outbound-reply"},
        "unknown_direction",
    )
    if row.get("status") not in ({"received"} if inbound else {"sent", "delivered", "read"}):
        return None
    line, remote = (row["to"], row["from"]) if inbound else (row["from"], row["to"])
    if line != src.scope[0]:
        require(row[side.lower()] == src.scope[0], "wrong_line")
        return None
    require(re.fullmatch(r"[+a-zA-Z0-9 ._-]{1,40}", remote), "unsupported_sender")
    text(remote, identifier=True)
    if len(src.scope) > 1 and remote not in src.scope[1:]:
        return None
    media = int(row.get("num_media", 0))
    body = row.get("body") or ""
    form = "media" if media else ("text" if body.strip() else "unsupported")
    when = twilio_date(row["date_sent"] or row["date_created"])
    return Event(
        remote,
        remote,
        row["sid"],
        row["from"],
        body,
        when,
        "in" if inbound else "out",
        form,
        media=media,
    )


def twilio(src, reader, since="", clock=now):
    """Overlap the prior two UTC days. Re-scan both sides of one approved business number."""
    require(src.kind == "twilio" and reader.origin == src.origin == TWILIO, "wrong_origin")
    require(re.fullmatch("AC[a-fA-F0-9]{32}", src.owner), "invalid_account")
    line = phone(src.scope[0])
    path = "/2010-04-01/Accounts/" + src.owner + "/Messages.json"
    start = clock()
    last = integer(int(since), 0, start) if since else start - 5 * 86400
    day = datetime.fromtimestamp(last - 2 * 86400, UTC).date().isoformat()
    result = Batch(
        checkpoint=str(start), notes={"bounded_history", "sms_business", "delivery_unverified"}
    )
    for side in ("To", "From"):
        query = {side: line, "DateSent>": day, "PageSize": 100}
        url = path + "?" + urlencode(query)
        visited = set()
        while url:
            require(len(visited) < MAX_PAGES and url not in visited, "page_limit_or_loop")
            visited.add(url)
            page, _ = reader.get(url)
            require(isinstance(page["messages"], list) and len(page["messages"]) <= 100)
            for row in page["messages"]:
                result.scanned += 1
                msg = twilio_event(src, row, side)
                if msg:
                    result.events.append(msg)
                    if msg.media or msg.form == "unsupported":
                        result.note("content_incomplete")
                else:
                    result.note("out_of_scope_or_unconfirmed")
            url = page["next_page_uri"]
            if url is not None:
                parsed = urlsplit(text(url, 4096, identifier=True))
                args = parse_qs(parsed.query, strict_parsing=True, max_num_fields=12)
                require(
                    url.startswith(path + "?")
                    and parsed.path == path
                    and not parsed.netloc
                    and not parsed.scheme
                    and not parsed.fragment
                    and args.get(side) == [line]
                    and args.get("DateSent>") == [day]
                    and set(args) <= {side, "PageSize", "DateSent>", "Page", "PageToken"},
                    "unsafe_pagination",
                )
    return result


def smsgate(src, reader, since=""):
    """Read the current incoming snapshot. The upstream 'contentPreview' may be truncated."""
    require(src.kind == "smsgate" and src.origin == reader.origin, "wrong_origin")
    require(len(src.scope) >= 2)
    line = phone(src.scope[0])
    sim = integer(int(src.scope[1]), 1, 8)
    result = Batch(notes={"incoming_only", "preview_only", "history_unverified"})
    total = None
    first = None
    identities = set()
    for page in range(MAX_PAGES):
        path = "/inbox?" + urlencode({"type": "SMS", "limit": 100, "offset": result.scanned})
        rows, headers = reader.get(path)
        count = integer(int(headers["x-total-count"]), 0, 100 * MAX_PAGES)
        require(isinstance(rows, list) and len(rows) <= 100)
        if total is None:
            total, first = count, (path, rows)
        if count != total or result.scanned + len(rows) > count or (not rows and count):
            raise Fault("snapshot_changed", retryable=True)
        for row in rows:
            result.scanned += 1
            require(row["type"] == "SMS")
            recipient = phone(row["recipient"])
            number = integer(row["simNumber"], 1, 8)
            sender = text(row["sender"], 80, identifier=True)
            if (
                recipient != line
                or number != sim
                or (len(src.scope) > 2 and sender not in src.scope[2:])
            ):
                result.note("out_of_scope")
                continue
            created = timestamp(row["createdAt"])
            mid = digest(text(row["id"]), sender, recipient, number, created)
            require(mid not in identities, "ambiguous_gateway_id")
            identities.add(mid)
            body = text(row["contentPreview"], 65536, blank=True)
            result.events.append(Event(sender, sender, mid, sender, body, created, form="preview"))
        if result.scanned == total:
            if page:
                again, head = reader.get(first[0])
                if again != first[1] or int(head["x-total-count"]) != total:
                    raise Fault("snapshot_changed", retryable=True)
            result.checkpoint = digest(total, sorted(identities))
            return result
    raise Fault("page_limit_or_loop")
