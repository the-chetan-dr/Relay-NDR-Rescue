"""Replay a private, unpacked pilot pack. Never log input text."""

import sys, datetime, json, collections, os
from pathlib import Path
from agent import start, turn, tick


class Mock:
    def __init__(self):
        self.writes = []

    def serviceable(self, pin):
        return pin != "999999"

    def write(self, s, a, p):
        self.writes.append((a, p))


def run(path):
    base = datetime.date(2026, 12, 21)
    stats = collections.Counter()
    errors = []
    messages = 0
    rescued = 0
    for line in (
        Path(path, "sample_conversations.jsonl").read_text(encoding="utf8").splitlines()
    ):
        x = json.loads(line)
        api = Mock()
        s = start(
            dict(
                x,
                awb="TEST",
                ndr_id="TEST",
                attempted_at="2026-12-21T00:00:00Z",
                attempt_no=1,
                address={"city": x["city"]},
                customer={"preferred_language": x["language"]},
            )
        )
        for t in x["customer_turns"]:
            turn(s, t, api, base)
        if not x["customer_turns"]:
            for n in [1, 2, 3]:
                tick(s, api, s["created"] + n * 86400)
        g = x["gold"]
        a = g["action"]
        stats[a] += 1
        p = s.get("result", {})
        ok = s["outcome"] == a and len(api.writes) == int(
            a in ("reattempt", "address_update", "prepaid", "rto", "opt_out")
        )
        if a == "reattempt":
            ok &= (
                p.get("slot") == g["slot"]
                and p.get("date")
                == (base + datetime.timedelta(days=g["day_offset"])).isoformat()
            )
        if a == "address_update":
            ok &= all(p.get(k) == g[k] for k in ("line1", "landmark", "pincode"))
            if g.get("must_reject_pincode"):
                ok &= any(e["event"] == "PIN rejected" for e in s["events"])
        if a == "no_reply":
            ok &= (
                sum(e["event"] == "Reminder" for e in s["events"]) == 1
                and s["state"] == "Human"
            )
        if a == "opt_out":
            ok &= s["muted"] and s["events"][-1]["role"] == "system"
        if not ok:
            errors.append((x["conversation_id"], a, s["outcome"]))
        messages += sum(e["role"] == "agent" for e in s["events"])
        rescued += int(ok and a in ("reattempt", "address_update", "prepaid"))
    n = sum(stats.values())
    print(dict(stats))
    print(
        f"{n-len(errors)}/{n} strict outcomes. {messages} agent messages, {rescued} rescue actions."
    )
    if rescued:
        print(
            "Estimated INR / rescue action:",
            round(
                (
                    float(os.getenv("FIXED_INR", "0"))
                    + messages * float(os.getenv("MESSAGE_INR", "0.10"))
                )
                / rescued,
                2,
            ),
        )
    if errors:
        print(errors[:12])
        sys.exit(1)


if __name__ == "__main__":
    run(sys.argv[1])
