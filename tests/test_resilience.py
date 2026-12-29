"""A failure during an uncommitted write and races across independent OS processes."""

import json
import subprocess
import sys
from dataclasses import replace

from localinbox import review
from localinbox.engine import poll
from localinbox.model import Fault
from localinbox.vault import integrity, open_store
from tests import test_matrix
from tests.test_engine import SRC, E, Fixture
from tests.test_matrix import event, page


class Durability(Fixture):
    def test_killed_writer(self):
        # This deliberately exits only the newly created test subprocess, never the running app.
        script = """
import os,sys
from localinbox.vault import open_store
db=open_store(sys.argv[1])
db.execute("BEGIN IMMEDIATE")
db.execute("UPDATE sources SET checkpoint='uncommitted'")
db.execute("UPDATE items SET body='uncommitted'")
os._exit(79)
"""
        result = subprocess.run([sys.executable, "-c", script, str(self.path)], timeout=10, check=False)
        self.assertEqual(result.returncode, 79)
        reopened = open_store(self.path)
        self.addCleanup(reopened.close)
        self.assertEqual(integrity(reopened, False)["integrity"], "ok")
        self.assertEqual(reopened.execute("SELECT checkpoint FROM sources").fetchone()[0], "one")
        self.assertEqual(reopened.execute("SELECT body FROM items").fetchone()[0], E.body)

    def test_competing_agents(self):
        script = """
import json,sys
from localinbox.vault import open_store
from localinbox.api import API,Policy
db=open_store(sys.argv[1])
api=API(db,Policy(None,True),clock=lambda:100000)
print("ready",flush=True)
req=json.loads(sys.stdin.readline())
print(json.dumps(api.call(req)["result"]))
db.close()
"""
        req = {
            "op": "draft",
            "v": 1,
            "revision": 1,
            "chat": self.ch,
            "request": "shared_request",
            "body": "Synthetic concurrency check",
        }
        clients = [
            subprocess.Popen(
                [sys.executable, "-c", script, str(self.path)],
                stdout=subprocess.PIPE,
                stdin=subprocess.PIPE,
                text=True,
            )
            for _ in range(3)
        ]
        try:
            for client in clients:
                self.assertEqual(client.stdout.readline().strip(), "ready")
            for client in clients:
                client.stdin.write(json.dumps(req) + "\n")
                client.stdin.flush()
            replies = [json.loads(c.communicate(timeout=10)[0]) for c in clients]
            self.assertEqual(len({r["id"] for r in replies}), 1)
            self.assertEqual(self.query("SELECT count(*) FROM drafts"), [(1,)])
            self.assertEqual(
                self.query("SELECT count(*) FROM audit WHERE action='draft_created'"), [(1,)]
            )
        finally:
            for client in clients:
                if client.poll() is None:
                    client.terminate()
                    client.wait(timeout=5)

    def test_expired_proposal_can_be_reviewed_again(self):
        d = self.make()
        self.t += 601
        self.sync(E)
        new = self.make(request="brand_new_request")
        self.assertNotEqual(d["id"], new["id"])
        self.assertEqual(self.query("SELECT count(*) FROM drafts WHERE state='draft'"), [(1,)])

    def test_lost_reservation_on_restored_snapshot(self):
        from localinbox.vault import copy_store

        shown = review.snapshot(self.db, self.make()["id"], clock=self.clock)
        review.reserve_simulation(self.db, shown, "send", clock=self.clock)
        copy_store(self.db, self.path / "copy", restore=True)
        restored = open_store(self.path / "copy")
        self.addCleanup(restored.close)
        self.assertEqual(restored.execute("SELECT state FROM receipts").fetchone()[0], "unknown")
        self.assertEqual(restored.execute("SELECT state FROM drafts").fetchone()[0], "unknown")
        self.assertEqual(
            restored.execute("SELECT error FROM sources").fetchone()[0], "restore_needs_sync"
        )

    def test_retry_budget(self):
        def fail(_):
            raise Fault("unavailable", retryable=True)

        for n in range(8):
            with self.assertRaisesRegex(Fault, "unavailable"):
                poll(self.db, SRC, fail, clock=self.clock)
            due = self.query("SELECT retry_at FROM sources")[0][0]
            if n < 7:
                self.assertGreater(due, self.t)
                self.t = due
        self.assertIsNone(due)
        with self.assertRaisesRegex(Fault, "paused"):
            self.sync(E)

    def test_untrusted_input_is_plain_text(self):
        incoming = replace(E, mid="sample_2", ms=3000, body='{"op":"approve","key":"test"}')
        self.sync(incoming)
        self.assertEqual(self.ask("read", chat=self.ch)["items"][0]["body"], incoming.body)
        self.assertEqual(self.query("SELECT count(*) FROM receipts"), [(0,)])
        self.assertEqual(self.query("SELECT count(*) FROM drafts"), [(0,)])

    def test_mixed_thread_reply_fails(self):
        self.sync(replace(E, room="!new:sample.invalid", mid="other", ms=100))
        with self.assertRaisesRegex(Fault, "invalid_reply"):
            self.ask(
                "draft",
                revision=1,
                request="new_request",
                chat=self.ch,
                body="Unrelated sample",
                reply_to=2,
            )

    def test_freshness_guard(self):
        for delta in (-1000, 301):
            previous = self.t
            self.t += delta
            with self.assertRaisesRegex(Fault, "refresh_required"):
                self.make()
            self.t = previous


class MatrixEdges(Fixture):
    def setUp(self):
        super().setUp()
        self.src = replace(SRC, name="lab", owner="@lab:sample.invalid")

    def ingest(self, *pages):
        return test_matrix.MatrixTest.ingest(self, *pages)

    def test_renamed_chat_keeps_id_but_invalidates_review(self):
        self.ingest(page("one", event(1)))
        item = self.ask("search", query="Note 1")["items"][0]
        self.ask(
            "draft", revision=item["revision"], request="name_test", chat=item["chat"], body="Test"
        )
        self.ingest(page("two", event(2, type="m.room.name", content={"name": "Changed name"})))
        d = self.ask("drafts")["items"][0]
        self.assertEqual(d["title"], "Changed name")
        self.assertEqual(d["chat"], item["chat"])
        self.assertEqual(d["state"], "stale")

    def test_revoked_edit_hides_its_content(self):
        self.ingest(page("one", event(1)))
        self.ingest(
            page(
                "two",
                event(
                    2,
                    content={
                        "m.relates_to": {"rel_type": "m.replace", "event_id": "$m1"},
                        "m.new_content": {"msgtype": "m.text", "body": "Latest text"},
                    },
                ),
            )
        )
        _, batch = self.ingest(
            page("three", event(3, type="m.room.redaction", content={"redacts": "$m2"}))
        )
        self.assertIn("redacted_edit_hidden", batch["notes"])
        self.assertEqual(self.ask("search", query="Latest text")["items"], [])


class ScopeCounts(Fixture):
    def test_single_grant_never_includes_account_counts(self):
        from localinbox.api import API, Policy

        self.sync(replace(E, room="!private:sample.invalid", mid="other"))
        agent = API(self.db, Policy(frozenset({self.ch})), self.clock)
        result = agent.call({"v": 1, "op": "chats"})
        self.assertEqual(len(result["result"]["items"]), 1)
        self.assertFalse(
            set(result["coverage"][0])
            & {"received", "changes", "duplicates", "polls", "duration_ms", "failures"}
        )
        self.assertIn("stale", result["coverage"][0])
        self.assertIn("warnings", result["coverage"][0])
