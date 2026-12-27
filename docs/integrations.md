# Optional integrations and validation

The base desk, multilingual chat and sandbox run without any of these paid providers. Start with synthetic shipments. Open Integrations for configuration indicators. A configured flag only checks settings. Use a separate test account and real delivery checks before a live pilot. Store values on the server only. Restart after changing .env or redeploy after changing hosting variables.

## Gemini fallback

Set GEMINI_API_KEY and optionally GEMINI_MODEL (default gemini-3.1-flash-lite). Use a supported model from your Google AI Studio account that accepts JSON schemas. A request may incur charges. Uncertain messages are reduced to hard-coded English category labels such as busy, later and digital. No user phrase, phone, address, entire transcript, shipment ID or database key is passed into the model. On an error, missing key or unsupported output the local agent continues. Gemini can suggest only a follow-up route. It has no tool to write shipments. Explicit choices, serviceable PINs and confirmation stay local.

Try “I am away for work, can we defer?” in an open chat. Check Timeline for AI routing. Scores under Insights are similarity or model-reported scores. They are uncalibrated. Two unclear replies escalate. Exact rules need no score. A dispute flag records a customer's allegation for review. It cannot establish misconduct. No GPS, call records or proof are fabricated.

## Telegram

Set BOT_NAME (without @), BOT_TOKEN and BOT_SECRET. Generate a dedicated secret with `python -c "import secrets;print(secrets.token_urlsafe(32))"`. Keep this output private. Deploy, configure the same values locally and run `python configure_telegram.py https://YOUR-HOST`. A webhook is exclusive to one bot. Use a dedicated bot. On an active case, click Telegram and share the private 15-minute single-use link with its intended tester. Press Start in a private chat and send “kal shaam”. Validate a confirmation prompt and timeline. Send a date allowed by the pilot calendar. Duplicate Telegram message IDs are ignored. A private chat binds to one shipment. Do not forward the invitation. Telegram receives the visible chat including address confirmations. Obtain permission before using real data.

## Optional speech worker for voice notes

Run on a separate, private Python 3.12 host. Vercel does not load speech model weights. Use the project virtual environment, then install the worker dependencies in that environment. Configure the same long random SPEECH_TOKEN in both processes. Keep the worker isolated and apply request limits. The first run downloads the selected faster-whisper multilingual model and may take several minutes.

```powershell
.\.venv\Scripts\python.exe -m pip install -r speech/requirements.txt
$env:SPEECH_TOKEN = ((Get-Content .env | Where-Object { $_ -like 'SPEECH_TOKEN=*' }) -split '=',2)[1]
.\.venv\Scripts\python.exe -m uvicorn speech.server:app --host 127.0.0.1 --port 8020 --no-access-log
```

For local testing add SPEECH_URL=http://127.0.0.1:8020/transcribe to Relay's .env. For a deployed app use an authenticated, private HTTPS service reachable from Vercel. Restart Relay. In customer chat, click the microphone. The browser asks permission and stops recording at 25 seconds. Review the returned draft before sending it. Telegram voice messages up to 30 seconds are transcribed directly as incoming turns. The service accepts up to 3 MB. No speech provider credentials are returned to the browser. The app does not archive audio. The transcript becomes part of the encrypted conversation.

## Outbound voice test

Twilio requires its own phone and billing or trial eligibility. Set TWILIO_SID, TWILIO_TOKEN, TWILIO_FROM, VOICE_TEST_TO (an explicitly consenting verified tester in E.164 format), VOICE_TEST_AWB (one waiting test case), VOICE_OPT_IN=yes and PUBLIC_URL (exact production HTTPS origin, without a path). Never use an arbitrary customer number. The caller ignores any numbers in the pilot data. The call includes an English speech and keypad menu. Twilio processes the call audio and speech under your provider agreement.

Run the authenticated scheduled worker after the reminder threshold, then after the handoff threshold. The test case must have received no replies. The worker reserves exactly one attempt before calling. Say “tomorrow morning” on an eligible day. Confirm only after listening to the proposed date and slot. Say yes or press 1 at confirmation, press 2 to escalate or 9 to suppress. Only a matching signed callback for the test case and pending slot can book it. Other requests go to the desk. Check the case timeline and Twilio console. The carrier response is distinct from Twilio accepting the call. Turn VOICE_OPT_IN off after the test. Trial limits, provider availability and charges depend on your account.

## Controls

Default timing is 20 minutes until the single reminder and another 30 minutes to desk review. For a controlled test set REMIND_MIN=1 and HANDOFF_MIN=1 before creating a case. Manually run the scheduler twice at least a minute apart. Restore defaults before the pilot. Use one scheduler only. A web chat is a private inbox and needs a link distribution mechanism to reach customers outside the browser.

The dashboard refreshes every six seconds. The Activity view shows the latest recorded event per shipment, up to 100. Each Timeline retains individual turns. CSV exports omit transcript, customer name, phone and street address. Exports still contain shipment references, city and brand and should stay private. Human replies have best-effort financial and sensitive-content checks. Use templates for tightly regulated workflows. Natural language filters cannot guarantee perfect coverage.
