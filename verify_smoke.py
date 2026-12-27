"""Verify the latest matching Relay V3 smoke case without creating or rescheduling anything."""
import os
import sys
import time
from urllib.parse import quote
import httpx
import storage as st
from tms import ROOT

def latest(key):
    with st.connection() as db:
        rows = st.sql(db, "SELECT payload FROM relay WHERE kind='row' ORDER BY due DESC")
        import json
        for (value,) in rows:
            row = json.loads(st.box.decrypt(value.encode()))
            if row.get("mode") != "Sandbox" or row.get("reason_code") != "CUSTOMER_NOT_REACHABLE":
                continue
            case = st.get(db, row["id"])
            if not case or case.get("key") != key:
                continue
            turns = [e["text"] for e in case["events"] if e["role"] == "customer"]
            if turns[:2] in (["kal shaam","haan sahi hai"], ["parso shaam","haan sahi hai"]):
                return case["awb"]
    raise SystemExit("No matching smoke case found. Check the V3 folder, database and TMS tenant.")

def verify(client, awb, key):
    for n in range(5):
        delay = 2 ** (n + 1)
        try:
            r = client.get(ROOT+"shipments/"+quote(awb,safe=""), headers={"Authorization":"Bearer "+key})
            print(f"Lookup {n+1}/5: HTTP {r.status_code}", flush=True)
            if r.is_success:
                body = r.json()
                events = body.get("timeline") if isinstance(body,dict) else None
                if not isinstance(events,list) or any(not isinstance(e,dict) or "event" not in e for e in events):
                    raise SystemExit("Unexpected timeline format. Verification incomplete.")
                count = sum(e["event"] == "REATTEMPT_SCHEDULED" for e in events)
                if count == 1:
                    print("PASS - Exactly one scheduled reattempt in the TMS timeline.")
                    return
                raise SystemExit(f"Found {count} scheduled reattempts. Expected 1. Check the case timeline.")
            if r.status_code == 429:
                try:
                    delay = max(delay, int(r.headers.get("Retry-After","60")))
                except ValueError:
                    delay = 60
            elif r.status_code not in (408,409) and r.status_code < 500:
                break
        except (httpx.HTTPError, ValueError) as exc:
            print(type(exc).__name__)
        if n < 4:
            print(f"Retrying lookup in {delay}s...", flush=True)
            time.sleep(delay)
    raise SystemExit("Verification incomplete. No new shipment or action was requested.")

if __name__ == "__main__":
    key = os.getenv("TMS_API_KEY")
    if not key:
        sys.exit("Missing TMS_API_KEY in V3 .env")
    try:
        awb = latest(key)
    except Exception as exc:
        sys.exit("Could not read local case: "+type(exc).__name__)
    print("Latest matching smoke case ends in",awb[-4:])
    with httpx.Client(timeout=20) as client:
        verify(client,awb,key)
