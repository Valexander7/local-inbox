"""Run the actual GET transport against only an ephemeral TLS loopback fixture.

No application secrets, live accounts, external requests, system trust changes or persistent keys.
"""

import json
import os
import secrets
import ssl
import subprocess
import tempfile
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from localinbox.engine import poll
from localinbox.model import Fault, Source
from localinbox.sms import TWILIO, smsgate, twilio
from localinbox.transport import Reader, basic
from localinbox.vault import open_store

FIX = Path(__file__).resolve().parent.parent / "fixtures"


class Fixtures(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        server = self.server
        server.requests += 1
        if self.headers.get("Authorization") != server.auth:
            self.send_error(401)
            return
        parts = urlsplit(self.path)
        query = parse_qs(parts.query)
        code = server.status
        response = {}
        total = None
        if parts.path == "/inbox":
            response = json.loads((FIX / "android.json").read_bytes())
            total = len(response)
        elif parts.path == "/2010-04-01/Accounts/AC" + "a" * 32 + "/Messages.json":
            data = json.loads((FIX / "sms.json").read_bytes())
            if "To" not in query:
                response = {"messages": [], "next_page_uri": None}
            elif "PageToken" in query:
                response = {"messages": data["messages"][1:], "next_page_uri": None}
            else:
                response = {
                    "messages": data["messages"][:1],
                    "next_page_uri": parts.path
                    + "?"
                    + urlencode({**query, "PageToken": ["page-2"], "Page": ["1"]}, doseq=True),
                }
        else:
            code = 404
        raw = json.dumps(response).encode()
        self.send_response(code)
        if total is not None:
            self.send_header("X-Total-Count", str(total))
        if code == 429:
            self.send_header("Retry-After", "11")
        if code == 302:
            self.send_header("Location", "https://ignore.invalid")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw) + (10 if server.truncated else 0)))
        self.end_headers()
        self.wfile.write(raw)


def checked(ok, msg):
    if not ok:
        raise AssertionError(msg)


def trial(server, cert, home):
    host = "https://127.0.0.1:" + str(server.server_port)
    tw = Source("wire", "twilio", "AC" + "a" * 32, TWILIO, ("+12025550100",))
    phone = Source("lab", "smsgate", "fixture", host, ("+12025550199", "1"))
    local = Reader(host, server.auth, ca=str(cert))

    # The URL and verifier stay fixed on 127.0.0.1. Only the synthetic source label is simulated.
    class BusinessFixture:
        origin = TWILIO
        get = local.get

    tls_ok = False
    try:
        Reader(host, server.auth).get("/inbox")
    except Fault as exc:
        tls_ok = exc.code == "tls_or_encoding_error"
    checked(tls_ok, "untrusted test certificate was accepted")
    with closing(open_store(home / "db", create=True)) as db:
        t = [1798700000]

        def tick():
            return t[0]

        def read(cursor):
            return twilio(tw, BusinessFixture(), cursor, tick)

        first = poll(db, tw, read, clock=tick)
        second = poll(db, phone, lambda since: smsgate(phone, local, since), clock=tick)
        checked((first["changed"], second["changed"]) == (2, 1), "first poll")
        for status, truncated, code in [
            (429, False, "rate_limited"),
            (200, True, "connection_interrupted"),
            (503, False, "unavailable"),
            (302, False, "unexpected_status"),
            (401, False, "authentication_failed"),
        ]:
            server.status = status
            server.truncated = truncated
            old = db.execute("SELECT checkpoint FROM sources WHERE name='wire'").fetchone()[0]
            try:
                poll(db, tw, read, clock=tick)
            except Fault as exc:
                checked(exc.code == code, "unexpected error class " + exc.code)
            else:
                raise AssertionError("error response accepted")
            checkpoint, retry = db.execute(
                "SELECT checkpoint,retry_at FROM sources WHERE name='wire'"
            ).fetchone()
            checked(checkpoint == old, "checkpoint moved after failure")
            if status == 429:
                checked(retry >= t[0] + 11, "Retry-After not respected")
            if status in (302, 401):
                checked(retry is None, "authentication or redirect auto-retried")
            server.status = 200
            server.truncated = False
            t[0] = retry or (t[0] + 1)
            checked(
                poll(db, tw, read, clock=tick, resume=True)["changed"] == 0, "duplicate on recovery"
            )
        checked(db.execute("SELECT count(*) FROM items").fetchone()[0] == 3, "record mismatch")
        print(
            json.dumps(
                {
                    "transport": "TLS on loopback",
                    "data": "synthetic",
                    "get_requests": server.requests,
                    "verified": [
                        "trusted local certificate",
                        "rejected untrusted certificate",
                        "two SMS pages",
                        "Android preview",
                        "429 delay",
                        "truncated response",
                        "503 recovery",
                        "redirect refused",
                        "authentication pause",
                    ],
                    "mutations": 0,
                    "stored": 3,
                }
            )
        )


def main():
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        cert = home / "cert.pem"
        key = home / "key.pem"
        config = home / "lab.cnf"
        config.write_text(
            "[req]\ndistinguished_name=dn\nx509_extensions=ext\n[dn]\n[ext]\n"
            "subjectAltName=IP:127.0.0.1\nbasicConstraints=critical,CA:TRUE\n"
        )
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=127.0.0.1",
                "-config",
                str(config),
                "-keyout",
                str(key),
                "-out",
                str(cert),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=15,
        )
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, key)
        with HTTPServer(("127.0.0.1", 0), Fixtures) as server:
            server.auth = basic("synthetic", secrets.token_hex(24))
            server.status, server.truncated, server.requests = 200, False, 0
            server.socket = tls.wrap_socket(server.socket, server_side=True)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                trial(server, cert, home)
            finally:
                server.shutdown()
                thread.join(timeout=2)


if __name__ == "__main__":
    main()
