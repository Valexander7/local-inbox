"""Private mode tests use transient, generated synthetic material only."""

import hashlib
import hmac
import io
import json
import os
import secrets
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from localinbox.__main__ import serve
from localinbox.api import API, Policy
from localinbox.engine import poll
from localinbox.model import Batch, Fault
from localinbox.vault import copy_store, integrity, open_store
from tests.test_engine import SRC, E
from tests.test_sms import FIXTURES

try:
    import sqlcipher3.dbapi2  # noqa: F401

    SECURE = True
except ImportError:
    SECURE = False


class DirectoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name).resolve()

    def test_link_unsafe(self):
        q = self.path / "alias"
        q.symlink_to(self.path, target_is_directory=True)
        with self.assertRaisesRegex(Fault, "unsafe_directory"):
            open_store(q, create=True)
        (self.path / "demo.sqlite").symlink_to(self.path / "unrelated")
        with self.assertRaisesRegex(Fault, "already_exists"):
            open_store(self.path, create=True)
        self.assertFalse((self.path / "unrelated").exists())

    def test_mode(self):
        self.path.chmod(0o755)
        with self.assertRaisesRegex(Fault, "unsafe_directory"):
            open_store(self.path, create=True)

    def test_invalid_secret_no_plaintext(self):
        with self.assertRaisesRegex(Fault, "invalid_unlock_secret"):
            open_store(self.path, create=True, key=b"x")
        self.assertFalse(list(self.path.iterdir()))

    def test_json_frames(self):
        db = open_store(self.path, create=True)
        self.addCleanup(db.close)
        api = API(db, Policy(None))
        src = io.BytesIO(
            b'{"op":"draft","v":1}\n{"v":1,"op":"read","op":"status"}\n{"op":"status","v":1}\n'
            + b"X" * 65537
            + b"\n"
        )
        with patch("localinbox.__main__.emit") as emit:
            serve(api, src)
        self.assertEqual(
            [item.args[0].get("error") for item in emit.call_args_list],
            ["drafts_not_permitted", "duplicate_json_key", None, "invalid_frame"],
        )

    def test_missing_encryption_dependency(self):
        with patch.dict(sys.modules, {"sqlcipher3": None}):
            with self.assertRaisesRegex(Fault, "sqlcipher_required"):
                open_store(self.path, create=True, key=secrets.token_hex().encode())
            self.assertEqual(list(self.path.iterdir()), [])


@unittest.skipUnless(SECURE, "Install the locked SQLCipher dependency for private tests")
class EncryptedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name).resolve()
        self.key = secrets.token_hex(32).encode()

    def test_database_and_backup(self):
        db = open_store(self.path, key=self.key, create=True)
        try:
            poll(db, SRC, lambda _: Batch([E], "cursor"))
            self.assertTrue(integrity(db, True)["encrypted"])
            copy_store(db, self.path / "copy", self.key)
            with self.assertRaisesRegex(Fault, "scope_required"):
                API(db, Policy(None))
        finally:
            db.close()
        for root in (self.path, self.path / "copy"):
            p = root / "private.vault"
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(E.body.encode(), p.read_bytes())
            self.assertFalse(p.read_bytes().startswith(b"SQLite format"))
            with self.assertRaises(Fault):
                open_store(root, key=secrets.token_hex().encode())
            restored = open_store(root, key=self.key)
            try:
                self.assertEqual(restored.execute("SELECT body FROM items").fetchone()[0], E.body)
            finally:
                restored.close()

    def invoke(self, *args, appsecret=None, payload=None, ok=True):
        handles = []

        def pipe(key):
            r, w = os.pipe()
            os.write(w, key + b"\n")
            os.close(w)
            handles.append(r)
            return str(r)

        command = [
            sys.executable,
            "-m",
            "localinbox",
            "--home",
            str(self.path),
            "--private",
            "--unlock-fd",
            pipe(self.key),
            *map(str, args),
        ]
        if appsecret:
            command += ["--secret-fd", pipe(appsecret)]
        try:
            result = subprocess.run(
                command, pass_fds=handles, input=payload or b"", capture_output=True, timeout=15
            )
        finally:
            for fd in handles:
                os.close(fd)
        self.assertNotIn(self.key, result.stdout + result.stderr)
        if appsecret:
            self.assertNotIn(appsecret, result.stdout + result.stderr)
        self.assertEqual(result.returncode, 0 if ok else 2, result.stdout[:180])
        return json.loads(result.stdout)

    def file(self, name, value):
        path = self.path / name
        path.write_bytes(value)
        path.chmod(0o600)
        return path

    def test_cli_signed_event_to_scoped_agent(self):
        appsecret = secrets.token_hex().encode()
        cfg = self.file(
            "config",
            json.dumps(
                {
                    "name": "testpage",
                    "kind": "messenger-page",
                    "scope": ["100010001"],
                    "owner": "100010001",
                    "origin": "meta-signed-v1",
                }
            ).encode(),
        )
        raw = (FIXTURES / "page.json").read_bytes()
        payload = self.file("input", raw)
        signature = self.file(
            "signature", b"sha256=" + hmac.new(appsecret, raw, hashlib.sha256).hexdigest().encode()
        )
        self.assertTrue(self.invoke("init")["encrypted"])
        self.assertEqual(
            self.invoke("ingest", cfg, payload, signature, appsecret=appsecret)["changed"], 3
        )
        self.assertEqual(
            self.invoke("ingest", cfg, payload, signature, appsecret=appsecret)["changed"], 0
        )
        req = b'{"v":1,"op":"chats"}\n'
        self.assertEqual(self.invoke("agent", payload=req)["result"]["items"], [])
        row = self.invoke("chats")["result"]["items"][0]
        self.assertEqual(
            self.invoke("agent", "--allow-chat", row["chat"], payload=req)["result"]["items"], [row]
        )
        bad = self.file("changed", raw + b" ")
        self.assertEqual(
            self.invoke("ingest", cfg, bad, signature, appsecret=appsecret, ok=False)["error"],
            "invalid_signature",
        )
        self.assertEqual(self.invoke("metrics")["unhealthy"], 0)
        self.assertFalse((self.path / "demo.sqlite").exists())

    def test_revoked_grant(self):
        db = open_store(self.path, key=self.key, create=True)
        self.addCleanup(db.close)
        poll(db, SRC, lambda _: Batch([E], "initial"))
        ch = db.execute("SELECT id FROM chats").fetchone()[0]
        api = API(db, Policy(frozenset({ch}), True))

        def lost(_):
            raise Fault("access_lost")

        with self.assertRaisesRegex(Fault, "access_lost"):
            poll(db, SRC, lost)
        result = api.call({"op": "chats", "v": 1})
        self.assertEqual(result["coverage"][0]["error"], "access_lost")
        self.assertEqual(result["result"]["items"], [])
        with self.assertRaisesRegex(Fault, "source_revoked"):
            api.call({"op": "read", "v": 1, "chat": ch})

    def test_isolated_credential_and_snapshot(self):
        from dataclasses import replace

        from localinbox import credentials

        slot = self.path / "reader"
        value = secrets.token_hex(24).encode()
        phrase = secrets.token_hex().encode()
        credentials.enroll(slot, SRC, None, value, phrase)
        self.assertEqual(credentials.unlock(slot, SRC, None, phrase), value)
        self.assertNotIn(value, (slot / "reader.vault").read_bytes())
        for changed in (
            replace(SRC, origin="https://different.invalid"),
            replace(SRC, owner="other"),
            replace(SRC, scope=("!else:sample.invalid",)),
        ):
            with self.assertRaisesRegex(Fault, "slot_mismatch"):
                credentials.unlock(slot, changed, None, phrase)
        with self.assertRaisesRegex(Fault, "destination_not_empty"):
            credentials.enroll(slot, SRC, None, value, phrase)
        db = open_store(self.path / "inbox", create=True, key=self.key)
        self.addCleanup(db.close)
        copy_store(db, self.path / "backup", self.key)
        self.assertEqual([p.name for p in (self.path / "backup").iterdir()], ["private.vault"])
