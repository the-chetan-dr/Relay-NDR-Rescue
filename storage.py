"""Encrypted records. PostgreSQL advisory locks serialize transitions across workers."""

import sqlite3, os, time, json, threading, contextlib, hashlib, hmac, secrets
from cryptography.fernet import Fernet
from dotenv import load_dotenv

load_dotenv()
url = os.getenv("DATABASE_URL")
secret = os.getenv("DATA_KEY")
if os.getenv("VERCEL") and not (
    url and secret and os.getenv("OPS_TOKEN") and os.getenv("CRON_SECRET")
):
    raise RuntimeError("Configure DATABASE_URL, DATA_KEY, OPS_TOKEN and CRON_SECRET")
if not secret:
    try:
        with open("local.key", "xb") as f:
            f.write(Fernet.generate_key())
    except FileExistsError:
        pass
    secret = open("local.key", "rb").read().strip()
box = Fernet(secret)


def digest(text):
    return hmac.new(
        (secret.encode() if isinstance(secret, str) else secret),
        text.encode(),
        hashlib.sha256,
    ).hexdigest()


guard = threading.RLock()
ready = False


@contextlib.contextmanager
def connection():
    global ready
    if url:
        import psycopg

        db = psycopg.connect(url, connect_timeout=8, prepare_threshold=None)
    else:
        db = sqlite3.connect(os.getenv("SQLITE_PATH", "relay.db"), timeout=15)
    try:
        if not ready:
            db.execute(
                "CREATE TABLE IF NOT EXISTS relay (id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL, due DOUBLE PRECISION NOT NULL)"
            )
            db.execute("CREATE INDEX IF NOT EXISTS relay_due ON relay(kind,due)")
            db.commit()
            ready = True
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def sql(db, q, *args):
    return db.execute(q.replace("?", "%s") if url else q, args)


@contextlib.contextmanager
def locked(key):
    with contextlib.nullcontext() if url else guard:
        with connection() as db:
            if url:
                advisory(db, key)
            yield db


def get(db, k, default=None):
    row = sql(db, "SELECT payload FROM relay WHERE id=?", k).fetchone()
    return json.loads(box.decrypt(row[0].encode())) if row else default


def put(db, k, obj, kind="meta", due=0):
    v = box.encrypt(json.dumps(obj, ensure_ascii=False).encode()).decode()
    sql(
        db,
        "INSERT INTO relay VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,due=excluded.due",
        k,
        kind,
        v,
        due,
    )


def reserve(key):
    # Store a rolling minute per tenant, including retries.
    while True:
        with locked("rate" + key) as db:
            now = time.time()
            ts = [t for t in get(db, "rate" + key, []) if t > now - 60.1]
            if len(ts) < 30:
                put(db, "rate" + key, ts + [now])
                return
            delay = ts[0] + 60.2 - now
        time.sleep(max(0.1, delay))


def advisory(db, key):
    sql(
        db,
        "SELECT pg_advisory_xact_lock(?)",
        int.from_bytes(bytes.fromhex(digest(key)[:16]), "big", signed=True),
    )
