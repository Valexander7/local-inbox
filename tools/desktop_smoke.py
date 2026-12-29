"""Check the hidden Mac view, its IPC and an independent readback on a throwaway demo."""

import tempfile
from pathlib import Path

from localinbox import demo, desktop
from localinbox.api import API, Policy
from localinbox.vault import open_store


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        db = open_store(root, create=True)
        try:
            demo.seed(db)
            desktop.run(API(db, Policy(None, True)), smoke=True)
        finally:
            db.close()
        fresh = open_store(root)
        try:
            rows = fresh.execute("""SELECT c.title,d.body,d.state FROM drafts d
                                JOIN chats c ON c.id=d.chat""").fetchall()
            if [tuple(x) for x in rows] != [("Studio planning", "Mac laboratory draft", "draft")]:
                raise RuntimeError("Mac draft did not match")
            print("Mac WebKit, stdio and independent draft readback passed")
        finally:
            fresh.close()


if __name__ == "__main__":
    main()
