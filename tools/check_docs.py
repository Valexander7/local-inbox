"""Offline checks for the packaged report, its local evidence files, sources and calculator."""

import base64
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def check(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def validate(path, link):
    url = urlsplit(link)
    if url.scheme == "https":
        check(url.netloc and not url.username, "bad public link")
        return
    if link.startswith(("data:image/svg+xml;base64,", "#")):
        return
    check(
        not url.scheme and not url.netloc and not link.startswith("/"),
        "nonportable link in " + path.name,
    )
    dest = (path.parent / unquote(url.path)).resolve()
    check(dest.is_relative_to(ROOT) and dest.is_file(), "missing local target: " + link)


class Links(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.ids = set()
        self.anchors = set()
        self.count = 0

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if "id" in data:
            check(data["id"] not in self.ids, "duplicate HTML ID")
            self.ids.add(data["id"])
        for key in ("href", "src"):
            if key not in data:
                continue
            link = data[key]
            if link.startswith("#"):
                self.anchors.add(link[1:])
            if link.startswith("https:"):
                check(tag == "a", "external asset")
                self.count += 1
            validate(self.path, link)


def main():
    for p in [ROOT / "README.md", ROOT / "CONTRIBUTING.md", *DOCS.glob("*.md")]:
        body = p.read_text()
        check(
            len(body) > 500 and not any(d in body for d in ("\u2014", "\u2013")),
            "document check " + p.name,
        )
        for target in re.findall(r"\]\(([^)]+)\)", body):
            validate(p, target)
    for name in ("report.html", "try.html"):
        p = DOCS / name
        body = p.read_text()
        check("@@" not in body and "connect-src 'none'" in body, "unfinished HTML")
        links = Links(p)
        links.feed(body)
        check(links.anchors.issubset(links.ids), "missing anchor")
        for tag in ("script", "style"):
            match = re.findall("<" + tag + ">(.*?)</" + tag + ">", body, re.DOTALL)
            check(len(match) == 1, "unexpected script or style")
            actual = base64.b64encode(hashlib.sha256(match[0].encode()).digest()).decode()
            check("sha256-" + actual in body, "inconsistent local integrity policy")
        if name == "report.html":
            check(links.count >= 50, "missing references")
            check(
                base64.b64encode((DOCS / "architecture.svg").read_bytes()).decode() in body,
                "diagram drift",
            )
    tree = ElementTree.parse(DOCS / "architecture.svg")
    check(tree.getroot().get("viewBox") is not None, "broken diagram")
    evidence = DOCS / "evidence"
    for f in evidence.glob("*.json"):
        json.loads(f.read_text())
    readers = json.loads((evidence / "readers.json").read_text())["readers"]
    check(len(readers) == 5, "missing reader")
    for row in readers:
        check(row["observed"] == row["expected"] == row["replays_suppressed"] == 100, "reader coverage")
        check(row["recovered"] == row["forced_interruptions"] == 5, "reader reconnect")
        check(row["missing"] == row["unexpected"] == 0, "reader discrepancies")
    for f in [*evidence.glob("paced*.json"), evidence / "burst.json"]:
        stats = json.loads(f.read_text())
        check(
            stats["missing"]
            == stats["unexpected"]
            == stats["largest_count_mismatch"]
            == stats["backup_mismatches"]
            == 0,
            "lost records",
        )
        check(
            stats["size"] * stats["cycles"] == stats["backup_items"] == stats["distinct_found"],
            "count mismatch",
        )
        check(stats["recovered_on_first_retry"] == stats["disconnects"], "recovery mismatch")
    for lock, name in (
        ("requirements.lock", "storage"),
        ("requirements-mcp.lock", "mcp"),
        ("tools/synapse-lab.lock", "synapse-lab"),
    ):
        raw = (ROOT / lock).read_text()
        installed = json.loads((evidence / (name + ".json")).read_text())
        check(
            dict(re.findall(r"^([\w.-]+)==([^\s\\]+)", raw, re.M))
            == {d["name"]: d["version"] for d in installed},
            "dependency inventory mismatch",
        )
        check(all(d["license"] for d in installed) and "--hash=sha256:" in raw, "review licenses")
    inputs = json.loads((evidence / "estimates.json").read_text())
    for opt, pair in zip(inputs["options"], [(180, 360), (320, 632), (160, 316)], strict=True):
        totals = tuple(sum(row[i] for row in opt["build"]) for i in range(2))
        check(totals == pair, "cost model mismatch")
        for j, n in enumerate(totals):
            value = (n + 12 * opt["monthly"][j]) * 1500
            check(f"₱{value:,}" in (DOCS / "budget.md").read_text(), "incorrect labor estimate")
    print("Offline report, references, model, lock inventories and measurements agree")


if __name__ == "__main__":
    main()
