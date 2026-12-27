"""Optional delivery transports. Web chat needs neither provider."""

import os, httpx, re
from agent import log


def voice_ready(s):
    return (
        os.getenv("VOICE_TEST_AWB") == s["awb"]
        and os.getenv("VOICE_OPT_IN") == "yes"
        and s.get("outcome") == "no_reply"
        and not s.get("responded")
        and not s.get("muted")
        and not s.get("voice_attempted")
        and all(
            os.getenv(k)
            for k in ["TWILIO_SID", "TWILIO_TOKEN", "TWILIO_FROM", "VOICE_TEST_TO"]
        )
    )


def voice(s=None):
    # Only call an explicitly allowlisted test phone, never any number from sandbox records.
    if s is not None and not os.getenv("PUBLIC_URL", "").startswith("https://"):
        return "Missing public callback"
    sid = os.environ["TWILIO_SID"]
    try:
        r = httpx.post(
            "https://api.twilio.com/2010-04-01/Accounts/" + sid + "/Calls.json",
            auth=(sid, os.environ["TWILIO_TOKEN"]),
            timeout=8,
            data={
                "From": os.environ["TWILIO_FROM"],
                "To": os.environ["VOICE_TEST_TO"],
                "Twiml": (
                    gather(
                        s["id"],
                        "request",
                        "This is Relay test delivery support. Say a day and a delivery slot such as tomorrow morning. Press 1 for a human or 9 to opt out.",
                    )
                    if s
                    else "<Response><Say>This is a Relay delivery test. Please open the delivery chat to select a new time. Thank you.</Say></Response>"
                ),
            },
        )
        return "Voice accepted" if r.is_success else "Voice rejected"
    except httpx.HTTPError:
        return "Voice status unknown"


def notify(s):
    if s["muted"] or not s.get("telegram") or not os.getenv("BOT_TOKEN"):
        return
    events = s["events"][s["sent_to_bot"] :]
    texts = [x["text"] for x in events if x["role"] in ("agent", "desk")]
    s["sent_to_bot"] = len(s["events"])
    if not texts:
        return
    try:
        r = httpx.post(
            "https://api.telegram.org/bot" + os.environ["BOT_TOKEN"] + "/sendMessage",
            json={"chat_id": s["telegram"], "text": "\n".join(texts)[:4000]},
            timeout=6,
        )
        log(s, "Telegram sent" if r.is_success else "Telegram delivery failed")
    except httpx.HTTPError:
        log(s, "Telegram delivery unknown")


def transcript(content):
    url = os.getenv("SPEECH_URL", "")
    token = os.getenv("SPEECH_TOKEN")
    if (
        not token
        or not url.startswith(("https://", "http://127.0.0.1:"))
        or not 0 < len(content) <= 3000000
    ):
        return ""
    try:
        r = httpx.post(
            url,
            headers={
                "Authorization": "Bearer " + token,
                "Content-Type": "application/octet-stream",
            },
            content=content,
            timeout=25,
        )
        if r.is_success:
            t = r.json().get("text", "")
            if isinstance(t, str) and len(t) <= 1200:
                return t.strip()
    except (httpx.HTTPError, ValueError, AttributeError):
        pass
    return ""


def telegram_voice(v):
    if (
        not os.getenv("SPEECH_URL")
        or v.get("duration", 99) > 30
        or v.get("file_size", 0) > 3000000
    ):
        return ""
    token = os.environ["BOT_TOKEN"]
    try:
        file = httpx.get(
            f"https://api.telegram.org/bot{token}/getFile",
            params={"file_id": v["file_id"]},
            timeout=6,
        ).json()["result"]["file_path"]
        if not re.fullmatch(r"[a-zA-Z0-9_/.-]+", file):
            return ""
        r = httpx.get(f"https://api.telegram.org/file/bot{token}/{file}", timeout=8)
        if r.is_success:
            return transcript(r.content)
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        pass
    return ""


def gather(cid, stage, prompt):
    from twilio.twiml.voice_response import VoiceResponse

    r = VoiceResponse()
    action = os.environ["PUBLIC_URL"].rstrip("/") + "/api/voice/" + cid + "/" + stage
    g = r.gather(
        input="speech dtmf",
        num_digits=1,
        action=action,
        method="POST",
        speech_timeout="auto",
        timeout=6,
        language="en-IN",
    )
    g.say(prompt)
    r.say("No response received. Goodbye.")
    return str(r)
