"""End-to-end agent rehearsal in a brand-new temporary directory, with synthetic text only."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def example():
    with tempfile.TemporaryDirectory() as folder:
        home = Path(folder).resolve()
        command = [sys.executable, "-m", "localinbox", "--home", str(home)]
        subprocess.run([*command, "demo"], cwd=ROOT, check=True, capture_output=True, timeout=15)
        with subprocess.Popen(
            [*command, "agent", "--permit-drafts"],
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        ) as child:

            def call(op, **kw):
                child.stdin.write(json.dumps({"v": 1, "op": op, **kw}) + "\n")
                child.stdin.flush()
                reply = json.loads(child.stdout.readline())
                if not (reply["ok"] and reply["synthetic"] and reply["outbound"] == "disabled"):
                    raise RuntimeError("Unexpected agent response")
                return reply

            try:
                status = call("status")
                page = call("chats", limit=3)["result"]
                rows = page["items"]
                while page["next"]:
                    page = call("chats", limit=3, cursor=page["next"])["result"]
                    rows.extend(page["items"])
                match = call("search", query="side entrance")["result"]["items"]
                if len(match) != 1:
                    raise RuntimeError("Need one exact fixture")
                chat = match[0]["chat"]
                context = call("read", chat=chat)["result"]
                if not any(x["id"] == match[0]["id"] for x in context["items"]):
                    raise RuntimeError("Target missing in context")
                args = {
                    "chat": chat,
                    "revision": context["revision"],
                    "reply_to": match[0]["id"],
                    "request": "offline_example_01",
                    "body": "Sample draft for the side entrance.",
                }
                proposal = call("draft", **args)["result"]
                same = call("draft", **args)["result"]
                saved = call("drafts", chat=chat)["result"]["items"]
                if proposal != same or len(saved) != 1 or saved[0]["body"] != args["body"]:
                    raise RuntimeError("Idempotent draft verification failed")
                return {
                    "synthetic": True,
                    "sources": [
                        {"source": r["name"], "limits": r["warnings"]} for r in status["coverage"]
                    ],
                    "visible_chats": len(rows),
                    "topic_matches": len(match),
                    "messages_read": len(context["items"]),
                    "recipient": proposal["title"],
                    "saved_drafts": len(saved),
                    "repeat_created_another_draft": False,
                    "network_submissions": 0,
                }
            finally:
                child.stdin.close()
                child.wait(timeout=5)


if __name__ == "__main__":
    print(json.dumps(example(), indent=2))
