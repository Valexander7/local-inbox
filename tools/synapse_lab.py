"""Optional isolated interoperability check. Creates no TCP listener or real messages.

This separate development harness never accepts an origin, real token or existing directory.
The only activity is creating a temporary dummy user, a private empty room and its room names.
"""

import http.client
import importlib.metadata
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from localinbox import matrix
from localinbox.engine import poll
from localinbox.model import Source, strict_json
from localinbox.vault import open_store

SERVER = "inbox-lab.invalid"


class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__(SERVER, timeout=10)
        self.path = str(path)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


class Lab:
    origin = "https://" + SERVER
    token = None
    reads = 0
    backfills = 0
    small_window = False

    def __init__(self, path):
        self.path = path

    def api(self, verb, path, body=None):
        conn = UnixHTTP(self.path)
        headers = {
            "Content-Type": "application/json",
            "X-Forwarded-For": "127.0.0.1",
            "X-Forwarded-Proto": "https",
        }
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        try:
            conn.request(verb, path, json.dumps(body).encode() if body is not None else None, headers)
            response = conn.getresponse()
            data = json.loads(response.read())
            if response.status != 200:
                raise RuntimeError(f"Synapse returned {response.status} {data.get('errcode', '')}")
            return data
        finally:
            conn.close()

    def get(self, path):
        if self.small_window and path.startswith(matrix.BASE + "/sync?"):
            query = {k: v[0] for k, v in parse_qs(urlsplit(path).query).items()}
            opts = json.loads(query["filter"])
            opts["room"]["timeline"]["limit"] = 1
            query["filter"] = json.dumps(opts)
            path = matrix.BASE + "/sync?" + urlencode(query)
        if "/messages?" in path:
            self.backfills += 1
        self.reads += 1
        return self.api("GET", path), {}


def run(folder, path):
    lab = Lab(path)
    for _ in range(80):
        try:
            lab.api("GET", "/_matrix/client/versions")
            break
        except (FileNotFoundError, ConnectionRefusedError):
            time.sleep(0.1)
    else:
        raise RuntimeError("No local Synapse socket")
    account = lab.api(
        "POST",
        matrix.BASE + "/register",
        {
            "auth": {"type": "m.login.dummy"},
            "username": "fixture",
            "password": secrets.token_urlsafe(32),
            "inhibit_login": False,
        },
    )
    lab.token = account["access_token"]
    room = lab.api(
        "POST",
        matrix.BASE + "/createRoom",
        {
            "visibility": "private",
            "preset": "private_chat",
            "name": "Local fixture",
            "creation_content": {"m.federate": False},
        },
    )["room_id"]
    src = Source("laboratory", "matrix", account["user_id"], lab.origin, (room,))
    db = open_store(folder / "store", create=True)
    try:

        def step():
            return poll(db, src, lambda cp: matrix.sync(db, src, lab, cp))

        initial = step()
        anchor = strict_json(db.execute("SELECT checkpoint FROM sources").fetchone()[0])
        if room not in anchor["heads"]:
            raise RuntimeError("Missing initial head")
        for i in range(3):
            lab.api(
                "PUT",
                matrix.BASE + "/rooms/" + quote(room, safe="") + "/state/m.room.name",
                {"name": "Fixture revision " + str(i)},
            )
        lab.small_window = True
        resumed = step()
        quiet = step()
        if lab.backfills < 1 or resumed["scanned"] < 3 or quiet["scanned"] != 0:
            raise RuntimeError("Expected a closed gap and then an empty delta")
        print(
            json.dumps(
                {
                    "server": "Synapse",
                    "version": importlib.metadata.version("matrix-synapse"),
                    "interface": "isolated Unix socket",
                    "read_requests": lab.reads,
                    "initial_state_events": initial["scanned"],
                    "history_pages": lab.backfills,
                    "recovered_name_changes": resumed["scanned"],
                    "quiet_delta": quiet["scanned"],
                    "message_submissions": 0,
                },
                sort_keys=True,
            )
        )
    finally:
        db.close()


def main():
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="li-", dir="/tmp") as tmp:
        folder = Path(tmp).resolve()
        path = folder / "matrix.sock"
        cfg = {
            "server_name": SERVER,
            "pid_file": str(folder / "pid"),
            "listeners": [
                {
                    "type": "http",
                    "path": str(path),
                    "mode": 0o600,
                    "resources": [{"names": ["client"], "compress": False}],
                }
            ],
            "database": {"name": "sqlite3", "args": {"database": str(folder / "matrix.db")}},
            "media_store_path": str(folder / "media"),
            "report_stats": False,
            "enable_registration": True,
            "enable_registration_without_verification": True,
            "federation_domain_whitelist": [],
            "trusted_key_servers": [],
            "suppress_key_server_warning": True,
            "url_preview_enabled": False,
            "signing_key_path": str(folder / "lab.signing.key"),
            "enable_metrics": False,
            "macaroon_secret_key": secrets.token_hex(32),
            "send_federation": False,
        }
        config = folder / "homeserver.yaml"
        config.write_text(json.dumps(cfg))
        command = [sys.executable, "-m", "synapse.app.homeserver", "-c", str(config)]
        env = {"PATH": os.environ["PATH"], "HOME": tmp, "TMPDIR": tmp, "PYTHONDONTWRITEBYTECODE": "1"}
        with (folder / "lab.log").open("w+") as log:
            setup = subprocess.run(
                command + ["--generate-missing-configs"],
                cwd=folder,
                env=env,
                stdout=log,
                stderr=log,
                timeout=20,
            )
            if setup.returncode:
                log.seek(0)
                print("Local lab setup returned", setup.returncode)
                raise RuntimeError("Local configuration failed")
            server = subprocess.Popen(command, cwd=folder, env=env, stdout=log, stderr=log)
            try:
                run(folder, path)
            except RuntimeError:
                log.seek(0)
                for line in log.readlines()[-55:]:
                    if (
                        "Error:" in line or "Exception:" in line or '  File "' in line
                    ) and "token" not in line.lower():
                        print(line.strip()[:190])
                raise
            finally:
                server.terminate()
                try:
                    server.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


if __name__ == "__main__":
    main()
