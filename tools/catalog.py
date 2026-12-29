"""Optional evidence refresh. Only public GitHub repository metadata, never account or source files."""

import json
import ssl
import time
from datetime import UTC, datetime
from http.client import HTTPSConnection

REPOSITORIES = (
    "beeper/self-host",
    "beeper/bridge-manager",
    "beeper/cli",
    "beeper/desktop-api-python",
    "beeper/desktop-api-js",
    "beeper/platform-imessage",
    "beeper/imessage",
    "beeper/dummybridge",
    "mautrix/go",
    "mautrix/meta",
    "mautrix/whatsapp",
    "mautrix/telegram",
    "mautrix/gmessages",
    "mautrix/imessage",
    "mautrix/twilio",
    "mautrix/manager",
    "tulir/whatsmeow",
    "tdlib/td",
    "Viber/viber-bot-python",
    "RegionallyFamous/mautrix-viber",
    "rusty4444/viber-matrix-bridge",
    "BlueBubblesApp/bluebubbles-server",
    "capcom6/android-sms-gateway",
    "element-hq/synapse",
    "element-hq/element-web",
    "matrix-org/matrix-rust-sdk",
    "modelcontextprotocol/python-sdk",
    "coleifer/sqlcipher3",
    "sqlcipher/sqlcipher",
)


def refresh():
    rows = []
    conn = HTTPSConnection("api.github.com", context=ssl.create_default_context(), timeout=12)
    try:
        for repo in REPOSITORIES:
            conn.request(
                "GET",
                "/repos/" + repo,
                headers={
                    "User-Agent": "Local-Inbox-license-inventory",
                    "Accept": "application/vnd.github+json",
                },
            )
            response = conn.getresponse()
            payload = response.read(300000)
            if response.status in {403, 429}:
                rows.append({"name": repo, "status": response.status})
                break
            if response.status != 200:
                rows.append({"name": repo, "status": response.status})
                continue
            record = json.loads(payload)
            if record["full_name"].lower() != repo.lower() or record["private"]:
                raise RuntimeError("Unexpected repository")
            rows.append(
                {
                    "name": record["full_name"],
                    "url": record["html_url"],
                    "github_license_label": (record["license"] or {}).get("spdx_id"),
                    "default_branch": record["default_branch"],
                    "archived": record["archived"],
                    "last_push_utc": record["pushed_at"],
                }
            )
            time.sleep(0.15)
    finally:
        conn.close()
    print(json.dumps({"observed_utc": datetime.now(UTC).isoformat(), "repositories": rows}, indent=2))


if __name__ == "__main__":
    refresh()
