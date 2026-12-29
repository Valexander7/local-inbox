import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from localinbox import review
from localinbox.api import API, Policy
from localinbox.engine import apply_batch, poll, register
from localinbox.model import Batch, Event, Fault, Source
from localinbox.vault import copy_store, open_store

SRC = Source(
    "sample", "matrix", "@ada:sample.invalid", "https://sample.invalid", ("!p:sample.invalid",)
)
E = Event("!p:sample.invalid", "East desk", "$1", "@any:sample.invalid", "First sample", 1500)


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name).resolve()
        self.db = open_store(self.path, create=True)
        self.addCleanup(self.db.close)
        self.t = 100000
        self.clock = lambda: self.t
        self.api = API(self.db, Policy(None, True), self.clock)
        self.sync(E)
        self.ch = self.ask("chats")["items"][0]["chat"]

    def sync(self, *events, source=SRC, cp="one"):
        return poll(self.db, source, lambda _: Batch(list(events), cp), clock=self.clock)

    def ask(self, op, **kw):
        return self.api.call({"v": 1, "op": op, **kw})["result"]

    def make(self, body="Synthetic reply", request="request_01"):
        return self.ask(
            "draft",
            request=request,
            body=body,
            revision=self.ask("read", chat=self.ch)["revision"],
            chat=self.ch,
        )

    def query(self, sql):
        return [tuple(x) for x in self.db.execute(sql)]


class EngineTests(Fixture):
    def test_replay(self):
        self.assertEqual(self.sync(E)["duplicates"], 1)
        self.assertEqual(len(self.ask("delta")["items"]), 1)

    def test_rollback(self):
        with self.assertRaisesRegex(Fault, "ambiguous_event"):
            self.sync(replace(E, mid="$2"), replace(E, body="changed"), cp="new")
        self.assertEqual(
            self.query("SELECT checkpoint,error FROM sources"), [("one", "ambiguous_event")]
        )
        self.assertEqual(self.query("SELECT count(*) FROM items"), [(1,)])

    def test_stale_poll(self):
        row = register(self.db, SRC)
        self.sync(E, cp="new")
        with self.assertRaisesRegex(Fault, "concurrent_sync"):
            apply_batch(self.db, SRC, Batch([], "old"), row["generation"])
        self.assertEqual(self.query("SELECT checkpoint FROM sources"), [("new",)])

    def test_identity(self):
        rogue = replace(SRC, owner="@other:sample.invalid")
        with self.assertRaisesRegex(Fault, "source_mismatch"):
            self.sync(E, source=rogue)
        self.sync(E, source=replace(rogue, name="second"))
        self.assertEqual(len(self.ask("chats")["items"]), 2)

    def test_edit_redact_and_replay(self):
        self.sync(replace(E, body="Correction", version=22))
        self.assertEqual(len(self.ask("search", query="First")["items"]), 0)
        self.sync(replace(E, body="", form="deleted", version=23))
        self.sync(E)
        self.assertEqual(self.ask("read", chat=self.ch)["items"][0]["form"], "deleted")
        self.assertFalse(self.ask("search", query="Correction")["items"])

    def test_retry_queue(self):
        def unavailable(checkpoint):
            self.assertEqual(checkpoint, "one")
            raise Fault("rate_limited", retryable=True, delay=10)

        with self.assertRaisesRegex(Fault, "rate_limited"):
            poll(self.db, SRC, unavailable, clock=self.clock)
        with self.assertRaisesRegex(Fault, "backoff"):
            self.sync(E)
        self.assertEqual(self.query("SELECT checkpoint,retry_at FROM sources"), [("one", self.t + 10)])
        self.t += 10
        self.sync(E, cp="two")
        self.assertEqual(self.query("SELECT checkpoint,retry_at FROM sources"), [("two", None)])

    def test_sensitive(self):
        self.sync(replace(E, body="OTP 123456", mid="$2", ms=1600))
        self.assertIsNone(self.ask("read", chat=self.ch)["items"][0]["body"])
        self.assertFalse(self.ask("search", query="123456")["items"])
        with self.assertRaisesRegex(Fault, "incomplete_context"):
            self.make()

    def test_scope(self):
        limited = API(self.db, Policy(frozenset()), self.clock)
        for op in ("search", "chats", "delta", "drafts"):
            data = limited.call({"v": 1, "op": op, **({"query": "first"} if op == "search" else {})})
            self.assertEqual(data["coverage"], [])
            self.assertEqual(data["result"]["items"], [])
        with self.assertRaisesRegex(Fault, "not_found"):
            limited.call({"v": 1, "op": "read", "chat": self.ch})

    def test_no_unapproved_operations(self):
        for op in ("send", "approve", "archive", "connect", "import", "mark_read", "delete", "poll"):
            with self.assertRaisesRegex(Fault, "unsupported_operation"):
                self.ask(op)
        with self.assertRaisesRegex(Fault, "unexpected_field"):
            self.ask("draft", attachments=["/tmp/fake"])

    def test_paging_and_gap_visibility(self):
        self.sync(*(replace(E, mid=str(i), ms=100 + i) for i in range(42)))
        result = self.ask("read", chat=self.ch)
        self.assertEqual(len(result["items"]), 20)
        page = self.ask("read", chat=self.ch, cursor=result["next"])
        self.assertFalse({x["id"] for x in result["items"]} & {x["id"] for x in page["items"]})
        self.sync(replace(E, mid="new"))
        with self.assertRaisesRegex(Fault, "cursor_changed"):
            self.ask("read", chat=self.ch, cursor=page["next"])
        with self.assertRaises(Fault):
            self.ask("chats", limit=21)

    def test_audit_does_not_log_text(self):
        self.make()
        trail = str(self.query("SELECT * FROM audit"))
        for private in ("Synthetic reply", "First sample", "sample.invalid", "request_01"):
            self.assertNotIn(private, trail)

    def test_backup(self):
        self.make()
        name = self.path / "recovered"
        result = copy_store(self.db, name, restore=True)
        self.assertEqual(result["items"], 1)
        new = open_store(name)
        self.addCleanup(new.close)
        self.assertEqual(new.execute("SELECT state FROM drafts").fetchone()[0], "stale")
        with self.assertRaisesRegex(Fault, "destination_not_empty"):
            copy_store(self.db, name)


class ReviewTests(Fixture):
    def test_idempotence(self):
        self.assertEqual(self.make(), self.make())
        with self.assertRaisesRegex(Fault, "request_reused"):
            self.make("Different")
        with self.assertRaisesRegex(Fault, "duplicate_draft"):
            self.make(request="request_02")

    def test_new_event(self):
        d = self.make()
        shown = review.snapshot(self.db, d["id"], self.clock)
        self.sync(replace(E, mid="$new", ms=1200))
        self.assertEqual(self.ask("drafts")["items"][0]["state"], "stale")
        with self.assertRaisesRegex(Fault, "request_reused"):
            self.make()
        with self.assertRaisesRegex(Fault, "not_pending"):
            review.reserve_simulation(self.db, shown, "send", clock=self.clock)

    def test_simulation(self):
        shown = review.snapshot(self.db, self.make()["id"], self.clock)
        for phrase in ("ok", "send later", "yes", "Send", "send all", ""):
            with self.assertRaisesRegex(Fault, "approval_required"):
                review.reserve_simulation(self.db, shown, phrase, clock=self.clock)
        for field in ("recipient", "account", "body", "attachments", "revision", "network", "title"):
            with self.assertRaisesRegex(Fault, "review_changed"):
                review.reserve_simulation(
                    self.db, {**shown, field: "changed"}, "send", clock=self.clock
                )
        did = review.reserve_simulation(self.db, shown, "send", clock=self.clock)
        with self.assertRaisesRegex(Fault, "not_pending"):
            review.reserve_simulation(self.db, shown, "send", clock=self.clock)
        self.assertEqual(review.observe_simulation(self.db, did, None, clock=self.clock), "unknown")
        other = review.snapshot(self.db, self.make("Other", "request_02")["id"], self.clock)
        with self.assertRaisesRegex(Fault, "repeat_or_unknown"):
            review.reserve_simulation(self.db, other, "send", clock=self.clock)
        self.assertEqual(
            review.observe_simulation(self.db, did, shown["bound"], clock=self.clock), "simulated"
        )

    def test_expiration(self):
        d = self.make()
        self.t += 600
        self.sync(E)
        self.assertEqual(self.ask("drafts")["items"][0]["state"], "expired")
        with self.assertRaisesRegex(Fault, "review_expired"):
            review.snapshot(self.db, d["id"], self.clock)
