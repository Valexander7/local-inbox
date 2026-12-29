import hashlib
import hmac
import json
import secrets
import unittest

from localinbox import business
from localinbox.model import Fault, Source
from tests.test_sms import fixture

WA = Source("work", "whatsapp-business", "10000000001", business.ORIGIN, ("300000003",))
PAGE = Source("page", "messenger-page", "100010001", business.ORIGIN, ("100010001",))


def signed(source, data, tamper=False):
    key = secrets.token_bytes(32)
    raw = json.dumps(data).encode()
    signature = "sha256=" + hmac.new(key, raw, hashlib.sha256).hexdigest()
    return business.receive(source, raw + (b" " if tamper else b""), signature, key)


class BusinessTests(unittest.TestCase):
    def test_whatsapp_without_number(self):
        batch = signed(WA, fixture("business"))
        self.assertEqual(len(batch.events), 2)
        self.assertEqual(batch.events[0].room, "bsuid:ZZ.100010001")
        self.assertIn("history_unverified", batch.notes)

    def test_no_guessing_identity(self):
        data = fixture("business")
        del data["entry"][0]["changes"][0]["value"]["messages"][0]["from_user_id"]
        data["entry"][0]["changes"][0]["value"]["messages"][0]["from"] = "12025550100"
        events = signed(WA, data).events
        self.assertNotEqual(events[0].room, events[1].room)

    def test_wrong_business_line(self):
        data = fixture("business")
        data["entry"][0]["changes"][0]["value"]["metadata"]["phone_number_id"] = "999"
        with self.assertRaisesRegex(Fault, "wrong_business_number"):
            signed(WA, data)

    def test_page_echo(self):
        items = signed(PAGE, fixture("page")).events
        self.assertEqual([e.direction for e in items], ["in", "out", "in"])
        self.assertEqual({e.room for e in items}, {"200020002"})

    def test_page_scope(self):
        data = fixture("page")
        data["entry"][0]["messaging"][0]["recipient"]["id"] = "000"
        with self.assertRaisesRegex(Fault, "wrong_page"):
            signed(PAGE, data)

    def test_signed_bytes_required(self):
        for src, filename in ((PAGE, "page"), (WA, "business")):
            with self.assertRaisesRegex(Fault, "invalid_signature"):
                signed(src, fixture(filename), True)
