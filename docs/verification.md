# Validation and demo

## V2 checks

The 33 local tests include a suite of 100 additional synthetic permutations covering slot order, corrections, multilingual scripts, duplicate confirmation, refusal, STOP, handoff and invalid dates. These are authored regression tests. No official hidden test set was accessed. The V2 browser run included custom desk messaging, CSV download, theme switching and a 390px viewport. The provider tests use mocks, including signed Twilio callback fixtures. No phone call was placed. Private speech model inference requires a separate worker and was not tested live.

## Evidence from development

- Imported all 2,000 pilot events locally. The private dataset stays out of Git.
- Sample replay used Monday 21 December 2026 IST to make tomorrow and the day after eligible. The harness never uses the gold outcome in the agent. It checks actions, exact date offsets and slots, address fields, specified PIN rejection, one reminder and human handoff, and opt-out. Mock serviceability rejects 999999 and the parser rejects malformed codes. Unsupported days have independent tests.
- 300/300 supplied conversations passed after tuning on the samples. This measures regression coverage on known templates. It cannot predict hidden conversations or natural-language accuracy in production.

| Outcome | Passed / supplied |
|---|---:|
| Reattempt | 97 / 97 |
| Address correction | 55 / 55 |
| Prepaid | 31 / 31 |
| Return | 26 / 26 |
| No reply | 21 / 21 |
| Polite close | 20 / 20 |
| Redirect | 18 / 18 |
| No financial promise | 17 / 17 |
| STOP | 15 / 15 |

At the example assumption of ₹0.10 per agent message and ₹0 fixed cost, 805 messages / 183 accepted rescue actions implies ₹0.44 per action. This excludes labour and any actual voice charges. Replace the assumptions with measured channel spend and allocate overhead through FIXED_INR. No estimated savings are booked.

## Integration evidence

In an isolated hosted sandbox, each of the following writes was repeated with the same idempotency key. Reading the shipment back showed one corresponding event in each case.

| Operation | Timeline event |
|---|---|
| Reattempt | REATTEMPT_SCHEDULED |
| Address | ADDRESS_UPDATED |
| Prepaid | PAYMENT_LINK_SENT |
| Return | RTO_CONFIRMED |
| Suppression | CUSTOMER_OPTED_OUT |

The exact two evaluation endpoints also ran against a fresh test shipment with a Hinglish date and confirmation. A second confirmation produced no duplicate reattempt. Read timeout after write, HTTP 500 and 429 were injected locally. Live PIN checks returned serviceable for 560038 and unserviceable for 999999. A local PostgreSQL instance was exercised for storage. Chromium covered the desktop queue, mobile chat, takeover, desk response and release. Optional Telegram and voice calls were mocked. Vercel and GitHub account workflows still need running in the owner's accounts.

## Two-minute demo

1. Load Demo and select a waiting address issue. Open Customer chat. Give “Flat 14, Lake Road, near Metro Gate, 56003”. Show the rejected PIN event. Send “560038” then “yes”. Show the corrected summary and acknowledged action.
2. Choose an unreachable shipment. Ask for “kal shaam” or “परसों सुबह” with an eligible date. Verify that no write occurs before confirmation. Demonstrate duplicate confirmation.
3. In a separate conversation take over, send an approved reply, resume and type STOP. Show suppression on the timeline.
4. Switch to Sandbox. Use a fresh test order and compare its TMS timeline. Explain the lost-response test and the difference between accepted change and delivered parcel.

## Known boundaries

The local intent model has a small authored vocabulary. Complex multi-intent messages, slang and unusual address formats need human review. The same-city assumption comes from the original NDR. Web chat requires an open private link. Initial reach is not guaranteed without a distribution integration. The ops table measures app transitions. It does not ingest later final delivery scans. Initial TMS backlog, worker scheduling delays and a provider outage can exceed pilot latency targets. Voice is a constrained English test flow with speech recognition and keypad confirmation.
