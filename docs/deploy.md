# Publish and deploy

## 1 · Prepare a new public repository

Use a fresh extracted copy after the competition unlock. Never publish your .env, database, local.key, pilot ZIPs or JSONL files. The generator includes no account credentials. If you already ran run.ps1, your .env is for local demo. To add a sandbox key, use the PowerShell snippet below and copy only the new key into your private .env. Keep the existing DATA_KEY.

```powershell
$tenant = Invoke-RestMethod -Method Post -Uri "https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants" -ContentType "application/json" -Body '{"name":"Relay pilot"}'
Add-Content -Encoding ascii .env ("TMS_API_KEY=" + $tenant.api_key)
```

Alternatively, before the first local run install the dependencies and run `python setup_project.py --sandbox` once. It creates a new isolated tenant and private .env. Keep that file outside Git. Restart the local process after editing variables.

Install Git and GitHub CLI, set your Git author, then run in the project root on Windows:

```powershell
gh auth login
.\publish.ps1
```

The script creates a new Git history, stages only the named source and documentation files, asks you to inspect the staged list, then creates a public repo in your account. If using GitHub Desktop, add the extracted directory as a new repository, inspect changes and publish publicly. Keep the hidden .github directory. Check the public URL in a signed-out browser.

## 2 · Vercel

1. Create a new empty Neon PostgreSQL database. Copy its pooled connection URL with TLS enabled. Keep the compute region close to Vercel.
2. In Vercel import your GitHub repository. Use the project root containing app.py, requirements.txt and desk.html. Select FastAPI if prompted. Leave install, output and build overrides blank. Python 3.12 is specified in .python-version.
3. Under environment variables add the following private server-side values before deploying. Use isolated database branches and tokens for preview deployments.

| Name | Value |
|---|---|
| DATABASE_URL | Pooled PostgreSQL URL including sslmode=require |
| DATA_KEY | Generated Fernet key from .env, stable across redeployments |
| OPS_TOKEN | Generated desk login token |
| CRON_SECRET | Generated worker token |
| EVAL_ENABLED | true for judging, false afterwards |
| TMS_API_KEY | Your sandbox tenant key for manual and scheduled polling |

4. Deploy, open /health and expect {"ok":true}. Open / and enter OPS_TOKEN. Try Load demo, then Sync TMS. Ensure the public production URL accepts the judge's POST requests without a Vercel login. Keep desk authentication enabled. Share the desk token only by a private judge channel.
5. Add the GitHub Actions **variable** RELAY_URL with your HTTPS production origin, and **secret** CRON_SECRET matching Vercel. Run the Poll workflow manually once. It requests five pages per invocation and remembers its cursor. GitHub scheduled runs can be delayed. For a one-minute cadence use a reliable authenticated scheduler POSTing /api/jobs instead. Avoid parallel schedulers. The scheduled GitHub workflow is optional and does not require n8n.
6. Run `python sandbox_smoke.py https://YOUR-DEPLOYMENT` from the project root with your local .env. This creates one synthetic case, drives the evaluator hooks, and checks the TMS for one reattempt. Run only against your trusted deployment.

## 3 · Optional transports

Web chat is the primary channel. The desk opens a private link containing a bearer capability in the URL fragment. Give that link only to the intended test customer via an authenticated storefront. Avoid sharing screenshots with the URL bar visible.

See [integration setup](integrations.md) for Gemini, Telegram, web and Telegram voice notes, Twilio callbacks and how to verify them.

## 4 · Operational boundaries

- The jobs endpoint is stateless between runs. Each invocation scans up to 250 records and handles 120 due cases. Bootstrap the backlog by repeating runs. At five-minute intervals a 40-page sweep takes about 40 minutes plus scheduling delays. A minute cadence or more frequent reconciliation is necessary to meet the 30-minute target consistently.
- A TMS outage leaves a Syncing case with the same replay key. Check timeline and shipment status before manual intervention. A timed-out request must never be manually replayed with a new key. Disable the scheduled workflow to pause external actions. STOP takes local effect even if the upstream opt-out is pending.
- Use a dedicated database and tenant for the pilot. Do not rotate DATA_KEY without migrating records and identifiers. Turn off the evaluation hooks after judging. Delete the test database and revoke the sandbox/provider credentials when the pilot ends.
- Before handling real customer data implement per-user SSO and roles, consent and expiry for private links, retention and deletion policy, access auditing, monitored durable scheduling and final-scan reconciliation. Do not enable HTTP body or authorization logging. Add gateway limits to public endpoints.
