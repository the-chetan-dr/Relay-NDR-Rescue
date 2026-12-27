"""Offline replay import. Read the private pack locally, keep only demo fields."""

import sys, json
from pathlib import Path
from app import create
from storage import locked


def run(path):
    count = 0
    with Path(path, "ndr_events.jsonl").open(encoding="utf8") as f:
        while True:
            with locked("private-import") as db:
                for _ in range(100):
                    line = f.readline()
                    if not line:
                        return count
                    e = json.loads(line)
                    e["customer"] = {
                        "preferred_language": e["customer"]["preferred_language"]
                    }
                    create(e, db=db)
                    count += 1


if __name__ == "__main__":
    print("Offline records processed:", run(sys.argv[1]))
