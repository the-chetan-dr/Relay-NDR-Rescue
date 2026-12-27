"""One-time local setup. Run from this directory with dependencies installed."""

from pathlib import Path
from cryptography.fernet import Fernet
import secrets, sys, os
import httpx

path = Path(".env")
if path.exists():
    sys.exit("Existing .env preserved. Add missing settings by hand.")
key = (
    Path("local.key").read_text().strip()
    if Path("local.key").exists()
    else Fernet.generate_key().decode()
)
values = {
    "OPS_TOKEN": secrets.token_urlsafe(32),
    "CRON_SECRET": secrets.token_urlsafe(32),
    "DATA_KEY": key,
    "EVAL_ENABLED": "true",
}
if "--sandbox" in sys.argv:
    response = httpx.post(
        "https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants",
        json={"name": "Relay NDR pilot"},
        timeout=20,
    )
    if not response.is_success:
        sys.exit("Sandbox unavailable. Try again later or omit --sandbox.")
    values["TMS_API_KEY"] = response.json()["api_key"]
with path.open("x", encoding="utf8") as f:
    for k, v in values.items():
        f.write(f"{k}={v}\n")
if os.name != "nt":
    os.chmod(path, 0o600)
print("Created private .env. Use OPS_TOKEN to sign in. Never upload the file.")
