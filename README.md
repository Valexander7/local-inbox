# One inbox for everything

**Local Inbox** lets your AI agent search across all the chats you choose to share. Ask once, even if you forget which app the message was in. Your agent can check the original conversations and draft a reply for you to review.

**Try it offline.** The prototype includes nine sample chats across Matrix, Messenger Page, WhatsApp Business, Android SMS and business SMS. It connects to no live accounts and cannot send messages.

[Try the demo](#try-it-offline) · [Connect an agent](#connect-an-agent) · [Start contributing](#where-to-help) · [Roadmap](docs/roadmap.md)

## How an agent works across chats

> Can two more people join the workshop? Check my chats and draft a reply.

A search for `workshop` finds two conversations. Reading the surrounding messages changes what the agent can safely say.

| Conversation | What the messages tell us |
| --- | --- |
| [Messenger Page](fixtures/page.json) · Robin Tan | Robin asks whether beginners can join, then asks if there is room for two. |
| [Matrix](fixtures/matrix.json) · Saturday crew | The group mentions twelve chairs in the hall and eight confirmed attendees. |

Twelve chairs and eight attendees might suggest four free seats. The messages don't confirm that these are the same workshop or that bookings are open. The agent can flag that gap and save this draft in Robin's Messenger thread.

> Thanks for asking! Let me check whether we have two spots left before I confirm.

Local Inbox provides the tools. Your agent interprets the messages and writes the draft. The offline demo lets you follow the same steps yourself without an AI model.

## Try it offline

1. [Download the project ZIP](https://github.com/Valexander7/local-inbox/archive/refs/heads/main.zip), unzip it and open [docs/try.html](docs/try.html) in your browser. No installation or sign-in is needed.
2. Search for **workshop**. Read **Saturday crew**, then open **Robin Tan**. On a phone, use **Back to chats** to switch conversations.
3. Type a sample reply and choose **Save draft**. Return to the list and open **Drafts**. Reloading the page clears browser drafts.

![Local Inbox showing sample conversations across five sources, with a Matrix chat about a changed meeting time open](docs/inbox.png)

## Connect an agent

Use the [command line](docs/api.md#use-the-cli) or [JSON protocol](docs/api.md#serve-a-scoped-session). For a client that supports the Model Context Protocol (MCP), install the [optional dependencies](docs/operations.md#optional-private-and-mcp-build), run `./linbox demo` and configure the client to launch the full path to `linbox` with the argument `mcp`.

The sample inbox starts read-only. Add `--permit-drafts` to let the agent save drafts. It cannot send messages or mark them as read.

| Agent task | [MCP tools](docs/api.md#mcp-option) |
| --- | --- |
| Check which sources are current and which chats are visible | `inbox_status`, `inbox_chats` |
| Find matching messages and read each conversation in context | `inbox_search`, `inbox_read` |
| Catch up on changes since the last check | `inbox_delta` |
| Review local drafts or save one with permission | `inbox_drafts`, `inbox_draft` |

In a [private session](docs/api.md#mcp-option), the agent starts with **no chats**. Grant access with `--allow-chat` for each approved conversation. Local Inbox makes no model calls. Check where your AI client sends tool results before sharing private data.

## Run the code

Use Python 3.11 or newer with SQLite on macOS or Linux. The sample inbox needs no extra Python packages.

```sh
git clone https://github.com/Valexander7/local-inbox.git
cd local-inbox
./linbox demo
printf '%s\n' '{"v":1,"op":"search","query":"workshop"}' | ./linbox agent
```

The search returns one match from each of the two conversations above. Use the `chat` ID from each result to [read the available context](docs/api.md#serve-a-scoped-session).

For a second example, run the [scripted agent demo](tools/johnos_demo.py) and the project checks.

```sh
python3 -m tools.johnos_demo
make check
```

The script creates a temporary inbox, finds the message about the side entrance and reads five messages in **Studio planning**. It repeats the same draft request and verifies that only one draft was saved. Nothing is sent. Without Make, run `python3 -m unittest discover -s tests -t . -q` for the unit tests.

The CLI demo stores sample data locally in plain text. Use fictional messages only. For the native Mac demo, install Swift and run `make desktop` followed by `./linbox desktop`.

## Where to help

Help make the answers dependable. [Test overlapping Matrix history after a reconnect](https://github.com/Valexander7/local-inbox/issues/4) or [check what an agent can still see after access is revoked](https://github.com/Valexander7/local-inbox/issues/5). Both tasks use invented messages. See the [contributor guide](CONTRIBUTING.md), [open issues](https://github.com/Valexander7/local-inbox/issues) and [test results](docs/results.md).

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

Local Inbox is an independent, local-first prototype for a Beeper alternative. The code and documentation use the [MIT License](LICENSE). Third-party software and messaging platforms keep their own terms. Local Inbox has no affiliation with Beeper.
