import json
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from localinbox.model import Fault, Source
from localinbox.sms import TWILIO, smsgate, twilio

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def fixture(name):
    return json.loads((FIXTURES / (name + ".json")).read_text())


TW = Source("business", "twilio", "AC" + "a" * 32, TWILIO, ("+12025550100",))
AND = Source("android", "smsgate", "android-lab", "https://device.invalid", ("+12025550199", "1"))


class Fake:
    def __init__(self, source, *pages):
        self.origin, self.pages, self.paths = source.origin, list(pages), []

    def get(self, path):
        self.paths.append(path)
        return self.pages.pop(0)


class SmsTest(unittest.TestCase):
    def test_twilio(self):
        r = Fake(TW, (fixture("sms"), {}), ({"messages": [], "next_page_uri": None}, {}))
        batch = twilio(TW, r, clock=lambda: 1798545600)
        self.assertEqual((batch.scanned, len(batch.events)), (2, 2))
        self.assertEqual(batch.events[0].room, "+12025550111")
        self.assertEqual(batch.events[1].ms, 1798533720000)
        self.assertIn("From=%2B12025550100", r.paths[1])
        self.assertEqual(parse_qs(urlsplit(r.paths[0]).query)["To"], [TW.scope[0]])

    def test_wrong_account(self):
        data = fixture("sms")
        data["messages"][1]["account_sid"] = "AC" + "b" * 32
        with self.assertRaisesRegex(Fault, "source_mismatch"):
            twilio(TW, Fake(TW, (data, {})))

    def test_untrusted_next_page(self):
        data = fixture("sms")
        data["next_page_uri"] = "https://wrong.invalid/?To=hello"
        r = Fake(TW, (data, {}))
        with self.assertRaisesRegex(Fault, "unsafe_pagination"):
            twilio(TW, r)
        self.assertEqual(len(r.paths), 1)

    def test_preview(self):
        rows = fixture("android")
        batch = smsgate(AND, Fake(AND, (rows, {"x-total-count": "1"})))
        self.assertEqual(batch.events[0].form, "preview")
        self.assertIn("incoming_only", batch.notes)

    def test_gateway_unstable_identity(self):
        rows = fixture("android") * 2
        with self.assertRaisesRegex(Fault, "ambiguous_gateway_id"):
            smsgate(AND, Fake(AND, (rows, {"x-total-count": "2"})))

    def test_gateway_churn(self):
        rows = fixture("android")
        with self.assertRaisesRegex(Fault, "snapshot_changed"):
            smsgate(AND, Fake(AND, (rows, {"x-total-count": "2"}), ([], {"x-total-count": "1"})))

    def test_separate_sim(self):
        rows = fixture("android")
        rows[0]["simNumber"] = 2
        result = smsgate(AND, Fake(AND, (rows, {"x-total-count": "1"})))
        self.assertFalse(result.events)
        self.assertIn("out_of_scope", result.notes)
