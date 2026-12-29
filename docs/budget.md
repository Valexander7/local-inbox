# Choosing an approach

**Start with independent readers and an optional Matrix connection.** For one Mac and a few authorized accounts, a homeserver cannot fix a missing platform permission. A maintained server and client become more valuable when a second device, a supported bridge or end-to-end encrypted Matrix rooms are required.

## Comparable estimates

These are planning ranges for one experienced engineer starting from scratch, with one authorized text source, one Mac, read and search, a local text draft, owner review, a single future approved text route, audit, recovery and a pilot. For a comparison assume an eligible business SMS line. The Matrix alternatives must also move those same records into rooms. A bridge demo may need hardening or replacement. The estimate includes equivalent safety behavior, even where it needs a separate tool beside a stock client.

It excludes native mobile apps, end-to-end encrypted multi-network parity, calls, all personal histories, ongoing moderation, account approvals, legal work, paid API onboarding and the time spent waiting on vendors. Actual hours worked and unsupported routes are outside this estimate. Ranges overlap because integration complexity dominates small projects.

| Engineering work | Matrix and stock client | Matrix and custom client | Local connectors |
|---|---:|---:|---:|
| Provisioning and hardening | 24 to 48 h | 24 to 48 h | 12 to 24 h |
| Source reader and replay | 36 to 80 h | 36 to 80 h | 28 to 60 h |
| Local store, identity and search | 24 to 48 h | 36 to 72 h | 32 to 64 h |
| Agent permissions and review | 40 to 72 h | 40 to 72 h | 32 to 56 h |
| Desktop workflow | 16 to 32 h | 120 to 240 h | 24 to 48 h |
| Failure, backup and pilot checks | 40 to 80 h | 64 to 120 h | 32 to 64 h |
| **Initial engineering** | **180 to 360 h** | **320 to 632 h** | **160 to 316 h** |
| Typical upkeep budget | 5 to 12 h/month | 9 to 20 h/month | 3 to 8 h/month |
| First year including upkeep | 240 to 504 h | 428 to 872 h | 196 to 412 h |
| Example first-year labor at ₱1,500/h | ₱360,000 to ₱756,000 | ₱642,000 to ₱1,308,000 | ₱294,000 to ₱618,000 |

The illustrative peso rate is an adjustable value for an hour of engineering time. Use your own rate for planning. First year equals initial engineering plus twelve monthly maintenance allocations. The [model inputs](evidence/estimates.json) back the calculator in the [offline report](report.html). A real project should replace those inputs after measuring the first accepted pilot.

## Reliability and trade-offs

| Approach | Reliability hypothesis | Failure domains and upkeep | When to choose it |
|---|---|---|---|
| Extend a Matrix bridge and use an existing client | Good fit when an actively supported bridge already covers the allowed account, device recovery and media. | Provider session, connector database, application service, homeserver, client keys and index can each drift. Patch and restore them as a set. | A second device needs standard room sync or the team already operates Matrix. Evaluate [mautrix](https://docs.mau.fi/bridges/), [Synapse](https://github.com/element-hq/synapse) and [Element](https://github.com/element-hq/element-web). |
| Build a unified desktop around Matrix | Best potential for a consistent review experience. Network reliability starts with the same bridges. | All the above plus login flows, client migrations, key recovery, state reconciliation, releases and UI tests. | Stock clients fail measured workflow tests, more than one approved network needs the same richer interface and the maintenance budget exists. |
| Keep a local store and add supported connectors | Fewest moving parts on a single awake Mac. Coverage is narrowest where no approved interface exists. | Sleep, offline periods, source retention, limits and provider policy. Each source owns retries and identity. An unrepairable gap stays visible. | Start here. A Matrix reader can be added without requiring other sources to run through it. |

A bridged desktop with no supported access to the target account has zero useful personal coverage regardless of server uptime. No provider reliability percentage was measured.

## Operating costs

- **Current build.** No paid service, public domain, number rental, account enrollment or API fee is required for the synthetic demo. An existing Mac contributes power, wear, local storage and backup. For example, 5 extra watts for 720 hours means 3.6 kWh per month. Multiply by the actual tariff. No power draw was measured.
- **Private Matrix host.** Existing hardware can avoid a hosting bill. For a small dedicated VPS, [DigitalOcean's published examples](https://www.digitalocean.com/pricing/droplets) show USD 12/month for 2 GiB and USD 24/month for 4 GiB, or USD 144 to 288/year before backups, storage growth, tax or extra traffic. Capacity and availability need separate tests. Private hosting still puts bridge plaintext on that host.
- **Retention.** A scenario of 300 messages a day at 2 KiB each after indexing gives about 214 MiB/year. Ten attachments per day at 2 MiB each add about 7.1 GiB/year before backups. This prototype does not download attachments. Measure actual volume and retention requirements before choosing storage.
- **Provider SMS.** [Twilio's Philippines page](https://www.twilio.com/en-us/sms/pricing/ph) shows USD 142/month for its listed mobile number, USD 0.241 outbound and USD 0.024 inbound per segment. At 100 segments each way that is 142 + 24.10 + 2.40 = **USD 168.50/month** before fees. Check [local restrictions](https://www.twilio.com/en-us/guidelines/ph/sms) and availability. A business line does not provide personal texting rights. A local Android gateway instead depends on a device, SIM and carrier plan.
- **WhatsApp Business.** Budget by destination market, category and billable delivered template volume, plus any provider fee. Check the [current rate card](https://whatsappbusiness.com/products/platform-pricing/) for eligible service-window exemptions. No rate was assumed for this owner's contacts. A Messenger Page also has its own review and operating costs.
- **Viber.** The [commercial model](https://help.viber.com/hc/en-us/articles/15247629658525-Bot-commercial-model) and [rate card](https://www.forbusiness.viber.com/documents/chatbots.pdf) indicate EUR 115 per bot per month plus EUR 0.0038 per billed chatbot-initiated message to a Philippine subscriber. At 1,000 such deliveries the illustration is **EUR 118.80/month**. The [separate FAQ](https://help.viber.com/hc/en-us/articles/15383950711197-Rakuten-Viber-chatbot-commercial-model-FAQ) still gives EUR 100 as the base. Get a written quote and license approval before budgeting. Neither fee purchases personal history.
- **Human and AI costs.** The software runs without a model call. A user who connects an external agent can incur usage fees and disclose content to that provider. Account for review time, incident support and any required data-processing agreement separately.

## What the next money would buy

The first sensible spend is a short, read-only validation on an already available test source. Allow 8 to 16 engineering hours for setup, independent reconciliation and a restore drill, excluding observation time. An authorized business webhook gateway with replay protection, isolated credentials and provider reconciliation could add 30 to 80 hours per integration. Mature Matrix encryption and verified device recovery could add 60 to 140 hours. Those are optional work packages with overlap. Do not add them to the baseline blindly. Stop that route if the provider denies permission.
