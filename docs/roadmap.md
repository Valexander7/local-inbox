# What would justify a switch?

**Keep the existing apps authoritative until a specific source earns its place.** A local parser, a stable week or a green connection cannot prove complete, lawful access to a personal account.

## Sequence and stop conditions

| Stage | Work | Evidence needed to advance |
|---|---|---|
| 0. Offline laboratory | Current release. Test synthetic SMS records and signed business events, a private Synapse room, the Mac view, permissions and restoration. | [Measured results](results.md) and reproducible tests. No real accounts. |
| 1. One authorized source | Choose a separate, owner-approved test Matrix account with a single unencrypted private room. Alternatively use an authorized, isolated Android test handset and TLS endpoint if SMS is the priority. Record the exact account, participants, permitted data, time window and device. | Owner approval, supported interface, lawful data scope, verified credentials and an independent native reference. **Do not pair a production account.** |
| 2. Compare read-only | Run beside the original source for seven days. Check opening and latest history, burst periods, restarts, duplicates, name changes, access loss, restricted data, missing media and offline gaps. No automated replies or source mutations. | At least 100 independently identified eligible events, including delayed and repeated events. Report every omission and unknown. Insufficient volume remains inconclusive. |
| 3. Test the agent boundary | Run under a separate restricted process. Grant one approved conversation. Review model data handling, privacy, local logs, rights, cancellation and revocation. Compare the same task with the existing workflow. | Zero unauthorized disclosure, account confusion, read-state changes or externally visible actions. Correct recipients and no unreported gaps. Keep the old workflow when the new route loses context. |
| 4. Decide on a sender | Only if a provider allows it, implement a distinct trusted owner review service. Keep it unreachable as an unrestricted AI tool. Bind approval to exact channel, participants, reply, body and attachment hashes. Require a fresh read and independent acknowledgement. | Owner approves the design and separately approves each displayed test message. Simulate uncertain delivery first. Never replay a pending or unknown submission. No test recipient is selected today. |
| 5. Add one more source | Choose an eligible business route only if the owner actually needs that separate account. Add provider callbacks, independent reconciliation, deletion handling and review before any agent access. | Repeat the same acceptance test independently per source. Keep Viber, personal Meta and Telegram AI access excluded where permission is missing. |
| 6. Reconsider desktop and mobile | Reassess after the engine proves history and recovery. Compare a separate Matrix client with maintaining a custom view. Add encrypted Matrix support only through a maintained SDK. | Measured benefit justifies support cost. Verify device revocation, recovery and consistency before relying on a second device. |

The durations and thresholds above are proposed pilot criteria. They imply no existing obligations, provider guarantees or rollout date. No real-account test, production change, purchase or new recurring task has been authorized by this document.

## Independent measurement

The first two questions are whether the intended record arrived and whether it belongs to the right account. Delay is useful only after those checks. For each approved source and each observation window, record opaque case labels in two independent local manifests. The native reference must come from the original service or an authorized observation. Never derive it from the database under test. The application log alone cannot reveal events it never received.

| Metric | How to compute it | Proposed target |
|---|---|---|
| Coverage | Matched distinct cases divided by eligible reference cases. Report unsupported cases separately. | No unexplained missing or extra records. A missing denominator means unknown. |
| Duplicate rows | Observed rows minus distinct source and case pairs. Count repeated inputs separately. | Zero duplicate visible records. |
| Latency | First locally visible time minus independent reference arrival on synchronized clocks. Report median and 95th percentile by source. | During an awake 30-second polling test, target p95 within 60 seconds. A webhook target of 10 seconds assumes an authorized live receiver. Neither is measured here. |
| Reconnect | Count offline events, measure time from reconnect to matching the reference and report unrecoverable history explicitly. | Within two successful cycles for a small window. No silent holes. |
| Confidentiality | Inspect source mutations, audit output and the effective grant set. Include deliberate mismatches. | No unauthorized network change or disclosure. Stop on one failure. |
| Maintenance | Log hands-on minutes, reauthentication incidents, parser repairs, unplanned outages and upgrade time over a 30-day observation window. | Compare measured hours against the [planning model](budget.md). A short test does not establish a monthly rate. |

Use `python3 -m tools.compare REF.jsonl VISIBLE.jsonl --work WORK.jsonl` on local owner-controlled files. It outputs per-source counts, first-visibility p95 and recorded minutes. Unrecorded labor is unknown, never zero. It exits 1 on discrepancies, 2 on invalid inputs. Use fictional or opaque identifiers only. A duplicate reference ID is rejected. Negative delays suppress the latency statistic until clocks are reconciled.

```json
{"source":"lab","case":"sample_1","arrived_ms":1000000}
```

The matching visible record uses the same source and case.

```json
{"source":"lab","case":"sample_1","indexed_ms":1000350}
```

The optional effort log has only source and minutes.

```json
{"source":"lab","minutes":12}
```

## Maintenance if adopted

- **During a pilot**, compare native coverage daily. Check source health, retries, sleep gaps, backup age, revoke events and suppressed content. Never roll the last successful baseline forward on a failed check.
- **For each release**, review changed API contracts, upstream terms, lock hashes and security advisories. Repeat simulated reconnects, real local TLS tests, restore verification and the same agent rehearsal. Change one connector at a time. Keep a known-good release and a compatible encrypted snapshot.
- **Monthly once live**, report hands-on time and failure reasons by network. Retire an adapter when it needs a prohibited route, manual reauthentication dominates the benefit, or the reference cannot be established. An official product can be safer and cheaper for one network.
- **Quarterly once live**, rehearse disaster recovery on a clean device and recheck retention, scope and provider terms. A backup is useful only if the intended owner can unlock and reconcile it.

## Migration decision

Never retire Beeper globally because one connector passed. Require a coverage ledger for every workflow that matters, including direct and group conversations, attachments, archived or muted chats, the correct sender account, source state and cross-channel follow-ups. Keep an explicit fallback for each failed or unsupported network. The present release demonstrates independent infrastructure. It does not establish daily replacement readiness.
