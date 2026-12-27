# Relay V3 | Windows quick start

## A clean upgrade

1. Stop your old server with Ctrl+C. Keep the whole old folder as a backup. Extract V3 to a **new** directory. Open the folder containing app.py in VS Code.
2. Install Python 3.12 with the Windows py launcher. In a PowerShell terminal run the following.

```powershell
.\run.ps1 -Sandbox
```

This installs dependencies, runs checks and creates a new, private .env and sandbox tenant on first use. Leave the terminal running. If local policy prevents PowerShell scripts, the equivalent commands in the README work without running a script.

3. Visit [localhost](http://127.0.0.1:8000). In the new .env, copy just the value of OPS_TOKEN. Click **Open workspace**. Keep keys out of screenshots and Git.
4. Click **Load demo**. The synthetic queue contains a disputed attempt, a pending confirmation and a staffed case. Click **Insights** to inspect the priority formula, **Take over** for human replies, and **Analytics** to review outcomes. Try dark mode and Export CSV. Use **Sync TMS** for the real sandbox.
5. Open a second terminal at the same root and run the smoke test with the server still running.

```powershell
.\.venv\Scripts\python.exe sandbox_smoke.py http://127.0.0.1:8000
```

The command creates a synthetic shipment and checks the carrier timeline for one reattempt after duplicate confirmation. A transient sandbox error during fixture generation or final read may require another run. Use STOP last with test tenants because fixtures can share a phone. A new shipment for a suppressed contact must stay silent.

## Move to Neon and Vercel

For the fresh V3 key, use an **empty Neon database**. If your existing Neon project has a database named neondb, create a separate database such as relay_v3. Use its pooled connection string including TLS. Add DATABASE_URL to your new private .env and restart the app. Sync TMS again. Old SQLite and V1 records remain separate.

Do not point a new DATA_KEY at an existing encrypted table. V3 can read the V1 schema with the same key, but a key disclosed in chat should be retired. Use fresh credentials for deployment and revoke superseded tokens at their providers. Never publish an old database, .env, upload, or decrypted export. Keep backups private.

Follow [deployment](deploy.md) for GitHub, Vercel and scheduling. Use [integrations](integrations.md) to connect providers. For an emergency rollback stop V3 and start V1 in its original directory with its original database. Do not run both pollers on the same tenant.
