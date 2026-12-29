"""Synthetic desktop IPC, deliberately separate from all operator methods."""

import subprocess
from pathlib import Path

from .model import Fault, canonical, require, strict_json

ROOT = Path(__file__).resolve().parent.parent


def run(api, *, smoke=False):
    require(api.demo and not api.policy.owner, "demo_only")
    binary = ROOT / "build" / "LocalInbox"
    require(binary.is_file(), "build_desktop_first")
    args = [str(binary), str(ROOT / "docs" / "try.html")]
    if smoke:
        args.append("--smoke")
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            while True:
                frame = proc.stdout.readline(65537)
                if not frame:
                    break
                require(len(frame) <= 65536 and frame.endswith(b"\n"), "invalid_frame")
                try:
                    obj = strict_json(frame)
                    require(
                        obj.get("op") in ("read", "draft", "drafts", "chats"), "invalid_desktop_method"
                    )
                    data = api.call(obj)
                except Fault as exc:
                    data = {"ok": False, "error": exc.code, "synthetic": True}
                proc.stdin.write((canonical(data) + "\n").encode())
                proc.stdin.flush()
            code = proc.wait()
            require(code == 0, "desktop_failed_" + str(code))
        finally:
            if proc.poll() is None:
                proc.terminate()
