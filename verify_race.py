"""Run isolated concurrent calls against real app routes and a synthetic carrier.
For Postgres use only a disposable database via RELAY_TEST_DATABASE_URL.
"""

import os, tempfile, time, threading, statistics, uuid, datetime, json
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from cryptography.fernet import Fernet
import httpx


def run():
    with tempfile.TemporaryDirectory() as tmp:
        url = os.getenv("RELAY_TEST_DATABASE_URL", "")
        os.environ.update(
            DATABASE_URL=url,
            SQLITE_PATH=tmp + "/scratch.db",
            DATA_KEY=Fernet.generate_key().decode(),
            EVAL_ENABLED="true",
            TMS_API_KEY="",
            BOT_TOKEN="",
            GEMINI_API_KEY="",
            OPS_TOKEN="qa",
            CRON_SECRET="qa",
        )
        import app, storage, agent
        from fastapi.testclient import TestClient
        from tms import TMS
        from collections import Counter

        # Abort when someone supplies a populated production database.
        if url:
            import psycopg

            with psycopg.connect(url) as db:
                if db.execute("SELECT to_regclass('public.relay')").fetchone()[0]:
                    raise RuntimeError("Use a fresh empty database for this test")
        applied = {}
        tries = Counter()
        mutex = threading.Lock()

        def carrier(method, url, **kw):
            assert method == "POST" and url.endswith("/reattempt")
            idem = kw["headers"]["Idempotency-Key"]
            with mutex:
                tries[idem] += 1
                if idem not in applied:
                    applied[idem] = kw["json"]
                    raise httpx.ReadTimeout("Accepted, response dropped")
                assert applied[idem] == kw["json"]
                return httpx.Response(200, json={"ok": True})

        with TestClient(app.app) as client:
            ids = []
            for i in range(10):
                key = uuid.uuid4().hex
                e = dict(
                    awb="QA" + str(i),
                    brand="QA",
                    reason_code="CUSTOMER_NOT_REACHABLE",
                    ndr_id="qa" + str(i),
                    attempted_at="2026-12-21T00:00:00Z",
                    attempt_no=1,
                    customer={},
                    address={"city": "Pune"},
                )
                s = app.create(e, key, "Sandbox")
                path = "/api/eval/conversations/" + s["id"] + "/messages"
                day = (
                    "day after tomorrow" if agent.today().weekday() == 5 else "tomorrow"
                )
                assert (
                    client.post(path, json={"text": day + " morning"}).status_code
                    == 200
                )
                ids.append(path)
            gate = threading.Barrier(20)

            def worker(path):
                gate.wait(timeout=15)
                start = time.perf_counter()
                result = client.post(path, json={"text": "yes"})
                assert result.status_code == 200, result.status_code
                return time.perf_counter() - start

            # Patch only the TMS module transport. Keep HTTP client, locks, retries and DB real.
            from types import SimpleNamespace

            with patch(
                "tms.httpx", SimpleNamespace(request=carrier, HTTPError=httpx.HTTPError)
            ), ThreadPoolExecutor(20) as pool:
                durations = list(pool.map(worker, ids + ids))
            assert len(applied) == 10 and all(n == 2 for n in tries.values())
            for p in ids:
                events = app.detail(p.split("/")[-2])["events"]
                assert sum(e["event"] == "Write acknowledged" for e in events) == 1
            print(
                json.dumps(
                    dict(
                        engine="PostgreSQL" if url else "SQLite",
                        concurrent_requests=len(durations),
                        shipments=len(ids),
                        accepted=len(applied),
                        attempts=sum(tries.values()),
                        median_seconds=round(statistics.median(durations), 3),
                        slowest_seconds=round(max(durations), 3),
                    )
                )
            )


if __name__ == "__main__":
    run()
