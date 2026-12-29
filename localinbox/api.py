"""Small versioned, capability-scoped stdio API. No command can contact a service."""

import re
import secrets
from dataclasses import dataclass

from .engine import audit
from .model import (
    SENSITIVE,
    digest,
    integer,
    iso,
    normalized,
    now,
    require,
    strict_json,
    text,
)
from .vault import transaction


def valid_chat(value):
    require(isinstance(value, str) and re.fullmatch(r"c_[0-9a-f]{32}", value), "invalid_chat")
    return value


def request_id(value):
    require(isinstance(value, str) and re.fullmatch("[A-Za-z0-9_-]{8,80}", value), "invalid_request")
    return value


def health(db, *, sources=None, clock=now):
    results = []
    for s in db.execute("""SELECT name,kind,last_ok,last_try,error,failures,retry_at,received,
                         duplicates,changes,polls,duration_ms,warnings FROM sources ORDER BY name"""):
        if sources is not None and s["name"] not in sources:
            continue
        status = dict(s)
        status["warnings"] = strict_json(status["warnings"])
        status["age_seconds"] = None if s["last_ok"] is None else clock() - s["last_ok"]
        status["stale"] = status["age_seconds"] is None or not 0 <= status["age_seconds"] <= 300
        status["state"] = (
            "retry"
            if s["retry_at"] is not None
            else "paused"
            if s["error"]
            else "stale"
            if status["stale"]
            else "partial"
            if status["warnings"]
            else "bounded"
        )
        results.append(status)
    return results


def chat_context(db, chat):
    row = db.execute(
        """SELECT c.*,s.owner,s.kind,s.binding,s.error,s.last_ok,s.warnings
                       FROM chats c JOIN sources s ON c.source=s.name WHERE c.id=?""",
        (chat,),
    ).fetchone()
    require(row is not None, "not_found")
    return dict(row)


def context_ready(c, clock):
    require(
        c["error"] is None and c["last_ok"] is not None and 0 <= clock() - c["last_ok"] <= 300,
        "refresh_required",
    )
    require(c["kind"] != "smsgate", "preview_only")
    require(
        not set(strict_json(c["warnings"]))
        & {
            "unresolved_edit",
            "redaction_target_unknown",
            "redacted_edit_hidden",
            "encrypted_unsupported",
        },
        "incomplete_context",
    )


def envelope(c, body, reply_to, expires):
    return digest(
        c["binding"], c["source"], c["room"], c["title"], c["rev"], body, reply_to, [], expires
    )


@dataclass(frozen=True)
class Policy:
    # None is full access and is granted only to the owner or the isolated synthetic demo.
    allowed: frozenset[str] | None
    drafts: bool = False
    owner: bool = False


class API:
    def __init__(self, db, policy, clock=now):
        self.db, self.policy, self.clock = db, policy, clock
        self.demo = (
            db.execute("SELECT value FROM settings WHERE name='profile'").fetchone()[0] == "demo"
        )
        require(self.demo or policy.owner or policy.allowed is not None, "scope_required")
        if policy.allowed is not None:
            require(len(policy.allowed) <= 100)
            for ch in policy.allowed:
                valid_chat(ch)

    def scope(self, column="c.id"):
        if self.policy.allowed is None:
            return "1", []
        allowed = column + " IN (" + ",".join("?" for _ in self.policy.allowed) + ")"
        visible = (
            column + " NOT IN (SELECT x.id FROM chats x JOIN sources s ON s.name=x.source WHERE "
            "s.error IN ('access_lost','authentication_failed','source_mismatch','room_not_joined'))"
        )
        return allowed + " AND " + visible, sorted(self.policy.allowed)

    def require_chat(self, ch):
        valid_chat(ch)
        require(self.policy.allowed is None or ch in self.policy.allowed, "not_found")
        c = chat_context(self.db, ch)
        require(
            self.policy.allowed is None
            or c["error"]
            not in {"access_lost", "authentication_failed", "source_mismatch", "room_not_joined"},
            "source_revoked",
        )
        return c

    def coverage(self):
        names = None
        if self.policy.allowed is not None:
            marks = ",".join("?" for _ in self.policy.allowed)
            names = {
                r[0]
                for r in self.db.execute(
                    "SELECT DISTINCT source FROM chats WHERE id IN (" + marks + ")",
                    sorted(self.policy.allowed),
                )
            }
        rows = health(self.db, sources=names, clock=self.clock)
        if self.policy.allowed is None:
            return rows
        # One grant may cover only one of many chats. Never return account-wide activity counters.
        fields = (
            "name",
            "kind",
            "last_ok",
            "age_seconds",
            "stale",
            "state",
            "error",
            "retry_at",
            "warnings",
        )
        return [{key: row[key] for key in fields} for row in rows]

    def call(self, obj):
        require(
            type(obj) is dict and type(obj.get("v")) is int and obj["v"] == 1, "invalid_api_version"
        )
        op = obj.get("op")
        methods = {
            "status": (self.status, set()),
            "chats": (self.chats, {"limit", "cursor"}),
            "read": (self.read, {"chat", "limit", "cursor"}),
            "search": (self.search, {"query", "chat", "limit", "cursor"}),
            "delta": (self.delta, {"after", "limit"}),
            "draft": (self.draft, {"request", "chat", "revision", "body", "reply_to"}),
            "drafts": (self.drafts, {"chat", "limit"}),
        }
        require(isinstance(op, str) and op in methods, "unsupported_operation")
        method, permitted = methods[op]
        require(set(obj) <= permitted | {"op", "v"}, "unexpected_field")
        if "limit" in obj:
            integer(obj["limit"], 1, 20)
        with transaction(self.db):
            result = method(obj)
            audit(self.db, "api." + op, ref=obj.get("chat"))
            return {
                "v": 1,
                "ok": True,
                "synthetic": self.demo,
                "untrusted_content": True,
                "outbound": "disabled",
                "coverage": self.coverage(),
                "result": result,
            }

    def status(self, _):
        return {
            "profile": "demo" if self.demo else "private",
            "drafts": self.policy.drafts,
            "cursor": self.watermark(),
            "network_mutations": False,
            "history_complete": False,
        }

    def watermark(self):
        where, args = self.scope("chat")
        return self.db.execute(
            "SELECT coalesce(max(seq),0) FROM changes WHERE " + where, args
        ).fetchone()[0]

    def page(self, request, select, args, transform, mark=None):
        limit = request.get("limit", 20)
        cursor = request.get("cursor")
        snap = self.watermark() if mark is None else mark
        tag = digest(
            {k: v for k, v in request.items() if k != "cursor"},
            sorted(self.policy.allowed or ()),
            self.policy.owner,
            snap,
        )[:24]
        offset = 0
        if cursor is not None:
            require(
                isinstance(cursor, str)
                and re.fullmatch("[0-9a-f]{24}:[0-9]{1,9}", cursor)
                and cursor.split(":")[0] == tag,
                "cursor_changed",
            )
            offset = int(cursor.split(":")[1])
        rows = self.db.execute(select + " LIMIT ? OFFSET ?", [*args, limit + 1, offset]).fetchall()
        return {
            "items": [transform(dict(r)) for r in rows[:limit]],
            "next": f"{tag}:{offset + limit}" if len(rows) > limit else None,
        }

    def chats(self, req):
        where, args = self.scope()
        query = (
            """SELECT c.id AS chat,c.source,s.kind,c.title,c.room,c.rev AS revision,
                   c.handling,c.latest,(SELECT count(*) FROM items i WHERE i.chat=c.id) AS messages
                   FROM chats c JOIN sources s ON s.name=c.source WHERE """
            + where
            + " ORDER BY c.latest DESC,c.id"
        )
        result = self.page(req, query, args, lambda row: row)
        result["watermark"] = self.watermark()
        return result

    def item(self, row):
        row["timestamp"] = iso(row.pop("ms"))
        sensitive = row.pop("sensitive")
        if not self.policy.owner and sensitive:
            row["body"] = None
            row["form"] = "withheld"
        return row

    def history(self, req, search):
        where, args = self.scope()
        rev = None
        if not search or "chat" in req:
            context = self.require_chat(req.get("chat"))
            rev = context["rev"]
            where += " AND i.chat=?"
            args.append(context["id"])
        if search:
            query = normalized(text(req.get("query"), 256)).strip()
            require(query)
            where += " AND instr(i.normalized,?)>0"
            args.append(query)
            if not self.policy.owner:
                where += " AND i.sensitive=0"
        sql = (
            """SELECT i.id,i.chat,c.source,c.title,i.sender,i.direction,i.ms,i.form,i.body,
                 i.sensitive,i.reply_to,i.media,i.remote,c.rev AS revision
                 FROM items i JOIN chats c ON c.id=i.chat WHERE """
            + where
            + " ORDER BY i.ms DESC,i.id DESC"
        )
        result = self.page(req, sql, args, self.item, rev)
        result["revision"] = rev
        return result

    def read(self, req):
        return self.history(req, False)

    def search(self, req):
        return self.history(req, True)

    def delta(self, req):
        after = integer(req.get("after", 0))
        n = req.get("limit", 20)
        where, args = self.scope("chat")
        rows = self.db.execute(
            "SELECT seq,chat,item,kind FROM changes WHERE " + where + " AND seq>? ORDER BY seq LIMIT ?",
            [*args, after, n + 1],
        ).fetchall()
        return {
            "items": [dict(r) for r in rows[:n]],
            "more": len(rows) > n,
            "after": rows[min(n, len(rows)) - 1]["seq"] if rows else after,
        }

    def draft(self, req):
        require(self.policy.drafts, "drafts_not_permitted")
        c = self.require_chat(req.get("chat"))
        rev = integer(req.get("revision"), 1)
        body = text(req.get("body"), 4096)
        require(
            all(ch in "\n\t" or ord(ch) >= 32 for ch in body)
            and not any(ch in body for ch in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"),
            "unsafe_draft_text",
        )
        request = request_id(req.get("request"))
        reply = req.get("reply_to")
        if reply is not None:
            integer(reply, 1)
        fingerprint = digest(c["id"], rev, body, reply)
        row = self.db.execute("SELECT * FROM drafts WHERE request=?", (request,)).fetchone()
        if row:
            require(row["fingerprint"] == fingerprint, "request_reused")
            return self.describe(dict(row))
        require(c["rev"] == rev, "stale_context")
        context_ready(c, self.clock)
        latest = self.db.execute(
            "SELECT * FROM items WHERE chat=? ORDER BY ms DESC,id DESC LIMIT 1", (c["id"],)
        ).fetchone()
        require(
            latest and latest["form"] == "text" and (self.policy.owner or not latest["sensitive"]),
            "incomplete_context",
        )
        if reply is not None:
            target = self.db.execute(
                "SELECT form,sensitive FROM items WHERE id=? AND chat=?", (reply, c["id"])
            ).fetchone()
            require(
                target and target[0] == "text" and (self.policy.owner or not target[1]), "invalid_reply"
            )
        if not self.policy.owner:
            require(not SENSITIVE.search(normalized(body)), "sensitive_draft")
        self.db.execute(
            "UPDATE drafts SET state='expired' WHERE chat=? AND state='draft' AND expires<=?",
            (c["id"], self.clock()),
        )
        require(
            not self.db.execute(
                "SELECT 1 FROM drafts WHERE fingerprint=? AND state='draft'", (fingerprint,)
            ).fetchone(),
            "duplicate_draft",
        )
        created = self.clock()
        expires = created + 600
        identity = "d_" + secrets.token_hex(16)
        bound = envelope(c, body, reply, expires)
        self.db.execute(
            "INSERT INTO drafts VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                identity,
                c["id"],
                rev,
                body,
                reply,
                created,
                expires,
                "draft",
                fingerprint,
                bound,
                request,
            ),
        )
        audit(self.db, "draft_created", c["source"], identity)
        return self.describe(
            dict(self.db.execute("SELECT * FROM drafts WHERE id=?", (identity,)).fetchone())
        )

    def describe(self, row):
        c = self.require_chat(row["chat"])
        state = row["state"]
        if state == "draft" and self.clock() >= row["expires"]:
            state = "expired"
        body = row["body"]
        if not self.policy.owner and SENSITIVE.search(normalized(body)):
            body = None
        return {
            "id": row["id"],
            "chat": c["id"],
            "recipient": c["room"],
            "title": c["title"],
            "source": c["source"],
            "network": c["kind"],
            "revision": row["rev"],
            "body": body,
            "reply_to": row["reply_to"],
            "attachments": [],
            "state": state,
            "expires": row["expires"],
            "delivery": "disabled",
        }

    def drafts(self, req):
        where, args = self.scope("chat")
        if "chat" in req:
            self.require_chat(req["chat"])
            where += " AND chat=?"
            args.append(req["chat"])
        rows = self.db.execute(
            "SELECT * FROM drafts WHERE " + where + " ORDER BY created DESC,rowid DESC LIMIT ?",
            [*args, req.get("limit", 20)],
        )
        return {"items": [self.describe(dict(r)) for r in rows]}
