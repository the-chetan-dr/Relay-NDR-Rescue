"""Private local operational preflight. Never prints secrets or sends messages."""

import argparse, os, re, sys
from pathlib import Path
from dotenv import load_dotenv
import httpx
from cryptography.fernet import Fernet


def run():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live",
        action="store_true",
        help="Read provider account status. No phone calls or messages.",
    )
    parser.add_argument(
        "--url",
        help="Check public health and unauthenticated desk rejection at your trusted deployment.",
    )
    args = parser.parse_args()
    failed = []

    def check(name, fn, optional=False):
        try:
            ok = bool(fn())
        except Exception:
            ok = False
        print(("PASS" if ok else "OFF " if optional else "FAIL"), name)
        if not ok and not optional:
            failed.append(name)

    env = os.getenv
    for k in ("OPS_TOKEN", "CRON_SECRET", "TMS_API_KEY"):
        check(k, lambda: len(env(k, "")) >= 16)
    check(
        "Distinct operator and scheduler credentials",
        lambda: env("OPS_TOKEN") != env("CRON_SECRET"),
    )
    check("Fernet key format", lambda: Fernet(env("DATA_KEY", "")))
    check("Judging hooks", lambda: env("EVAL_ENABLED", "").lower() in ("true", "1"))
    check(
        "PostgreSQL URL for deployment",
        lambda: env("DATABASE_URL", "").startswith(("postgres://", "postgresql://")),
    )
    check(
        "Packaged assets",
        lambda: all(
            Path(f).is_file()
            for f in (
                "assets/icons.js",
                "assets/desk.js",
                "assets/desk.css",
                "assets/manrope.woff2",
                "brands.json",
            )
        ),
    )
    if args.url:
        base = args.url.rstrip("/")
        if not re.fullmatch(r"https://[a-zA-Z0-9.-]+|http://127\.0\.0\.1:\d+", base):
            parser.error("Use the HTTPS origin or loopback")
        check(
            "Application health",
            lambda: httpx.get(base + "/health", timeout=30).json()["ok"],
        )
        check(
            "Desk rejects anonymous requests",
            lambda: httpx.get(base + "/api/desk", timeout=30).status_code == 401,
        )
        check(
            "Public judging route accepts validation requests",
            lambda: httpx.post(
                base + "/api/eval/conversations", json={}, timeout=30
            ).status_code
            == 422,
        )
    if args.live:

        def db():
            import psycopg

            with psycopg.connect(env("DATABASE_URL"), connect_timeout=10) as con:
                if not con.execute("SELECT to_regclass('public.relay')").fetchone()[0]:
                    return True
                row = con.execute("SELECT payload FROM relay LIMIT 1").fetchone()
                return row is None or Fernet(env("DATA_KEY")).decrypt(row[0].encode())

        if env("DATABASE_URL"):
            check("Database reachable and sample key readable", db)
        if env("TMS_API_KEY"):
            from tms import TMS

            check(
                "TMS PIN lookup", lambda: TMS(env("TMS_API_KEY")).serviceable("560038")
            )

    def telegram():
        root = "https://api.telegram.org/bot" + env("BOT_TOKEN")
        me = httpx.get(root + "/getMe", timeout=10).json()["result"]
        url = httpx.get(root + "/getWebhookInfo", timeout=10).json()["result"]["url"]
        return (
            me["username"].casefold() == env("BOT_NAME").casefold()
            and url == env("PUBLIC_URL", "").rstrip("/") + "/api/telegram"
        )

    def gemini():
        return httpx.get(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            + env("GEMINI_MODEL", "gemini-3.1-flash-lite"),
            headers={"x-goog-api-key": env("GEMINI_API_KEY")},
            timeout=10,
        ).is_success

    def voice():
        sid = env("TWILIO_SID")
        return (
            httpx.get(
                "https://api.twilio.com/2010-04-01/Accounts/" + sid + ".json",
                auth=(sid, env("TWILIO_TOKEN")),
                timeout=10,
            ).json()["status"]
            == "active"
        )

    for title, keys, fn in [
        (
            "Telegram bot and webhook",
            ["BOT_TOKEN", "BOT_NAME", "BOT_SECRET", "PUBLIC_URL"],
            telegram,
        ),
        ("Gemini model", ["GEMINI_API_KEY"], gemini),
        ("Twilio account", ["TWILIO_SID", "TWILIO_TOKEN"], voice),
    ]:
        if not any(env(k) for k in keys if k != "PUBLIC_URL"):
            print("OFF ", title)
            continue
        check(
            title + (" lookup" if args.live else " configuration"),
            lambda: all(env(k) for k in keys) and (not args.live or fn()),
        )
    if failed:
        print("Check missing or failing settings before public deployment.")
    else:
        print(
            "Core checks passed. Provider calls, real chat and the TMS smoke test are separate checks."
        )
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(run())
