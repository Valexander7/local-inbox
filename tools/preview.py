"""Build a deterministic, self-contained demonstration from only the packaged synthetic data."""

import argparse
import base64
import hashlib
import tempfile
from pathlib import Path

from localinbox.api import API, Policy
from localinbox.demo import seed
from localinbox.model import canonical
from localinbox.vault import open_store

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "try.html"


def render():
    with tempfile.TemporaryDirectory() as tmp:
        db = open_store(Path(tmp).resolve(), create=True)
        try:
            seed(db)
            api = API(db, Policy(None))
            rows = api.call({"v": 1, "op": "chats"})["result"]["items"]
            for row in rows:
                row["rows"] = api.call({"v": 1, "op": "read", "chat": row["chat"]})["result"]["items"]
        finally:
            db.close()
    desktop = ROOT / "desktop"
    css = (desktop / "style.css").read_text()
    js = (
        (desktop / "app.js")
        .read_text()
        .replace("@@SNAPSHOT@@", canonical(rows).replace("<", r"\u003c"))
    )
    html = (desktop / "index.html").read_text()
    for name, body in (("CSS", css), ("JS", js)):
        check = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        html = html.replace("@@" + name + "@@", body).replace("@@" + name + "_HASH@@", check)
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        if OUT.read_text() != render():
            raise SystemExit("The preview and fixtures differ. Run python3 -m tools.preview.")
    else:
        OUT.write_text(render())
