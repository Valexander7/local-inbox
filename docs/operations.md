# Install, operate and recover

## What runs where

The core runs from a source checkout on a single macOS or Linux user account with Python 3.11 or later, SQLite and a local filesystem. The Mac window additionally requires AppKit, WebKit and a Swift compiler. The synthetic inbox works without an account, package download, scheduled task or listener. No daemon, auto-start entry, agent registration or production migration is installed.

Use a private, non-synced directory on an authorized device. Do not use the source tree, a shared directory, a live cloud-sync folder or a network volume for message data. Never put real text in the browser or Mac demos. The browser sample holds drafts in the current tab. The Mac demo and demo CLI persist **plaintext synthetic data** locally.

## Reproduce the basic build

Run from the project root. Verify the release contents before running downloaded code. Use a Python version meeting the minimum.

```sh
python3 --version
make check
./linbox demo
./linbox status
python3 -m tools.johnos_demo
```

The first launch creates the demo store under the current user's local data directory. Re-running the demo replays only packaged samples. The independent rehearsal uses a fresh temporary directory. Open [the offline demo](try.html) for the no-install view. On a Mac, `make desktop` builds the native window. Launch it with `./linbox desktop`. To exercise the hidden local round trip without an interactive window, run `make desktop-test`.

### Optional private and MCP build

The tested combined setup uses CPython 3.13 on Apple silicon. A wheel-only install fails if the platform is unsupported. In that case do not substitute plaintext. For encrypted storage alone omit the second requirements file. An isolated environment installed at the project root is detected by the launcher.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements.lock -r requirements-mcp.lock
.venv/bin/python -m pip check
make verify PYTHON=.venv/bin/python
```

With uv already installed, the equivalent setup uses `uv venv --python 3.13 .venv` and `uv pip install --python .venv/bin/python --only-binary=:all: --require-hashes -r requirements.lock -r requirements-mcp.lock`. Avoid global installs. `make verify` also runs a transient HTTPS test on a random loopback port with a throwaway certificate. No system trust setting is changed.

## Operator boundary for an authorized test

This runbook describes a **future owner-controlled test**. No real credential or account was used. Do not point it at a production or shared account. Check current terms, lawful purpose, owner consent, device permissions, account-specific restrictions and downstream AI use first. Use only an approved, dedicated test source. Keep existing account credentials and production Beeper completely separate. A private vault protects local storage. Account authorization and platform permission are separate.

1. Select a new local directory. The owner runs `./linbox --private init` to create a SQLCipher vault. Use a high-entropy passphrase from an approved password manager. Keep an independent recovery copy. A lost passphrase cannot be reset by the project. There is no unsupervised password retrieval.
2. Store a source description in a private file, mode 0600 inside a mode 0700 directory. Use stable IDs. The examples below contain invented, nonfunctional identifiers. Use a real endpoint only after authorization. Never put passwords, tokens, app secrets or message bodies in that description.
3. A one-off `./linbox --private poll "$CONFIG"` prompts for the vault and then a dedicated reader credential. Check the displayed source and TLS host yourself. The app sends a GET only to the configured source, without following redirects. The agent cannot run a poll. Do not assume a generic Matrix or gateway credential is read-only at the provider. Use a separate low-privilege account with access only to the room or device being tested.
4. Optionally, `./linbox --private bind "$CONFIG" --slot "$NEW_SLOT_DIR"` stores a supplied test credential in a new encrypted slot. Use a different, independent passphrase. The operator receives only a binding result. Later use `./linbox --private poll "$CONFIG" --slot "$SLOT_DIR"`. A changed origin, scope, identity or key ID will not reuse that slot. Changing credentials calls for a new slot and source review. No rotation or revocation at the provider is automatic.
5. Check `./linbox --private status`, source-by-source counts and the intended conversation. Only explicitly granted conversations can reach an agent. Never hand an unlock secret or a credential slot to the model. A trusted launcher can provide newline-terminated secrets through inherited descriptors 3 or above, using `--unlock-fd` globally and `--secret-fd` or `--slot-fd` when applicable. Inputs must be distinct. Reserve standard input for agent traffic. No secret on the command line, in an environment variable, a history file or a log.
6. To stop, end the process. There are no scheduled workers. If a credential might have leaked, disconnect the agent, stop collection, let the account owner revoke it at the provider and confirm access has ended. Monitor without disclosing chat content.

### Configuration shapes

Use a single JSON object in each owner-controlled configuration file. These are shape examples only.

```json
{"name":"roomtest","kind":"matrix","origin":"https://matrix.example.invalid","owner":"@reader:example.invalid","scope":["!room:example.invalid"]}
```

Matrix requires an exact HTTPS origin and a user access token supplied outside the file. Only the listed joined room IDs are retained. No discovery, account registration, room joining or device pairing runs. Provide a dedicated user with no unrelated rooms. A sync can return metadata beyond a requested filter. The application discards unselected rooms.

```json
{"name":"line","kind":"smsgate","origin":"https://device.example.invalid","owner":"testreader","username":"testreader","scope":["+12025550199","1","+12025550111"]}
```

The Android source uses the configured user, recipient line, SIM slot and optionally exact allowed senders. Verified TLS is mandatory even if a device's local example uses plain HTTP. The device endpoint may expose more than the local filter permits. Use a dedicated test handset. No claim of full inbound or outgoing history is possible.

```json
{"name":"provider","kind":"twilio","origin":"https://api.twilio.com","owner":"ACaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","username":"SKbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","scope":["+12025550100","+12025550111"]}
```

The Twilio username is the dedicated key identifier. Supply only its approved secret at the prompt. The first scope entry is the business line. Later entries narrow the retained peer set. Date windows and a page bound control reads. The credential must have only the needed listing access. If that scope cannot be issued, hold the pilot.

```json
{"name":"page","kind":"messenger-page","origin":"meta-signed-v1","owner":"100010001","scope":["100010001"]}
```

```json
{"name":"orders","kind":"whatsapp-business","origin":"meta-signed-v1","owner":"10000000001","scope":["300000003"]}
```

For a signed offline delivery, use `./linbox --private ingest "$CONFIG" "$RAW_BODY" "$SIGNATURE_FILE"`. All three files must be owner-only. The second file contains the original body bytes and the third contains the exact signature header value. The word order matters. A separate secret prompt or pre-bound slot supplies the app secret. A reformatted body fails verification. A signed envelope is only one piece of history. Do not upload it or subscribe a production webhook. Real ingestion requires an approved capture point with a controlled, short-lived data lifecycle.

## Monitoring

Check `status` before every briefing. `metrics` prints JSON counts without message text. `audit` returns the latest 20 actions with local references, results and timestamps. These records are stored inside the profile. They are neither an immutable forensic log nor a substitute for independent provider evidence. Source aliases should be non-sensitive. Normal local reads add an audit entry. They never open the source app or issue a read receipt.

| Signal | Response |
|---|---|
| No sources, partial warnings or unknown history | Report exactly which inputs were observed. Never say the entire inbox is clear. |
| Age greater than five minutes or clock regression | Treat as stale. Refresh the approved source before using a new draft. |
| Retry due | Rerun the same owner read at or after the recorded time. Earlier attempts are refused. Honor rate limits. A process exit leaves the checkpoint intact. |
| Authentication, identity or access error | Stop. Verify the owner, scope and credential. No automatic relinking. Scoped agent reads are suspended for observed access loss. |
| History gap or count discrepancy | Preserve the prior checkpoint. Compare against independent native records. Repair under a new test profile if needed. Never discard a checkpoint to hide a gap. |
| Paused reader | Resolve the cause first. An operator can run the same read with `--resume`. Backoff times still apply. |
| Unknown simulated outcome | Inspect the laboratory receipt. In a future real system, obtain provider evidence. Never infer failure or retry on timeout. |

The application schedules the earliest eligible **read** in its data, without starting a service to execute it. No subscription, alarm, timer or cloud automation is created. For an eventual managed deployment, feed only aggregate counts and latency to a local supervisor. Alert immediately on an identity mismatch or ambiguous submission. Compare against an independent source to measure missing messages. A zero-error poll cannot detect an unknown omission by itself.

## Backup and restoration

Use a new empty destination for every snapshot, on owner-approved encrypted storage. The following variables represent distinct, absolute, local directories chosen by the operator.

```sh
./linbox --home "$ACTIVE" --private check
./linbox --home "$ACTIVE" --private backup "$NEW_BACKUP"
./linbox --home "$NEW_BACKUP" --private restore "$NEW_RECOVERY"
./linbox --home "$NEW_RECOVERY" --private check
./linbox --home "$NEW_RECOVERY" --private status
```

The SQLite backup API copies a consistent database into a separately opened encrypted destination. The application checks integrity, referential integrity and encrypted page integrity and reopens the copied file. The same vault passphrase unlocks that snapshot. Separate credential slots, provider keys, remote media files and end-to-end encryption keys are outside it. Reprovision reader credentials from the authorized owner. Never copy the active database with a sync tool or switch to a restored database without reconciliation.

Restoring marks pending drafts stale, reserved simulations unknown and sources in need of sync. Compare source bindings, counts, oldest and newest expected IDs and a sample of conversations against the independent reference. Confirm no external state changed. Use a fresh baseline after rollback. A successful database check does not imply that missing network events were recovered.

For a future live pilot, set a retention and backup target with the owner. A daily encrypted snapshot implies up to 24 hours of local changes at risk apart from upstream replay. Rehearse recovery before upgrades and at least quarterly if running continuously. The actual recovery time is unmeasured. No automated backup or deletion is enabled by this prototype.

## Local source archive

A local release can be generated once from a clean Git checkout with `python3 -m tools.release`. It checks the tracked file list and each byte in the ZIP before writing the archive and SHA-256 file under `dist`. It refuses to overwrite an existing version. From that directory, run `shasum -a 256 -c local-inbox-0.1.0.zip.sha256` to compare a local copy. A checksum detects a changed copy but does not authenticate the publisher. The archive omits the virtual environment, binaries, databases and any secrets. Install from the locked source after extraction. Keep the recovery secret separate from source and data backups.

## Upgrade and rollback

1. Identify the current release and lock checksums. Read provider release notes and the open-source notices. Recheck terms, scopes and any changing business eligibility. Do not upgrade a live bridge on a production account first.
2. Pause owner reads, close any desktop and agent process, create and verify an encrypted backup, and keep the earlier version available. Test migrations on a fresh recovery directory. Version 1 refuses unknown database versions and has no destructive migration.
3. Rebuild the isolated environment from reviewed locks. Run `make verify`, the local Matrix lab, the UI checks and the independent restore rehearsal. Compare counts, source IDs, tombstones, stale states and measured latency. Never use credentials in CI.
4. Use the new version only after a clean comparison. On failure, reopen the earlier version with a compatible fresh copy, keep uncertain outcomes blocked and reconcile from the previous checkpoint. No automatic downgrades.
5. For a dependency incident, isolate the affected adapter. Preserve the last good snapshot, aggregate errors and time of failure. Rotate credentials only with the account owner. Re-enable one permitted input after a fresh test.

## Reproduce the optional labs

- **Matrix.** Use a separate CPython 3.13 environment with `tools/synapse-lab.lock` and wheel-only, hash-checked installation. Run `python -m tools.synapse_lab`. This is an isolated compatibility fixture. It opens a temporary private Unix socket with no TCP listener, disables federation, creates a dummy owner and empty private room, and changes only the room name. Do not copy its registration settings into a deployed server. Choose a currently supported, patched release for production.
- **Interface.** Node 24 or newer with the checked-in lock. Run `npm ci --ignore-scripts --no-audit --no-fund`, then provision Playwright's Chromium and WebKit test engines and run `make ui`. It uses an isolated context, blocks external requests and verifies mobile, tablet, keyboard, search and draft behavior. The report rebuild uses `npm run report`. The application itself has no Node runtime dependency.
- **Reliability.** Run `python -m tools.exercise --encrypted` in the private environment. Use the explicit parameters in [measured results](results.md) for the paced run. The script never touches any account. It closes and reopens the database and checks exact expected IDs against the restored backup.
## Single Matrix room pilot checklist

- [ ] Record owner approval, dedicated test account,
      private unencrypted room, participants, permitted
      data, device and seven-day test window.
- [ ] Verify HTTPS, lawful scope and reader credentials.
- [ ] Independently count eligible events using the
      original service and opaque case identifiers.
- [ ] Compare history, duplicates, delayed events,
      participant name changes and missing media.
- [ ] Test offline operation, restart and reconnect.
- [ ] Record recovery time, omissions and unknown gaps.
- [ ] Preserve the previous checkpoint if gaps remain.
- [ ] Stop on unauthorized disclosure or source mutation.
- [ ] Mark fewer than 100 eligible events as inconclusive.

Keep production accounts separate and automated replies
disabled.

### Fictional example

| Metric | Result |
| --- | --- |
| Room | sample-room |
| Test window | 7 days |
| Eligible events | 105 |
| Matched events | 104 |
| Duplicate rows | 0 |
| Missing events | 1 |
| Reconnect | Two successful cycles |
| Unresolved gap | case-105 |
| Outcome | Not passed |

This example is fictional, not a live test result.







