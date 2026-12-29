# Feasibility by messaging network

**A business account, a bot and a personal account have different rights and different histories.** The question in this table is whether an authorized new app can reach the owner's existing conversations. Risk labels reflect support, access and maintenance. Live uptime is unknown.

| Network | Official route | Existing personal history | What this build proves | Maintenance judgment |
|---|---|---|---|---|
| Messenger | Page Conversations and Page webhooks | No general personal-inbox grant verified | Signed Page payloads, Page identity, incoming messages and echoes | Medium for Pages. High and excluded for unofficial personal access. |
| WhatsApp | Business Platform Cloud API, eligible Business app coexistence | Individual business history can be limited. No general consumer inbox. | Signed business notifications, exact number ID and business-scoped sender | Medium to high. Business verification, policies and evolving identity fields. |
| iMessage | Messages app, user-invoked extensions and native forwarding | Apple sync within Messages. No supported general third-party read API verified. | No account or device access | High for undocumented readers. Keep native. |
| Viber | Commercial bot and business channels | Bot subscribers only in the bot route | No Viber code or UI automation | Blocked for this open-source use pending written permission. |
| Telegram | TDLib client, separate Bot API | A legitimate user client can access supported cloud history. Bots have a different scope. | Research only, no Telegram data entered the agent | High for AI use given explicit terms and consent limits. |
| SMS | Android permissions and local gateway, provider SMS API, region-limited iPhone carrier API | Android gateway sees its own device. Provider records belong to that number. | Android preview and Twilio business readers exercised through local HTTPS | Medium for an authorized Android line. Existing Philippine iPhone inbox remains outside this build. |

## Messenger

**Supported.** [Page Conversations](https://developers.facebook.com/docs/graph-api/reference/page/conversations/) uses a Page token and lists the required Page permissions, including `pages_manage_metadata`, `pages_read_engagement` and `pages_messaging`. A recipient's identity is scoped to that Page. Start with app-role test users and check review requirements before other access. [Quick start](https://developers.facebook.com/docs/messenger-platform/getting-started/quick-start) and [messages webhook schema](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks/webhook-events/messages/).

Most ordinary interactions open a 24-hour reply window. There are specific exceptions depending on the triggering action. Check eligibility at dispatch, including required disclosures, before any future send. [Messaging rules](https://developers.facebook.com/documentation/business-messaging/messenger-platform/send-messages)

**Open-source option.** [mautrix-meta](https://github.com/mautrix/meta) implements Messenger and Instagram bridging. Publication under the AGPL does not grant permission to automate a personal profile. [Meta's collection policy explanation](https://about.fb.com/news/2021/04/how-we-combat-scraping/) makes permission material. No browser sessions or cookies should be reused.

**Prototype and next test.** The signed-event parser binds the Page, separates customer events from Page echoes, and does not fetch attachments. Test with a dedicated approved Page, one opted-in test user and a known export or Page record as the independent reference. Verify duplicate callbacks, missing attachments, identity changes, echo ordering and permission removal. It cannot read personal Messenger chats.

## WhatsApp

**Supported.** [WhatsApp Business Platform](https://developers.facebook.com/documentation/business-messaging/whatsapp/about-the-platform) delivers business events through webhooks. The [documented notification format](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview/) supports a business-scoped user identifier even without a phone number. The [on-premises API sunset](https://developers.facebook.com/docs/whatsapp/on-premises/sunset/) makes it a poor foundation for a new offline service.

The documented [Business app coexistence flow](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users) requires eligible onboarding through a Solution Partner or Tech Provider. With authorization, up to six months of individual chat messages can sync. Existing group chats do not sync through that flow. Separate business group products or [European interoperability initiatives](https://about.fb.com/news/2026/12/messaging-interoperability-whatsapp-brings-group-messaging-to-third-party-chats-in-europe/) do not establish general Philippine personal history access.

**Permissions and cost.** Apply contact consent, the 24-hour customer-service window, template requirements and the [business messaging policy](https://whatsappbusiness.com/policy/). Review [Business Solution Terms](https://www.whatsapp.com/legal/business-solution-terms/) for the actual entity and region. The indexed terms distinguish primary AI products from ancillary business support and restrict use of business data with models. The canonical page was intermittently inaccessible. Do not treat local processing, an AI provider contract or a user's grant as blanket clearance. Keep real business messages out of AI until the permitted purpose, processors and retention are confirmed.

**Open source.** [mautrix-whatsapp](https://github.com/mautrix/whatsapp) uses [whatsmeow](https://github.com/tulir/whatsmeow). These implement a different interface from Cloud API. The [consumer terms](https://www.whatsapp.com/legal/terms-of-service) restrict unauthorized activity and reverse engineering. Avoid relying on an unofficial linked session.

**Prototype and next test.** Only individual signed business events are ingested. The code does not merge a phone identity with a new business-scoped identity by guesswork. Confirm test-number eligibility, matching number ID, sender continuity, edit and deletion callbacks, and customer-service permissions. No webhook endpoint has been registered. Never enroll a production phone to try this.

## iMessage

**Supported.** [Apple Messages on Mac](https://support.apple.com/en-ph/guide/messages/ichte16154fb/mac) handles the owner's iMessage and configured carrier forwarding. An [MSConversation](https://developer.apple.com/documentation/messages/msconversation) is the conversation of a Messages extension. Its [selected message](https://developer.apple.com/documentation/messages/msconversation/selectedmessage) has extension-specific limits. [MessageUI](https://developer.apple.com/documentation/messageui/mfmessagecomposeviewcontroller) presents user-reviewed carrier-message composition and makes no delivery guarantee. [Shortcuts triggers](https://support.apple.com/guide/shortcuts/communication-triggers-apdd711f9dff/ios) can match incoming criteria. None of those documents establishes an unrestricted personal iMessage history API.

**Open-source options.** [mautrix-imessage](https://github.com/mautrix/imessage) documents a [Mac route](https://docs.mau.fi/bridges/go/imessage/index.html) that relies on Apple's evolving local database and scripting. [BlueBubbles](https://github.com/BlueBubblesApp/bluebubbles-server) describes [additional Mac permissions](https://docs.bluebubbles.app/server/installation-guides/manual-setup). The [Beeper macOS library](https://github.com/beeper/platform-imessage) is a separate automation project. None of these grants access to a Mac, guarantees OS compatibility or establishes an Apple-supported reader.

**Decision.** Keep native Messages. No local database reads, private frameworks, remote relays, device changes or weakening of OS protections. A future owner-initiated share experiment could test one synthetic message and one named attachment on an authorized test device. Record missing history, reactions, edits and receipt behavior. Do not claim inbox sync from a shared item.

## Viber

**Supported.** The [Viber Bot REST API](https://developers.viber.com/docs/api/rest-bot-api/) concerns bot subscribers, commercial provisioning and certified HTTPS callbacks. New bots have required commercial arrangements since February 5, 2024. A bot subscription does not grant an existing personal inbox.

**License conflict.** The [developer terms, section 2](https://www.viber.com/app/uploads/Viber-Developer-Terms-March-2025.pdf#page=2) expressly restrict embedding the API in open-source projects. The existence of a public [Python bot SDK](https://github.com/Viber/viber-bot-python) does not settle the platform contract. See also [general use terms](https://www.viber.com/en/terms/viber-terms-use/). Obtain written permission for the exact distribution and use before adding an adapter.

**Alternatives examined.** A [community Matrix bot bridge](https://github.com/RegionallyFamous/mautrix-viber) targets the bot surface. A [Windows UI bridge](https://github.com/rusty4444/viber-matrix-bridge) describes itself as fragile and incomplete. Beeper listing Viber does not license an independent personal integration. Native UI focus can select the wrong active account and viewing a chat may change its state. No database manipulation, UI scraping or desktop launcher is included. File handling remains blocked until a separately permitted route can preserve and verify each file.

## Telegram

**Supported.** [TDLib](https://core.telegram.org/tdlib) is Telegram's [open-source user-client library](https://github.com/tdlib/td). It handles networking, local persistence and ordered updates. A compliant client needs its own credentials, correct user-visible behavior and attention to secret-chat device scope. A [Bot API](https://core.telegram.org/bots/api#getting-updates) integration has access only to eligible bot updates. Webhooks and polling are mutually exclusive. Pending updates are retained for at most 24 hours. Advancing the polling offset confirms updates, so an experimental reader could disturb another consumer.

**Restrictions matter more than engineering effort here.** The [API terms, sections 1.4 and 1.5](https://core.telegram.org/api/terms) prohibit tampering with read, typing and presence behavior and impose broad AI-use limits. The [content licensing terms](https://telegram.org/tos/content-licensing) describe narrowly scoped exceptions involving affirmative, informed and continuing permission from all relevant users. A personal owner's login is insufficient evidence. [Bot terms](https://telegram.org/tos/bot-developers) also apply. Exporting a chat or using a local model does not automatically settle those rights.

**Decision.** [mautrix-telegram](https://github.com/mautrix/telegram) is available under its own license. Neither that bridge nor TDLib is loaded. No Telegram account, data, bot offset or client installation was used. If permission is established later, assess a separate human-only client first. Never use a bridge to route restricted content into the agent.

## SMS

**Android.** The [Telephony API](https://developer.android.com/reference/android/provider/Telephony) reserves provider writes and direct delivery broadcasts for the default handler. Other reads depend on permission and distribution policy. [Google Play's SMS policy](https://support.google.com/googleplay/android-developer/answer/10208820?hl=en) has tightly reviewed exceptions. Device pairing still requires the relevant permissions and consent.

**Preferred device experiment.** [SMSGate](https://github.com/capcom6/android-sms-gateway) documents [local inbox listing](https://docs.sms-gate.app/features/reading-messages/). Its payload is a preview and its content-derived ID may repeat. This reader pins a recipient line and SIM, combines the upstream ID with sender and time, checks the total and rechecks the first page. An ambiguous collision stops the import. It never triggers a refresh or webhook. The device example uses HTTP. For any real test require a verified TLS endpoint under the owner's control. Never transmit reusable credentials over plain HTTP. No such handset or endpoint was assumed.

**Provider experiment.** [Twilio's Message list](https://www.twilio.com/docs/messaging/api/message-resource) covers a provisioned business number. The adapter reads bounded inbound and outbound history. Use a dedicated, restricted read credential where supported. [Restricted keys](https://www.twilio.com/docs/iam/api-keys/restricted-api-keys) and [test-credential limitations](https://www.twilio.com/docs/iam/test-credentials). The [messaging policy](https://www.twilio.com/en-us/legal/messaging-policy) prohibits personal peer-to-peer traffic. This route cannot replace a consumer SIM. [Country-specific rules](https://www.twilio.com/en-us/guidelines/ph/sms) and [cost model](budget.md) must be checked before provisioning.

**iPhone.** [TelephonyMessagingKit](https://developer.apple.com/documentation/TelephonyMessagingKit) requires the carrier messaging entitlement and user selection of the app. The production documentation requires EU account registration and a device in the EU. Apple-provisioned testing in other regions is a separate case. It covers carrier messages only. The [Google Messages bridge](https://github.com/mautrix/gmessages) follows a different, unofficial path. No session extraction or pairing workaround is included.

## Conditions common to every pilot

Use a distinct test account with written scope, stable participant IDs, known retained history and an independent reference list. The [Meta webhook integrity check](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/) authenticates signed bytes. It cannot prove completeness or freshness. Keep the original app authoritative during comparison, include archived, muted and unresolved read conversations where supported, and flag sources that do not expose those states. Never mark read, change account state, send, restore over production or publish contacts during validation.
