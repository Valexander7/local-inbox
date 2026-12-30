# What the tests establish

**The prototype works with fabricated records and a real isolated Matrix server.** The tests did not access a mobile carrier, a live business account, any personal inbox or production Beeper. No real message was sent. This is evidence about software behavior on this Mac.

## Direct observations

| Check | Observed result | What remains unknown |
|---|---|---|
| Agent rehearsal | [Nine visible conversations](evidence/agent.json), one topic match, five messages read, one draft after two identical requests. No network submission. | Real account visibility and how a particular installed agent client will be configured. |
| Desktop | The hidden Mac WebKit view saved one sample draft through the process pipe. A fresh database connection verified its exact text, conversation and state. | No interactive daily-use trial, hardware phone or screen-reader walkthrough. |
| Permissions and storage | Encrypted files and copies reopened with the correct test secret. The wrong secret failed. Scoped sessions started empty. Credential reuse with a different identity or endpoint was refused. | No audit of the OS, Keychain, backup host or external model provider. No independent security certification. |
| Integrity under interruption | A separate writer exited mid-transaction. Reopening preserved the original text and cursor. Three simultaneous clients using one request key got a single stored draft. | Power loss, filesystem damage and recovery after losing all secret copies are separate cases. |
| [SMS over HTTPS](evidence/https.json) | 24 loopback GETs exercised two provider pages, Android previews, untrusted TLS, rate limiting, response truncation, server errors, redirects and an authentication pause. Three unique fixture rows remained. | Real cloud ordering, token scopes, mobile history and carrier latency. |
| [Matrix interoperability](evidence/synapse.json) | Synapse 1.143.0 ran through a temporary local Unix socket. Seven reads included a history page recovering three room-name changes after the requested timeline was limited to one. The subsequent delta was empty. Zero message submissions. | The real server test used room state only. Text, media, edits and redactions were exercised with synthetic client-server payloads. No federation, live encryption or third-party bridge was tested. |
| Business notifications | Signed synthetic events matched Page, business and number identifiers. Changed bytes and sender mismatches failed. | No signed production callback, business approval, long-term replay or independent coverage proof. |
| Agent protocol | The official MCP client discovered six default tools. An explicit draft grant added exactly one. A subprocess saved and read back the sample. Protocol versions 2025-06-18 and 2025-11-25 both negotiated the same read-only tool set. | No change was made to a production agent registry. Client-side retention still needs review. |

## Same test for all five readers

Each parser independently processed 100 distinct synthetic labels, each replayed once. The harness deliberately interrupted the input before every twentieth new record, checked the previous cursor, reopened the encrypted store and advanced a test clock to retry. It compared the retained labels with the full input set. [Machine-readable results](evidence/readers.json)

| Reader | Visible | Replays suppressed | Recovered | Parse and commit p50 / p95 |
|---|---:|---:|---:|---|
| Twilio business SMS | 100 of 100 | 100 | 5 of 5 | 0.589 / 0.870 ms |
| Android SMS preview | 100 of 100 | 100 | 5 of 5 | 0.557 / 0.798 ms |
| Matrix text | 100 of 100 | 100 | 5 of 5 | 0.625 / 0.909 ms |
| WhatsApp Business | 100 of 100 | 100 | 5 of 5 | 0.553 / 0.809 ms |
| Messenger Page | 100 of 100 | 100 | 5 of 5 | 0.528 / 0.883 ms |

No unexpected record appeared. These timings include local parsing and a database transaction on a small test profile. They exclude network transit, webhook collection and the time to reopen storage. Each Android case is still only a preview. Run `python -m tools.readers_lab` in the locked environment to reproduce the experiment.

## Reliability measurements

The driver creates a known set of Twilio-shaped synthetic IDs with overlapping pages, shuffles their order and repeats some records. It interrupts a request after its first page, verifies that the saved cursor did not move, advances a test clock to the permitted retry time, reopens the encrypted database and submits the same **read**. It checks counts throughout and compares the complete ID sets against a verified backup reopened from disk.

| Run | Expected | Missing or unexpected | Replays removed | Recovered on first eligible retry | Batch p50 / p95 / max |
|---|---:|---:|---:|---:|---|
| [Early 30-minute run](evidence/paced-early.json), Python 3.15 | 18,010 | 0 / 0 | 9,002 | 44 of 44 | 7.931 / 29.908 / 1,563.660 ms |
| [Second 30-minute run](evidence/paced-final.json), Python 3.13 | 21,612 | 0 / 0 | 9,002 | 44 of 44 | 8.978 / 11.053 / 40.862 ms |
| [Burst](evidence/burst.json), Python 3.13 | 24,000 | 0 / 0 | 1,497 | 8 of 8 | 11.046 / 13.397 / 19.896 ms |

For the early paced run, 1,801 cycles at a target of one per second took 1,800.501 seconds, including 62 database reopens. The backup contained 18,010 records with no ID mismatches. Search p95 for a fixed query was 41.931 ms. The 1.56-second outlier is retained in the evidence. Its cause is unknown. The first run began before the final hardening pass. The burst run used 300 batches and 80 new records each. Search p95 was 9.541 ms and the reopened backup matched exactly.

The second paced run processed 1,801 batches of 12 new records in 1,800.667 seconds. It reopened the encrypted database 62 times. The restored backup matched all 21,612 expected IDs. Search p95 was 18.020 ms. This run started before the final change to the counters shown to an agent with limited access. That change is covered separately by the permission tests.

**Interpretation.** Batch times measure local parsing, deduplication and commit after the synthetic payload is prepared. Reopen, network travel, login and real waiting for rate limits are outside that latency measure. The pace uses elapsed wall time, while the retry clock is advanced in the harness. No real upstream completeness, message delivery or availability percentage follows from these figures. Runs differ in load, interpreter and batch size. Do not sum them as distinct users or compare them as a speedup.

Reproduce with the locked private environment.

```sh
python -m tools.exercise --cycles 1801 --size 10 --interval 1 --encrypted
python -m tools.exercise --cycles 1801 --size 12 --interval 1 --encrypted
python -m tools.exercise --cycles 300 --size 80 --encrypted
```

## Validation coverage

On December 29, 2026, the installed project passed 63 automated tests in the combined Python 3.13 environment. The local suite covers account scope, signed bytes, duplicates, timestamps, paging, late messages, changed room names, encrypted placeholders, redactions, retry exhaustion, approval expiry, ambiguous outcomes, wrong secrets, database copies, competing processes, snapshots and stdio tools. The 29 combined packages also resolved for the Linux x86-64 Python 3.13 target in a package dry run. These results come from local tests. See the [workflow](../.github/workflows/test.yml) for the checks that run on GitHub. A clean source export passed the offline tests. The inbox UI was checked at eight viewport sizes in Chromium and WebKit, the report at seven widths. Tests cover keyboard focus, mobile navigation, filtering, individual drafts, empty states, arithmetic and local link structure. The local runs used Playwright Core 1.65.2 with Chromium and 1.58.2 with the available WebKit engine. The CI definition pins 1.65.2 for both. Standard-library runs skip the optional encrypted and MCP cases when those packages are absent.

A real compatibility issue appeared before Synapse could start. The available Mac wheel and prometheus-client 0.27.0 raised a class inheritance error. The [upstream issue](https://github.com/element-hq/synapse/issues/19375) documented the same break. Pinning 0.23.1 in the isolated lab fixed it. This single repair provides no basis for projecting monthly support hours. The test server is isolated and pinned for reproducibility, never recommended as a production deployment.

No sustained real-world maintenance rate, production phone behavior, native notification delivery, account recovery, decrypted encrypted-room history, attachment bytes or live sending has been established. The [pilot checklist](roadmap.md) defines independent validation and a stop rule for each source.
