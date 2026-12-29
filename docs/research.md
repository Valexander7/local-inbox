# Can one Mac replace Beeper?

**Keep Beeper for the personal accounts today. Local Inbox already works independently for local search and drafts, but the biggest obstacle is access to the original conversations.** Owning the database, tools and interface is achievable. No supported path reviewed covers all six networks for personal inboxes in the Philippines.

Reviewed 29 December 2026. Network support, policies, imports and pricing can change. This is an engineering assessment of public interfaces and terms. Ask each provider to confirm eligibility before a real rollout.

## Decision

Use a local message store with small, separately authorized readers. Start with an owner-controlled test Matrix room or a spare Android SMS test line, depending on which the owner actually has. Do not buy a business number to reach an existing SIM. Keep a private Matrix server optional until a permitted bridge or a second device needs it.

The [working demo](try.html) and [measured results](results.md) use fabricated data. No current Beeper account, app process, cache, token, linked phone, private conversation or recipient was accessed for testing. The only Matrix account was temporary and existed solely inside a private local test server.

### Reading the evidence

- **Documented** means a provider or upstream project describes the behavior. The owner's own account remains untested.
- **Observed** means the prototype produced the result in the specified local experiment. A fixture proves a parser or state transition within that experiment.
- **Estimated** means a planning range or a design judgment. Cost, reliability and effort assumptions appear in [the comparison](budget.md).
- **Unconfirmed** flags a missing grant, conflicting source or behavior we could not measure. No unread count, delivery outcome or live availability was inferred.

## What changed at Beeper

| Date | Documented change | Why this matters |
|---|---|---|
| 2020 to 2021 | The first Cloud invitations went out in 2020. Beeper later dates its public announcement to 2021. [Early history](https://blog.beeper.com/2023/12/05/beeper-cloud-and-product-roadmap-update/) and [launch account](https://blog.beeper.com/2024/04/09/beeper-is-now-available/) | The original service centered on cloud sessions and Matrix. |
| December 2023 | Beeper Mini introduced a direct Android iMessage route after the early Mac relay approach. The team described repeated disruptions and ended the continuing workaround effort. [Roadmap](https://blog.beeper.com/2023/12/05/beeper-cloud-and-product-roadmap-update/) and [December 21 update](https://blog.beeper.com/2023/12/21/beeper-moving-forward/) | Past interoperability can disappear. The prototype does not depend on that route. |
| April 9, 2024 | Automattic acquired Beeper and the app became generally available. [Announcement](https://blog.beeper.com/2024/04/09/beeper-is-now-available/) | The old repository does not describe every subsequent client. |
| February to July 2025 | The replacement desktop used Texts foundations. The team rebuilt iOS and rolled out direct device connections. [Beta architecture](https://blog.beeper.com/2025/02/24/try-out-the-new-beeper-desktop-and-ios-beta/) and [release](https://blog.beeper.com/2025/07/16/the-new-beeper/) | Distinguish the current apps from older Element forks. |
| Current documentation | Direct device and Cloud connections coexist. Desktop and a headless runtime expose local developer interfaces. [Connection modes](https://help.beeper.com/en_US/troubleshooting/beeper-on-device-vs-beeper-cloud-what-goes-to-beeper-servers) and [developer API](https://developers.beeper.com/desktop-api/) | A process on your Mac may still require an external account and service. |

## What is actually available

The starting points are [Beeper's catalog](https://developers.beeper.com/open-source/), the [Beeper organization](https://github.com/beeper) and [mautrix](https://github.com/mautrix). The catalog calls itself a selection. It identifies the listed official bridges as used for both device and Cloud connections. A repository license applies to that repository's covered files. The right to use the service itself is a separate question.

| Component | Evidence and disposition |
|---|---|
| Public protocol, server and client building blocks | Matrix publishes [its protocols](https://spec.matrix.org/latest/). [Synapse](https://github.com/element-hq/synapse) can run independently. [Matrix Rust SDK](https://github.com/matrix-org/matrix-rust-sdk) is a candidate for encrypted multi-device support. None confers a third-party network session. |
| Source bridges | [Meta](https://github.com/mautrix/meta), [WhatsApp](https://github.com/mautrix/whatsapp), [Telegram](https://github.com/mautrix/telegram) and [Google Messages](https://github.com/mautrix/gmessages) publish code. The catalog distinguishes Google Messages from its direct Android SMS project. No reusable personal Viber source grant was established in that catalog. [License inventory](dependencies.md) |
| Developer clients | [CLI](https://github.com/beeper/cli), [JavaScript](https://github.com/beeper/desktop-api-js) and [Python](https://github.com/beeper/desktop-api-python) SDKs have public code. They talk to a running Beeper runtime. They cannot supply a missing network backend. |
| Historical components | [Old self-host recipe](https://github.com/beeper/self-host) is archived and explicitly calls its then-current Element client forks closed source. [Old iMessage bridge](https://github.com/beeper/imessage) and [macOS automation library](https://github.com/beeper/platform-imessage) are separate projects. |
| Self-hosted bridges only | [Bridge Manager](https://github.com/beeper/bridge-manager) links to Beeper's homeserver. Its own readme rules out using it to target your private Synapse. |
| Headless service | The [headless server](https://developers.beeper.com/desktop-api/) is distributed through the CLI, depends on a Beeper session and currently uses that session's read and write access. A public CLI license does not establish a license to rebuild the runtime. |
| Complete current apps and managed infrastructure | Treat the current full desktop/mobile application bundles, production account services, hosted deployment, push relay and branding as vendor-controlled. No public grant covering the whole stack or exact source-to-binary correspondence was established. Some pieces have independent licenses. Claiming every internal module is proprietary would go beyond the evidence. |

## How data moves

**Cloud.** A remote bridge is logged in to the chat network. It translates between the source and a Matrix representation. A bridge handling encrypted traffic can be a device on one side and a separate encryption endpoint on the other. The bridge can see content necessary for conversion. Encrypted storage does not remove this trust boundary. See the [Beeper Android engineering explanation](https://blog.beeper.com/2024/04/09/how-beeper-android-works/comment-page-1/), [privacy policy](https://www.beeper.com/privacy) and [mautrix encryption model](https://docs.mau.fi/bridges/general/end-to-bridge-encryption.html).

**On-device.** Each configured device connects to the original service itself. Beeper documents synchronization of selected organizational state, including pins, archives, reminders and low-priority choices. The underlying message history comes from each network. Beeper says the chat copies are not replicated by Beeper between devices in this mode. Its [connection guide](https://help.beeper.com/en_US/troubleshooting/beeper-on-device-vs-beeper-cloud-what-goes-to-beeper-servers) and [iOS notification design](https://blog.beeper.com/2025/10/01/how-beeper-ios-implements-notifications/) distinguish message storage from push infrastructure.

| System function | Documented behavior or boundary | Local Inbox decision |
|---|---|---|
| Account and login | Beeper identity, original service pairing, bridge session and developer authorization have different lifetimes. [API authentication](https://developers.beeper.com/desktop-api/auth/) | Bind one source to an account, origin and allowed lines or rooms. No account discovery. Reauthorize outside the agent. |
| Ingestion and identity | A bridge links remote chats to rooms and participants to Matrix users. Some networks expose Page or business-scoped identifiers. [Matrix bridge concepts](https://matrix.org/ecosystem/bridges/) | Names are display labels. Route using scoped IDs. Never merge two matching names. |
| Synchronization | Initial imports can be partial. Device connections start with the latest 50 messages per chat. Cloud Messenger can lack older encrypted history. Telegram groups over 10,000 members are excluded by Beeper's documented import path. [Import limits](https://help.beeper.com/en_US/chat-networks/history-import) | Name the window, last success and missing types. Commit the checkpoint with its records. Repair a gap before claiming progress. |
| Encryption | The [Beeper FAQ](https://www.beeper.com/faq) describes storage and recovery. [Matrix](https://spec.matrix.org/latest/client-server-api/#end-to-end-encryption) has its own device keys and key backup. A native network may use a different scheme. | The private local cache uses SQLCipher. No decryption of Matrix encrypted events. Preserve an explicit unavailable marker. |
| Files | The [Desktop API](https://developers.beeper.com/desktop-api/) has asset operations. Matrix media may be remote or encrypted. A link, placeholder or outgoing API acknowledgement does not prove a usable file. | Capture supported captions and counts only. No remote URL fetches or outgoing files. An incomplete latest item blocks drafting. |
| Notifications | [Beeper on iOS](https://blog.beeper.com/2025/10/01/how-beeper-ios-implements-notifications/) describes push routing and device-side processing. Other platforms need separate validation. | Use a local change feed. No remote push, pop-ups, or body previews on a lock screen. |
| Search | Desktop indexing happens in the background. [API limits](https://developers.beeper.com/desktop-api/) mean a search miss is inconclusive before import. | Literal Unicode-normalized substring search over permitted cached records. No external index or embeddings. |
| Multiple devices | Cloud makes linked chats available on other logged-in devices. Direct connections require per-device setup. [Guide](https://help.beeper.com/en_US/troubleshooting/beeper-on-device-vs-beeper-cloud-what-goes-to-beeper-servers) | One authoritative Mac for the pilot. No file-sync of a live database. A second reader would require its own scoped sync and keys. |
| Offline recovery | Initial history after reconnect depends on network retention and available keys. A new live connection cannot certify what happened while offline. [History limits](https://help.beeper.com/en_US/chat-networks/history-import) | Preserve last known data, show the gap, resume with overlap or an anchor, keep incomplete sources visible. |
| Delivery | A [Beeper message submission](https://developers.beeper.com/desktop-api-reference/resources/messages/methods/send/) returns a pending ID. Recipient delivery needs separate evidence. | No outbound transport. The laboratory records uncertainty and prevents automatic repeats. |

## Matrix as a component

A homeserver stores room history and state. A client uses the [Client-Server API](https://spec.matrix.org/latest/client-server-api/) to read joined rooms. An application service is more privileged. It registers server-side namespaces and receives matching transactions, typically mapping a remote conversation to a room and representing participants as virtual users. Narrow the namespaces and separate each service's secrets. A compromised bridge can have a wider impact than a single limited client. See the [Application Service API](https://spec.matrix.org/latest/application-service-api/) and [mautrix bridge guides](https://docs.mau.fi/bridges/).

A sync response carries an opaque continuation. A limited timeline may have a missing interval. Page backwards until a known event is reached. Record new data and the continuation together. Matrix provides transaction identifiers to make certain submissions idempotent within their scope. It cannot guarantee that a downstream external service applied a bridged action exactly once. Confirm at the final destination.

A production encrypted reader should delegate account login, device verification, room session storage, device changes and key recovery to a maintained [Matrix SDK](https://matrix-org.github.io/matrix-rust-sdk/). An authorized endpoint would decrypt locally only after verification. Treat any second plaintext index, AI client, or backup as another copy of private content. No new encryption protocol is needed.

## Lessons from the local API

Beeper documents a loopback HTTP service on port 23373, [OAuth with PKCE or bearer authorization](https://developers.beeper.com/desktop-api/auth/), [MCP permissions](https://developers.beeper.com/desktop-api/mcp/) and an [experimental WebSocket](https://developers.beeper.com/desktop-api/websocket-experimental/). The WebSocket sequence belongs to a connection. No durable replay guarantee for an interrupted connection was found. A consumer should recheck history. The current headless service requires broader privileges than this agent needs.

The implemented tool boundary uses standard input and output. No web port is exposed to browsers. An agent cannot ask this interface to fetch credentials, change permissions, select a server, join a room, send, mark read or archive. See [the contract](api.md).

## Clean-room boundary and unresolved findings

The work used public documentation, public license files, installed open-source distributions, original code and invented records. No binary inspection, session copying, proprietary code, artwork, private databases or undocumented network emulation was necessary. [Beeper's terms](https://www.beeper.com/terms) restrict extraction and reverse engineering. Public developer interfaces and the absence of a provider restriction are different questions. This project does not depend on interpreting a scraping exception.

Unknowns include the complete internal service topology, exact deployed bridge revisions, per-network failure rates, retention on this owner's accounts, group and media coverage, access to authorized test lines and Page or business approval, and every production send path. Inspect contracts and run a small read-only pilot before changing the existing inbox. The [network matrix](networks.md) lists the separate limits.
