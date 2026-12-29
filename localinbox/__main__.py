"""Local Inbox owner CLI and bounded stdio adapter."""

import argparse
import os
import sys
from contextlib import closing
from pathlib import Path

from . import __version__, demo, operator
from .api import API, Policy, health
from .model import Fault, canonical, require, strict_json
from .vault import copy_store, integrity, open_store

MAX_INPUT = 65536


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Fault("invalid_arguments")


def parser():
    p = Parser(
        prog="local-inbox",
        description="Local reads and drafts. Outgoing transport is disabled.",
        allow_abbrev=False,
    )
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--home", type=Path, default=Path.home() / ".local" / "share" / "local-inbox")
    p.add_argument(
        "--private", action="store_true", help="Use a separate encrypted vault. No plaintext fallback."
    )
    p.add_argument(
        "--unlock-fd", type=int, help="Read one unlock line via trusted inherited descriptor ≥3."
    )
    sub = p.add_subparsers(dest="command", required=True)
    for name, helptext in (
        ("demo", "Load or refresh the bundled synthetic inbox"),
        ("init", "Create a private vault"),
        ("status", "Print coverage"),
        ("check", "Check the database and indexes"),
        ("metrics", "Print content-free counts"),
        ("audit", "Last 20 local actions"),
        ("desktop", "Start the synthetic desktop preview"),
    ):
        sub.add_parser(name, help=helptext)
    for name in ("backup", "restore"):
        sub.add_parser(name, help="Copy to a new empty private directory").add_argument(
            "directory", type=Path
        )
    for name in ("poll", "ingest", "bind"):
        c = sub.add_parser(name, help="Owner-only read of one authorized test source")
        c.add_argument("config", type=Path)
        c.add_argument("--resume", action="store_true", help="Resume a manually resolved source pause")
        c.add_argument("--secret-fd", type=int)
        c.add_argument("--slot", type=Path)
        c.add_argument("--slot-fd", type=int)
        if name == "ingest":
            c.add_argument("payload", type=Path)
            c.add_argument("signature", type=Path)
    for op in ("chats", "read", "search", "delta", "drafts", "draft"):
        c = sub.add_parser(op)
        if op in ("read", "draft"):
            c.add_argument("chat")
        if op in ("drafts", "search"):
            c.add_argument("--chat")
        if op == "draft":
            c.add_argument("--revision", type=int, required=True)
            c.add_argument("--request", required=True)
            c.add_argument("--reply-to", type=int)
            c.description = "Read exact UTF-8 draft bytes on stdin. No submission."
        elif op == "delta":
            c.add_argument("--after", type=int, default=0)
        elif op != "drafts":
            c.add_argument("--cursor")
        if op != "draft":
            c.add_argument("--limit", type=int, default=20)
        if op == "search":
            c.description = "Read the literal search text on stdin."
    for name in ("agent", "mcp"):
        c = sub.add_parser(name, help="Serve " + name + " over stdio with a fixed scope")
        c.add_argument("--allow-chat", action="append", default=[])
        c.add_argument("--permit-drafts", action="store_true")
    return p


def error(exc):
    return {"v": 1, "ok": False, "error": exc.code if isinstance(exc, Fault) else "operation_failed"}


def emit(data):
    print(canonical(data), flush=True)


def serve(api, source):
    while True:
        line = source.readline(MAX_INPUT + 1)
        if not line:
            return
        if len(line) > MAX_INPUT or not line.endswith(b"\n"):
            emit(error(Fault("invalid_frame")))
            return
        try:
            reply = api.call(strict_json(line.decode("utf-8")))
        except Exception as exc:
            reply = error(exc)
        emit(reply)


def metrics(db):
    reports = health(db)
    stale = sum(s["stale"] or bool(s["error"]) for s in reports)
    return {
        "sources": len(reports),
        "unhealthy": stale,
        "partial": sum(bool(r["warnings"]) for r in reports),
        "incoming_and_outgoing_records": db.execute("SELECT count(*) FROM items").fetchone()[0],
        "replays_suppressed": sum(r["duplicates"] for r in reports),
        "next_retry": min((r["retry_at"] for r in reports if r["retry_at"] is not None), default=None),
        "unknown_simulations": db.execute(
            "SELECT count(*) FROM receipts WHERE state IN ('unknown','reserved')"
        ).fetchone()[0],
        "unresolved_pauses": sum(r["state"] == "paused" for r in reports),
        "network_writes": 0,
    }


def execute(args):
    cmd = args.command
    if cmd in ("demo", "desktop"):
        require(not args.private, "demo_only")
    if cmd in ("poll", "ingest", "init", "bind"):
        require(args.private, "private_profile_required")
    require(args.private or args.unlock_fd is None, "unexpected_unlock_fd")
    key = (
        operator.secret("Local vault passphrase: ", args.unlock_fd, confirm=cmd == "init")
        if args.private
        else None
    )
    path = args.home.expanduser()
    create = cmd == "init" or (cmd in ("demo", "desktop") and not (path / "demo.sqlite").exists())
    with closing(open_store(path, key=key, create=create)) as db:
        if cmd in ("check", "init"):
            return integrity(db, args.private)
        if cmd in ("backup", "restore"):
            return copy_store(db, args.directory, key, restore=cmd == "restore")
        if cmd in ("poll", "ingest", "bind"):
            return operator.collect(db, args, key)
        if cmd == "demo":
            return demo.seed(db)
        if cmd == "metrics":
            return metrics(db)
        if cmd == "audit":
            return {
                "actions": [
                    dict(r) for r in db.execute("SELECT * FROM audit ORDER BY seq DESC LIMIT 20")
                ]
            }
        if cmd in ("agent", "mcp"):
            grants = frozenset(args.allow_chat) if args.private or args.allow_chat else None
            api = API(db, Policy(grants, args.permit_drafts))
            if cmd == "mcp":
                from .mcp_server import run as serve_mcp

                serve_mcp(api)
            else:
                serve(api, sys.stdin.buffer)
            return None
        if cmd == "desktop":
            from .desktop import run

            demo.seed(db)
            run(API(db, Policy(None, True)))
            return None
        # Direct CLI reads are for the local operator. Sensitive text stays suppressed.
        api = API(db, Policy(None, True, owner=args.private))
        obj = {"v": 1, "op": cmd}
        for k in ("chat", "limit", "cursor", "after", "request", "revision", "reply_to"):
            if getattr(args, k, None) is not None:
                obj[k] = getattr(args, k)
        if cmd in ("draft", "search"):
            data = sys.stdin.buffer.read(MAX_INPUT + 1)
            require(len(data) <= MAX_INPUT, "input_too_large")
            obj["query" if cmd == "search" else "body"] = data.decode("utf-8")
        return api.call(obj)


def main():
    os.umask(0o077)
    try:
        args = parser().parse_args()
        result = execute(args)
        if result is not None:
            emit(result)
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        emit(error(exc))
        return 2


if __name__ == "__main__":
    sys.exit(main())
