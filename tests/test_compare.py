import unittest

from localinbox.model import Fault
from tools.compare import compare


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.reference = [{"source": "sample", "case": str(i), "arrived_ms": 1000} for i in range(100)]
        self.indexed = [
            {"source": "sample", "case": str(i), "indexed_ms": 1000 + i} for i in range(100)
        ]

    def test_match_latency(self):
        r = compare(self.reference, self.indexed, [{"source": "sample", "minutes": 30}])
        self.assertTrue(r["reference_match"])
        self.assertEqual(r["sources"][0]["p95_visible_ms"], 94)
        self.assertEqual(r["sources"][0]["maintenance_minutes"], 30)

    def test_missing_extra_and_replay(self):
        r = compare(
            self.reference, self.indexed[1:] + [self.indexed[1], dict(self.indexed[0], case="extra")]
        )
        self.assertFalse(r["reference_match"])
        self.assertEqual(
            [r["sources"][0][k] for k in ("missing", "unexpected", "duplicates")], [1, 1, 1]
        )
        self.assertIsNone(r["sources"][0]["maintenance_minutes"])

    def test_duplicate_cannot_hide_missing_message_from_another_source(self):
        reference = [
            {"source": "alpha", "case": "shared", "arrived_ms": 1000},
            {"source": "beta", "case": "shared", "arrived_ms": 1000},
        ]
        indexed = [
            {"source": "alpha", "case": "shared", "indexed_ms": 1010},
            {"source": "alpha", "case": "shared", "indexed_ms": 1020},
        ]

        report = compare(reference, indexed)

        self.assertFalse(report["reference_match"])
        counts = {
            row["source"]: (row["duplicates"], row["missing"]) for row in report["sources"]
        }
        self.assertEqual(counts, {"alpha": (1, 0), "beta": (0, 1)})

    def test_skew(self):
        self.indexed[0]["indexed_ms"] = 999
        r = compare(self.reference, self.indexed)
        self.assertFalse(r["reference_match"])
        self.assertIsNone(r["sources"][0]["p95_visible_ms"])

    def test_no_content(self):
        with self.assertRaisesRegex(Fault, "unexpected_fields"):
            compare(self.reference, [dict(self.indexed[1], body="Private text")])

    def test_no_ambiguous_truth(self):
        with self.assertRaisesRegex(Fault, "ambiguous_reference"):
            compare(self.reference + self.reference, self.indexed)
