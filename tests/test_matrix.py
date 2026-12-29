import json
from dataclasses import replace
from urllib.parse import parse_qs, urlsplit

from localinbox import matrix
from localinbox.engine import poll
from localinbox.model import Fault
from tests.test_engine import SRC, E, Fixture
from tests.test_sms import Fake


def event(index, **attrs):
    return {
        "event_id": f"$m{index}",
        "sender": E.sender,
        "type": "m.room.message",
        "origin_server_ts": 2000 + index,
        "content": {"msgtype": "m.text", "body": f"Note {index}"},
        **attrs,
    }


def page(token, *events, limited=False):
    return {
        "next_batch": token,
        "rooms": {
            "join": {
                E.room: {
                    "timeline": {"limited": limited, "prev_batch": "history", "events": list(events)}
                }
            }
        },
    }


class MatrixTest(Fixture):
    def setUp(self):
        super().setUp()
        self.src = replace(SRC, name="lab", owner="@lab:sample.invalid")

    def ingest(self, *pages):
        reader = Fake(self.src, ({"user_id": self.src.owner}, {}), *((p, {}) for p in pages))
        result = poll(
            self.db, self.src, lambda cp: matrix.sync(self.db, self.src, reader, cp), clock=self.clock
        )
        return reader.paths, result

    def test_limited_timeline(self):
        paths, _ = self.ingest(page("one", event(1)))
        args = parse_qs(urlsplit(paths[1]).query)
        self.assertEqual(args["set_presence"], ["offline"])
        self.assertEqual(json.loads(args["filter"][0])["room"]["rooms"], [E.room])
        paths, res = self.ingest(
            page("two", event(4), limited=True),
            {"chunk": [event(3)], "end": "more"},
            {"chunk": [event(2), event(1)]},
        )
        self.assertEqual(res["changed"], 3)
        self.assertIn("since=one", paths[1])
        self.assertIn("/messages?", paths[2])
        self.assertEqual(
            self.query("SELECT remote FROM items WHERE remote LIKE '$m%' ORDER BY id"),
            [("$m1",), ("$m2",), ("$m3",), ("$m4",)],
        )

    def test_gap_pauses(self):
        self.ingest(page("one", event(1)))
        with self.assertRaisesRegex(Fault, "history_gap"):
            self.ingest(page("two", event(9), limited=True), {"chunk": [event(8)]})
        cp = self.query("SELECT checkpoint FROM sources WHERE name='lab'")[0][0]
        self.assertEqual(json.loads(cp)["since"], "one")

    def test_identity_rejected_before_sync(self):
        reader = Fake(self.src, ({"user_id": "@wrong:example.invalid"}, {}))
        with self.assertRaisesRegex(Fault, "source_mismatch"):
            matrix.sync(self.db, self.src, reader)
        self.assertEqual(len(reader.paths), 1)

    def test_edit_and_redaction(self):
        self.ingest(page("one", event(1)))
        self.ingest(
            page(
                "two",
                event(
                    2,
                    content={
                        "m.relates_to": {"rel_type": "m.replace", "event_id": "$m1"},
                        "m.new_content": {"msgtype": "m.text", "body": "Updated"},
                    },
                ),
            )
        )
        self.assertEqual(len(self.ask("search", query="Updated")["items"]), 1)
        self.ingest(page("three", event(3, type="m.room.redaction", content={"redacts": "$m1"})))
        self.assertFalse(self.ask("search", query="Updated")["items"])

    def test_unrelated_room(self):
        p = page("one", event(1))
        p["rooms"]["join"]["!other:sample.invalid"] = {"timeline": {"events": [event(20)]}}
        self.ingest(p)
        self.assertFalse(self.ask("search", query="Note 20")["items"])

    def test_encryption_and_malicious_edit(self):
        _, res = self.ingest(
            page(
                "one",
                event(1),
                event(2, type="m.room.encrypted", content={"ciphertext": "hidden"}),
                event(
                    3,
                    sender="@imposter:sample.invalid",
                    content={
                        "m.relates_to": {"rel_type": "m.replace", "event_id": "$m1"},
                        "m.new_content": {"msgtype": "m.text", "body": "False edit"},
                    },
                ),
            )
        )
        self.assertIn("encrypted_unsupported", res["notes"])
        self.assertIn("unresolved_edit", res["notes"])
        self.assertFalse(self.ask("search", query="hidden")["items"])
        self.assertTrue(self.ask("search", query="Note 1")["items"])
        self.assertFalse(self.ask("search", query="False edit")["items"])
