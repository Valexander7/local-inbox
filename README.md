# Local Inbox

Search conversations from several messaging services in one inbox and save replies on your own device. Local Inbox is an independent, MIT-licensed prototype for a local alternative to Beeper.

**The demo uses made-up conversations.** It runs offline, connects to no accounts and cannot send messages. Keep your existing apps for real chats.

[Try it offline](#try-it-offline) · [Start contributing](CONTRIBUTING.md) · [Architecture](docs/architecture.md) · [Roadmap](docs/roadmap.md)

![Local Inbox showing sample Matrix, WhatsApp Business, Messenger Page and SMS chats beside a conversation about a meeting time](docs/inbox.png)

## Try it offline

1. Choose **Code → Download ZIP** on GitHub and unzip the folder. You can also clone the repository.
2. Open [docs/try.html](docs/try.html) from that folder in your browser. No installation is needed.
3. Search for **side entrance**, open **Studio planning** and save a sample reply. Return to the chat list if you're on a narrow screen. Select **Drafts** to find your reply. Reloading clears browser drafts.

## Run the code

On macOS or Linux, use Python 3.11 or newer with SQLite. The basic demo needs no extra Python packages. From a terminal, run

```sh
git clone https://github.com/Valexander7/local-inbox.git
cd local-inbox
python3 -m tools.johnos_demo
make check
```

The Python demo creates a temporary inbox. Expect nine chats, one search match, one saved draft and zero network submissions. The checks use Make. Without Make, run `python3 -m unittest discover -s tests -t . -q` for the unit tests.

To keep working with the samples, run `./linbox demo` and `./linbox chats`. On a Mac with Swift installed, run `make desktop` and `./linbox desktop`. Both store sample data locally in plain text. Use fictional messages only.

## Where to help

The next milestone is to spot missing or repeated messages after a connection drops. The [contributor guide](CONTRIBUTING.md) has small tasks you can reproduce without a phone, account or API key. The [test results](docs/results.md) show which checks already pass and what still needs evidence.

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

Original project code and documentation use the [MIT License](LICENSE). Third-party software and messaging platforms keep their own terms. Local Inbox has no affiliation with Beeper.
