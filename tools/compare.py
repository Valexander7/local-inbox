"""Compare two independent owner-supplied synthetic or pseudonymous manifests locally.

Print aggregates and coverage errors only. Don't put names, phones or message text in these files.
"""

import argparse
import json
import re
from collections import Counter

from localinbox.model import Fault, alias, integer, require, strict_json


def manifest(path):
    with open(path, "rb") as stream:
        for index, line in enumerate(stream):
            require(index < 100000 and len(line) <= 512, "size_limit")
            yield strict_json(line)


def observation(data, time_field):
    require(type(data) is dict and set(data) == {"source", "case", time_field}, "unexpected_fields")
    source = alias(data["source"])
    label = data["case"]
    require(type(label) is str and re.fullmatch("[a-zA-Z0-9_-]{1,64}", label), "case_label_required")
    return (source, label), integer(data[time_field], 1)


def compare(reference, indexed, work=()):
    expected = {}
    actual = {}
    seen = Counter()
    maintenance = Counter()
    for row in reference:
        key, at = observation(row, "arrived_ms")
        require(key not in expected, "ambiguous_reference")
        expected[key] = at
    require(expected, "empty_reference")
    for row in indexed:
        key, at = observation(row, "indexed_ms")
        seen[key] += 1
        actual[key] = min(actual.get(key, at), at)
    for row in work:
        require(type(row) is dict and set(row) == {"source", "minutes"}, "unexpected_fields")
        maintenance[alias(row["source"])] += integer(row["minutes"], 0, 1440)
    sources = {key[0] for key in set(expected) | set(actual)} | set(maintenance)
    rows = []
    for src in sorted(sources):
        required = {k for k in expected if k[0] == src}
        found = {k for k in actual if k[0] == src}
        delays = sorted(actual[k] - expected[k] for k in required & found)
        skew = sum(d < 0 for d in delays)
        row = {
            "source": src,
            "expected": len(required),
            "matched": len(required & found),
            "missing": len(required - found),
            "unexpected": len(found - required),
            "duplicates": sum(seen[k] - 1 for k in found),
            "negative_lags": skew,
            "coverage_fraction": len(required & found) / len(required) if required else None,
            "p95_visible_ms": delays[(95 * len(delays) + 99) // 100 - 1]
            if delays and not skew
            else None,
            "maintenance_minutes": maintenance.get(src),
        }
        rows.append(row)
    clean = all(
        r["expected"]
        and not any(r[k] for k in ("missing", "unexpected", "duplicates", "negative_lags"))
        for r in rows
    )
    return {"reference_match": clean, "sources": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("reference")
    parser.add_argument("indexed")
    parser.add_argument("--work")
    args = parser.parse_args()
    try:
        result = compare(
            manifest(args.reference), manifest(args.indexed), manifest(args.work) if args.work else ()
        )
    except (Fault, ValueError, OSError, TypeError):
        print('{"error":"invalid_or_unreadable_manifest"}')
        raise SystemExit(2) from None
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["reference_match"] else 1)
