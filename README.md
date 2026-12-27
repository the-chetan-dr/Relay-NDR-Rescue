# Relay V3 · Dellivery NDR Rescue

[V3 test evidence and deployment checks](docs/release.md) · [Three-minute demo script](docs/demo.md)

A multilingual failed-delivery desk for the Dellivery pilot. Customers use private web chat or an optional Telegram bot. The agent collects one concrete change, asks for confirmation and writes to the supplied TMS sandbox. Operators can inspect the history and take over. No n8n, hosted model key or paid messaging service is required for web chat.

![Relay desk with synthetic cases](docs/desk.png)

[Discovery](docs/discovery.md) · [Deploy to Vercel](docs/deploy.md) · [Evidence and demo walkthrough](docs/verification.md) · [Mobile view](docs/chat.png)

## V3 setup

**[Start here on Windows](docs/START-HERE.md)** · [Provider setup](docs/integrations.md) · [Analytics](docs/analytics.png) · [Dark mode](docs/dark.png)

Use a separate extracted directory. For your first run with a new sandbox, use `.\run.ps1 -Sandbox`. Use a new empty database for a new DATA_KEY. The optional Gemini fallback receives only fixed intent tags. The operator console adds guarded free-text replies, an activity feed, CSV, a light/dark theme and case insights. Changes to the source of credentials require restarting the server.

The priority score adds a reason weight (10–32), repeat attempts (0–25), elapsed minutes (0–20) and a review factor (0–30), capped at 100. It is a transparent ranking rule. Historical labels do not establish a calibrated probability of return. Potential avoided freight is a scenario at ₹150–200 per accepted rescue. Reconcile deliveries before reporting actual impact.

## Start on Windows

Install Python 3.12. Extract the ZIP and open the folder containing app.py in VS Code. Run the following in PowerShell.

```powershell
.\run.ps1
```

This creates a local environment, installs dependencies, runs tests, creates a private .env on first use and starts the server. Open http://127.0.0.1:8000, paste OPS_TOKEN from .env, select **Load demo**, pick a waiting case and open **Customer chat**. Send “kal shaam” on a valid day, then “haan sahi hai”. Watch the timeline. A Sunday request should prompt for another day. The demo writes only to your local database.

### Manual setup and real sandbox

Start from a clean extract if you want setup_project.py to create the private configuration. If .env already exists, follow [deployment step 1](docs/deploy.md).

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe setup_project.py --sandbox
.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000 --no-access-log
```

On macOS or Linux use python3.12 and .venv/bin/python. **Sync TMS** pulls one 50-event page using TMS_API_KEY. The scheduled worker in the deployment guide is required for unattended polling, reminder, handoff and queued retries. Run a single local server for SQLite. Vercel requires PostgreSQL. Always set OPS_TOKEN before exposing the app. A missing token is allowed only for local development outside Vercel.

## How it works

```mermaid
flowchart TD
  A[Paginated TMS feed] --> B[Encrypted case store]
  B --> C[Local multilingual agent]
  C --> D[Web chat or Telegram]
  D --> E{Customer intent}
  E --> F[Validate and confirm]
  E --> G[Stop or escalate]
  F --> H[Idempotent TMS write]
  H --> B
  G --> B
  B --> I[Operations timeline]
```

- **agent.py and language.py** combine a small local character trigram similarity classifier, scripted safety rules, field extraction, typed carrier actions and translated responses. Authored prototypes handle fallback intents. The program runs without generative inference. Gemini is optional. Only fixed categories are sent and the model cannot execute carrier actions.
- **tms.py** handles the fixed sandbox origin, 30 requests per rolling minute per key, five attempts with jitter, Retry-After, stable idempotency keys per NDR/attempt/action, live PIN checks and pagination through app.py. A lost write response reuses the same key. Only acknowledged actions show as resolved.
- **storage.py** uses encrypted case, credential and projection records. PostgreSQL advisory locks serialize per-case transitions and quota use across workers. Session contact suppression is tenant-scoped and keyed by a digest. Local SQLite is for development.
- **app.py and desk.html** expose the judge hooks, protected queue, brand and status filters, message and event views, human takeover with approved templates and filtered custom responses and private customer links. The dashboard refreshes every six seconds. Contacted counts cases with an initial outbound chat message, not proof of customer receipt. Rescue rate is accepted retry, address or prepaid actions divided by listed-mode cases. Median time covers resolved actions including returns.
- **brands.json** controls permitted actions, tone and languages. The wildcard is the default. Use en, hi, hinglish and ta. Remove a brand action to route requests for it to a person. STOP always overrides policy.
- **channels.py** provides opt-in Telegram notifications and a gated interactive test call. No outbound calls occur by default.

## Evaluation contract

Set EVAL_ENABLED=true in the judging deployment. These endpoints are public while enabled. Supply a sandbox key only in the request body and never in URLs. The conversation identifier grants access to submit turns. Keep it private.

```http
POST /api/eval/conversations
Content-Type: application/json

{"awb":"YOUR_AWB","tms_api_key":"YOUR_SANDBOX_KEY"}
```

Returns `{"conversation_id":"…","messages":[{"text":"…"}]}`.

```http
POST /api/eval/conversations/{id}/messages
Content-Type: application/json

{"text":"Tomorrow morning"}
```

Returns `{"messages":[{"text":"…"}]}`. Confirm with another message. STOP opts out without sending a farewell. Exhausted write retries return HTTP 503 with the operation pending for replay. Disabled endpoints return 404.

## Run checks

Use your virtual environment Python. Extract the supplied pilot pack into a separate private directory with both JSONL files directly inside it.

```bash
python -m unittest discover -s tests -v
python evaluate.py ../pilot
python import_pilot.py ../pilot
python sandbox_smoke.py http://127.0.0.1:8000
```

The import adds the 2,000 events as Demo cases, discarding the original names, phone numbers and street addresses. The last command requires a running app, evaluator enabled and TMS_API_KEY. It creates a test NDR in that tenant and verifies one confirmed reattempt. The first two commands are offline. See [verification](docs/verification.md) for observed results and limitations.

## Credits

Independent Python implementation for the Dellivery challenge. The supplied client notes and TMS contract define its behaviour. [Telenow Courier Voice AI](https://github.com/TelenowAI/courier-voice-ai-app) informed the attempt-level deduplication design. [Telegraf](https://github.com/telegraf/telegraf) was supplied as a reference. Relay uses Telegram's HTTP Bot API directly. No upstream source trees, test data, credentials or third-party service accounts are bundled. Follow competition disclosure rules when submitting.

## Assets

Bundled Manrope font and Lucide icon subset have their original license files in assets/. The optional speech worker has separate dependencies. The complete visual interface is served from this project.
