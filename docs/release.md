# V3 | Evidence for the judges

## What changed

An additional 100 conversations were written before modifying the V2 parser. That version passed 65. The first run found unsafe proposals after negation, contradictory time choices, price requests and paused conversations. A generic “yes” could accept an older proposal. After revisions all 100 passed. These cases are now development regressions. They do not measure accuracy on unseen customers. The suite checks the exact slot and date for reattempts, the required action or handoff, and whether any forbidden or duplicate writes occurred. It does not grade wording quality.

The agent recognizes more informal time expressions and uses a read-back for explicit slot changes. It routes disputed payments to the desk, clears offers after uncertainty and avoids acting on quoted instructions. Parsing remains heuristic. A provider score cannot authorize a carrier action.

## Reliability evidence

| Check | Result |
|---|---|
| Pilot pack | 300 of 300 sample replays passed with a mock carrier |
| Additional conversations | 100 of 100 after tuning, available in tests/challenge.txt |
| Unit and integration suite | 33 passing tests including a separate 100-variant parameterized test |
| Local FastAPI to hosted TMS | One accepted reattempt after duplicate confirmation, fresh isolated sandbox tenant |
| Local PostgreSQL contention | 20 confirmations, 10 shipments, 10 unique mock carrier actions, 20 transport attempts |
| Local SQLite contention | Same counts, serialized in a single process |

The concurrency test runs 20 requests through FastAPI at the same time, two per shipment. The mock accepts a write, drops the first response per idempotency key and deduplicates the retry. Each shipment uses a separate synthetic key. PostgreSQL median response was 0.944 s and slowest 1.045 s on this local run. It is a correctness experiment with injected latency. It does not benchmark Vercel, provider uptime, a shared tenant quota or 2,000 simultaneous customers.

## Preflight from the project directory

1. Run the base suite with `python -m unittest discover -s tests`, then `python challenge.py` and `python verify_race.py`. The last two are offline. Race verification defaults to temporary SQLite. To repeat the PostgreSQL experiment, set RELAY_TEST_DATABASE_URL to a **disposable empty** PostgreSQL database. The harness creates a relay table with an ephemeral key. Never use the production URL.
2. With your judge deployment's settings in a private .env, run `python readiness.py`. It checks deployment requirements including a PostgreSQL URL. A local SQLite demo is expected to fail this particular requirement.
3. Run `python readiness.py --live --url https://YOUR-HOST` with your real deployment origin. This checks live provider metadata for configured accounts, a TMS PIN lookup, database access, anonymous desk rejection and judge-route validation. No calls or messages are placed. Set PUBLIC_URL for Telegram verification. Do not send keys or .env to the judges.
4. Run `python sandbox_smoke.py https://YOUR-HOST` on a trusted deployment. It creates one synthetic NDR. Confirm an actual delivery retry event in the sandbox. Check the scheduled workflow and test template and custom replies.
5. Verify Telegram link and acknowledgment with a consenting account. If voice is approved, call only the designated test number using the instructions in integrations.md. Confirm the agent reads the correct slot before approving. Verify an opt-out last. Disable voice afterwards.

## Honest demo boundaries

The attached captioned video is a sequence of browser captures from the running app in Demo mode, using synthetic shipments. The race result is from a separate local test. Gemini, Telegram, Twilio, the optional transcription service, GitHub publication and Vercel deployment need owner configuration and end-to-end checks. Do not present demo metrics as real savings. Share the public code only after checking the rules for reuse and AI assistance.
