# Local Inbox

An independent, local-first messaging prototype for a single owner and explicitly scoped AI tools. It reads approved test sources, stores messages locally, searches, and saves drafts. **There is no real send operation.** Nothing connects to Beeper.

[Open the offline demo](docs/try.html) · [Read the full report](docs/report.html) · [Inspect the architecture](docs/architecture.svg)

## Try it with no account

Open the demo in a browser to explore the sample conversations. It makes no network requests. Browser drafts disappear on reload. The Mac demo and CLI use plain synthetic data stored on this device. Do not enter private messages in a demo.

With Python 3.11 or later and SQLite, run from this folder.

```sh
python3 -m tools.johnos_demo
./linbox demo
./linbox chats
printf '%s' 'side entrance' | ./linbox search
make check
```

To launch the Mac demo, use `make desktop` and `./linbox desktop`, or open the supplied Mac launcher. The application uses a restricted WebKit view talking to the local engine over a pipe. No local web server is required.

## What is usable

- Local JSON CLI, line protocol and optional MCP tools with a read-only default, explicit per-chat private scope, duplicate protection, changes and coverage status.
- Encrypted private vault and a separate credential slot through SQLCipher. No plaintext fallback. Encrypted backup with independent reopen and fresh-directory restore.
- GET-only Matrix room and SMS readers. Signed offline input for Messenger Pages and WhatsApp Business. Native Mac and standalone browser demos show synthetic data only.
- A laboratory model of typed approval, exact review binding, stale-context checks and uncertain delivery. It cannot contact any recipient.

**Limits.** Keep the original apps for personal accounts. No live account was tested. Provider SMS and an Android test line cannot mirror an iPhone. Business webhooks do not open personal accounts. No Viber, Telegram or iMessage reader is deployed. No Matrix end-to-end decryption, media downloads, push alerts, production account wiring or live delivery is included.

## Documentation

| Need | Open |
|---|---|
| How Beeper works and what is reusable | [Research](docs/research.md) and [dependency inventory](docs/dependencies.md) |
| Scope, permissions and costs | [Network matrix](docs/networks.md) and [engineering estimates](docs/budget.md) |
| Data flow, approvals and recovery | [Architecture](docs/architecture.md) and [operations](docs/operations.md) |
| Agent commands and MCP | [API contract](docs/api.md) and [end-to-end example](tools/johnos_demo.py) |
| Results and next decision | [Measured results](docs/results.md) and [maintenance roadmap](docs/roadmap.md) |

Original project code and documentation use the [MIT License](LICENSE). Third-party software and messaging platforms keep their own terms. No production migration, auto-start item, public endpoint or hosted repository is configured.
