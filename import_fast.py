"""Relay V3 pilot import. Run from the project root: python import_fast.py .\u005cpilot"""
import json
import sqlite3
import sys
from pathlib import Path
from contextlib import closing
import storage as st
from app import create

class Stage:
    """Run V3's existing create/save queries in a local in-memory batch."""
    def __init__(self, mem):
        self.mem = mem

    def execute(self, query, args):
        return self.mem.execute(query.replace("%s", "?"), args)

def batch(db, events):
    ids = [st.digest("case::" + e["ndr_id"]) for e in events]
    contacts = ["mute" + st.digest(":" + e["awb"]) for e in events]
    keys = ids + contacts
    query = "SELECT id,payload FROM relay WHERE id IN (" + ",".join("?" for _ in keys) + ")"
    existing = dict(st.sql(db, query, *keys).fetchall())
    with closing(sqlite3.connect(":memory:")) as mem:
        mem.execute("CREATE TABLE relay(id TEXT PRIMARY KEY, kind TEXT, payload TEXT, due REAL)")
        for k, payload in existing.items():
            st.box.decrypt(payload.encode())  # Abort if the encryption key doesn't match.
            if k.startswith("mute"):
                mem.execute("INSERT INTO relay VALUES (?, 'meta', ?, 0)", (k, payload))
        stage = Stage(mem)
        for cid, event in zip(ids, events):
            if cid not in existing:
                event["customer"] = {"preferred_language": event["customer"]["preferred_language"]}
                create(event, db=stage)
        rows = mem.execute("SELECT * FROM relay WHERE kind IN ('case','row')").fetchall()
        if rows:
            values = ",".join(["(?,?,?,?)"] * len(rows))
            st.sql(db, "INSERT INTO relay(id,kind,payload,due) VALUES " + values +
                   " ON CONFLICT(id) DO NOTHING", *(x for row in rows for x in row))
        return sum(row[1] == "case" for row in rows)

def run(folder):
    with (Path(folder) / "ndr_events.jsonl").open(encoding="utf-8-sig") as f:
        lines = [line for line in f if line.strip()]
    print(f"{len(lines)} records | {'PostgreSQL' if st.url else 'SQLite'}", flush=True)
    with st.connection() as db:
        if st.url:
            name = db.execute("SELECT current_database()").fetchone()[0]
            if name != "relay_v3":
                sys.exit("Check DATABASE_URL. Expected relay_v3. Import cancelled.")
            db.commit()
        for i in range(0, len(lines), 100):
            events = [json.loads(line) for line in lines[i:i+100]]
            print(f"Checking batch {i//100+1}...", flush=True)
            if st.url:
                db.execute("SET LOCAL lock_timeout = '12s'")
                db.execute("SET LOCAL statement_timeout = '60s'")
                st.advisory(db, "private-import")
            new = batch(db, events)
            db.commit()
            print(f"{i+len(events)}/{len(lines)} committed | {new} new in batch", flush=True)
    print("Import complete.")

if __name__ == "__main__":
    try:
        run(sys.argv[1] if len(sys.argv)>1 else "pilot")
    except KeyboardInterrupt:
        sys.exit("Stopped. Completed batches are saved.")
    except Exception as exc:
        sys.exit(f"Import stopped: {type(exc).__name__}. Check database, DATA_KEY and pilot path. If LockNotAvailable, stop the other importer first.")
