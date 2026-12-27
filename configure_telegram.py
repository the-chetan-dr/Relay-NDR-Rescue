"""Register an optional webhook on your own deployed HTTPS site."""

from dotenv import load_dotenv
import httpx, os, sys

load_dotenv()
url = sys.argv[1].rstrip("/")
if not url.startswith("https://"):
    raise SystemExit("Provide your HTTPS deployment URL")
try:
    r = httpx.post(
        "https://api.telegram.org/bot" + os.environ["BOT_TOKEN"] + "/setWebhook",
        json={
            "url": url + "/api/telegram",
            "secret_token": os.environ["BOT_SECRET"],
            "allowed_updates": ["message"],
        },
        timeout=12,
    )
    if not r.is_success or not r.json()["ok"]:
        raise SystemExit("Registration failed")
except httpx.HTTPError:
    raise SystemExit("Network error")
print("Webhook registered")
