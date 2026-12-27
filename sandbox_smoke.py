"""Explicitly exercise a fresh test NDR on a dedicated sandbox tenant."""

import os, sys, datetime as dt
import httpx
from dotenv import load_dotenv
from agent import today
from tms import ROOT

load_dotenv()


def check():
    key = os.environ["TMS_API_KEY"]
    base = sys.argv[1].rstrip("/")
    if not (base.startswith("https://") or base.startswith("http://127.0.0.1:")):
        raise SystemExit("Use HTTPS or loopback.")
    with httpx.Client(timeout=120) as client:
        headers = {"Authorization": "Bearer " + key}
        e = client.post(
            ROOT + "sandbox/ndr",
            headers=headers,
            json={
                "reason_code": "CUSTOMER_NOT_REACHABLE",
                "language": "en",
                "customer_name": "Test Customer",
            },
        )
        if not e.is_success:
            raise SystemExit("Fixture creation failed. Try again later.")
        awb = e.json()["awb"]
        r = client.post(
            base + "/api/eval/conversations", json={"awb": awb, "tms_api_key": key}
        )
        if r.status_code != 200:
            raise SystemExit(f"Start failed ({r.status_code})")
        cid = r.json()["conversation_id"]
        assert r.json()["messages"]
        offset = 2 if today().weekday() == 5 else 1
        for msg in [
            "parso shaam" if offset == 2 else "kal shaam",
            "haan sahi hai",
            "yes",
        ]:
            r = client.post(
                base + "/api/eval/conversations/" + cid + "/messages",
                json={"text": msg},
            )
            if r.status_code != 200:
                raise SystemExit(f"Message failed ({r.status_code})")
        read = client.get(ROOT + "shipments/" + awb, headers=headers)
        if not read.is_success:
            raise SystemExit("Shipment verification unavailable.")
        assert (
            sum(e["event"] == "REATTEMPT_SCHEDULED" for e in read.json()["timeline"])
            == 1
        )
        print("PASS • One confirmed reattempt after duplicate confirmation")


if __name__ == "__main__":
    check()
