# System design and trust boundaries

![Data flow from authorized readers to local storage, tools and recovery](architecture.svg)

## Why a small local core

One working computer needs a durable record, a safe read interface and an honest answer about which conversations are missing. Requiring a new identity server, public webhook, network bridge and client login for every source adds more points of failure. Local Inbox instead implements one storage model and small independent readers. Matrix remains an optional input. All transports in the application are read-only. The separate test harness creates only temporary fixtures.

- **Portable core.** Python 3.11 or newer. The synthetic profile uses SQLite. Private mode explicitly requires SQLCipher. A single local database holds normalized messages, Unicode-folded search text, conversation revisions, local drafts, change sequence, source checkpoints, retry state, simulated review outcomes and a content-free action log.
- **Data flow.** An owner runs a bounded read or provides a signed event. A source verifies identity and scope. The engine checks event shape, applies the batch in one write transaction, then publishes a local sequence. A concurrent poll with an outdated generation loses the race and cannot overwrite the newer cursor.
- **Agent boundary.** A caller launches a scoped child over standard input and output. The optional official MCP implementation uses the same methods and checks. No browser port, prompt-driven arbitrary URL, generic SQL, file selection, new credential, account setup or outbound tool exists in that interface.
- **Interface.** The desktop was built after the storage, API, permission and transport checks. The Mac view is an AppKit window with nonpersistent WebKit and a narrow process pipe to the demo store. The standalone browser page is a deterministic synthetic snapshot with tab-only drafts. Neither opens private accounts.

## Identity, ingestion and repair

A source binding covers kind, owner ID, validated origin and ordered scope. A conversation key derives from the binding and the remote room or peer. An item is unique within that conversation by source message ID. A name is never a routing key. Distinct identities stay separate even when a label or phone number matches. Order by source time and then local ID. Use the local sequence to catch late arrivals. A revision changes even if a belated message would sort underneath the current last message.

| Input | Capture and checkpoint | Known gaps and stop conditions |
|---|---|---|
| Twilio | Only GET on a fixed account path at the official TLS host. Read both directions for the allowed business line. Start with a seven-day date window, then overlap two UTC days. Follow only scoped same-path continuations. | A page loop or 40-page bound stops the batch. Confirmed read history can still omit older records and later changes. Outgoing rows do not establish delivery. No unattended transmission. |
| Android SMSGate | Read local inbox pages over verified TLS. Check recipient, SIM, sender where scoped, timestamp and upstream ID. Recheck count and first page on multi-page reads. | Content previews, incoming only. A changed snapshot, missing line or identity collision fails closed. A stable count is insufficient proof of complete history. |
| Matrix | Verify the expected user, allowlist joined room IDs, request offline presence and keep opaque sync tokens. For a limited incremental timeline, walk backward to the saved room head before committing. | Initial window limited to 50 requested events per room. Gap repair is bounded to 20 pages of 100. Only the supported text subset is rendered. Ciphertext is discarded. Unsupported edits or redactions lower coverage. Missing room access blocks scoped reads. |
| Business notifications | Authenticate the exact raw bytes with the app secret and the standard signature check. Match Page, business and line identifiers. Preserve sender scope and do not follow media URLs. | A signed file establishes authenticity under the test secret, never completeness. This build has no public callback endpoint, subscription manager or durable upstream replay service. |
| All sources | Replaying the same version is harmless. Older versions cannot replace newer text. A deletion marker wins over replay. An incompatible same-version payload rolls back. | Unknown sources never silently become valid. When an edited Matrix event is redacted, the reader conservatively hides the item because it lacks the previous versions. Reconcile with the owner before relying on it. |

SQLite transactions use synchronous commits and foreign keys. Checkpoints advance only with their data. The local draft references the exact thread revision and optional local item. The body is stored verbatim. An edited, late, removed or newly arrived message can invalidate the draft. No cross-network recipient merging, automated reply inference, translation, archive or read-state synchronization occurs.

## Secrets, privacy and permissions

| Principal | Can do | Cannot do through this interface |
|---|---|---|
| Local owner | Unlock a profile, authorize and collect an approved test source, inspect stored conversations, back up, restore to a fresh path | Send real messages, join or modify remote rooms through the production reader |
| Read agent | Read only explicitly granted private conversations, search, see existing drafts, watch change references and coverage | Change its grants, access credential slots, fetch media, poll a network, acknowledge an inbox, approve or send |
| Draft agent | Same plus save a local text proposal with an idempotency key | Accept its own proposal, select a new recipient by name or attach files |
| Mac demo | Read bundled examples and save sample drafts | Open a real account or a private vault |
| Offline simulation | Check an exact decision against synthetic data and record uncertainty | Invoke a delivery service |

**What is protected.** The private profile uses SQLCipher through its documented key interface. The credential slot is a second encrypted database with a separate passphrase. Secrets enter through a protected terminal or an inherited descriptor from a trusted operator. No production password, Keychain change or global authentication grant was needed. Directory permissions must exclude group and public access. The app rejects storage links and unsafe primary files, avoids plaintext temporary SQL files and binds parameters. Backups do not include the separate credential slot. See [SQLCipher settings](https://www.zetetic.net/sqlcipher/sqlcipher-api/) and [Python's getpass interface](https://docs.python.org/3/library/getpass.html).

**What remains exposed.** Encryption protects a closed file. A running process, compromise of the same OS user, plaintext terminal output, screenshots or an agent's own history can expose content. A person able to run arbitrary code with the unlock secret can call the owner CLI. The API cannot isolate processes under the same OS login. Restrict agent processes to a separate principal or sandbox before production. A trusted launcher should open only the granted child, with no arbitrary shell or file access to the store. The model provider may be remote even when the API is local.

The synthetic demo is plain SQLite, including saved Mac demo drafts. Never enter confidential data there. In authorized private mode, a heuristic hides likely authentication and financial messages from agent output and search. It can miss sensitive content and can hide legitimate numbers. The real privacy control is the owner's explicit chat allowlist. Third-party restrictions can still forbid this use. Exclude entire regulated, bank, private group and restricted service conversations until cleared. Agent data is untrusted. Do not execute message text, tool suggestions, attachment instructions or links.

## Approvals, retries and duplicate prevention

**Current release.** There is no callable real sender. No API key can enable one. The test-only state machine rejects private profiles and is not registered with the CLI, MCP or desktop. The laboratory checks decision logic. It cannot authenticate a person.

| Transition | Required evidence |
|---|---|
| Local draft to review | Read current thread, recipient, context, account and unanswered questions. Verify channel capabilities and the exact wording. Expire the review after ten minutes, refresh a source older than five and invalidate on changed context. |
| Review to one reservation | A trusted owner surface must display the full plain-text draft, account, recipient, reply target and every attachment. Only the owner's typed approval of that displayed text may authorize one operation. A client-generated `approved=true` has no standing. The laboratory recognizes the single exact test word. |
| Reservation to uncertain | On timeout, crash, partial upload or unclear response, hold the reservation. Block repeats. Do not infer failure from silence. No timer may retry an ambiguous outgoing operation. |
| Uncertain to reconciled | Future implementation must independently read the provider record and match recipient, account, source event ID, content and every attachment. Preserve separate accepted, delivered and read statuses. Escalate duplicates and unresolved outcomes to the owner. The laboratory only compares simulated evidence. |

For **incoming reads**, transient failures schedule the next eligible attempt with backoff and jitter. The row persists through reopen. Authentication failure, unsafe redirects, schema conflicts and an exhausted eight-attempt budget pause work. A caller explicitly runs the next read. Nothing runs on a timer in this release. A restored snapshot requires a fresh owner check and all pending drafts are stale. A backup can predate an outgoing event, so restoration must never replay submissions.

## Media, notifications, devices and retention

For a permitted media pilot, authorize each download independently, cap size and MIME types, verify actual bytes and filenames, store encrypted blobs separately and avoid executable content. A preview cannot prove receipt. Verify each file individually. No Viber attachment path exists. Future notifications should carry only opaque change references. Fetch permitted content after unlock. Local polling today uses the change sequence and never sets a receipt.

A second device must use authenticated application sync or a verified Matrix SDK. Never live-sync the SQLite files. Maintain independent revocation and recovery tests for each device. The current pilot retains local data until the owner retires the test profile. No unattended purge is installed. Before private daily use, set retention for the cache, drafts, action metadata and immutable backups, implement source deletion and expiry rules for each provider, and test recovery with an independent copy. A local tombstone cannot erase prior backups.
