import intelligence as ai
import time, os, json, secrets, hmac, re, datetime
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
import storage as st
import channels
from agent import start, turn, tick, log, say, stop, reply, today
from tms import TMS, Demo

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def require(cond, code=403):
    if not cond:
        raise HTTPException(code, "Request unavailable")


def auth(request: Request):
    token = os.getenv("OPS_TOKEN")
    require(
        (not token and not os.getenv("VERCEL"))
        or (
            token
            and hmac.compare_digest(
                request.headers.get("authorization", ""), "Bearer " + token
            )
        ),
        401,
    )


def enabled():
    require(os.getenv("EVAL_ENABLED", "").lower() in ("true", "1"), 404)


ops = [Depends(auth)]


@app.middleware("http")
async def safe(request, call_next):
    try:
        r = await call_next(request)
    except Exception:
        r = JSONResponse({"detail": "Service unavailable. Retry later."}, 503)
    r.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'",
        }
    )
    return r


@app.exception_handler(ValueError)
def reject(req, e):
    return JSONResponse({"detail": "Shipment unavailable or invalid request"}, 422)


from fastapi.exceptions import RequestValidationError


@app.exception_handler(RequestValidationError)
def invalid(req, e):
    return JSONResponse({"detail": "Invalid input"}, 422)


@app.get("/", response_class=HTMLResponse)
def home():
    return Path(__file__).with_name("desk.html").read_text(encoding="utf8")


@app.get("/health")
def health():
    with st.connection() as db:
        db.execute("SELECT 1")
    return {"ok": True}


def msgs(s, n=0):
    return [{"text": e["text"]} for e in s["events"][n:] if e["role"] == "agent"]


def summary(s):
    return {
        k: s.get(k)
        for k in (
            "id",
            "awb",
            "brand",
            "city",
            "lang",
            "reason_code",
            "outcome",
            "state",
            "created",
            "finished",
            "attempt_no",
            "mode",
        )
    } | dict(
        updated=s["events"][-1]["at"],
        sent=sum(e["role"] in ("agent", "desk") for e in s["events"]),
        read=bool(s.get("responded")),
        **ai.insights(s)
    )


def save(db, s):
    channels.notify(s)
    due = 1e12
    if s["state"] == "Waiting":
        due = (
            s["reminded"] + int(os.getenv("HANDOFF_MIN", 30)) * 60
            if s.get("reminded")
            else s["created"] + int(os.getenv("REMIND_MIN", 20)) * 60
        )
    if s["state"] == "Syncing":
        due = time.time() + 60
    st.put(db, s["id"], s, "case", due)
    st.put(db, "row" + s["id"], summary(s), "row", s["events"][-1]["at"])
    if s["muted"]:
        st.put(db, s["contact"], True)


def api_for(s):
    return TMS(s["key"]) if s["key"] else Demo()


def create(e, key="", mode="Demo", db=None):
    cid = st.digest("case:" + key + ":" + e["ndr_id"])

    def insert(db):
        old = st.get(db, cid)
        if old:
            return old if not st.get(db, old["contact"]) else load(db, cid)
        contact = "mute" + st.digest(
            key + ":" + (e["customer"].get("phone") or e["awb"])
        )
        if st.get(db, contact):
            e["opted_out"] = True
        s = start(e)
        s.update(id=cid, key=key, mode=mode, contact=contact)
        save(db, s)
        return s

    if db is not None:
        return insert(db)
    with st.locked(cid) as con:
        return insert(con)


def load(db, cid):
    s = st.get(db, cid) if re.fullmatch("[0-9a-f]{64}", cid) else None
    require(s and s.get("id") == cid, 404)
    if not s["muted"] and st.get(db, s["contact"]):
        s["muted"] = True
        if s["state"] not in ("Resolved", "Closed"):
            s.update(state="Stopped", outcome="opt_out", pending=None)
    return s


class Begin(BaseModel):
    awb: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,90}$")
    tms_api_key: str = Field(pattern=r"^[!-~]{1,300}$")


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=1200)


@app.post("/api/eval/conversations", dependencies=[Depends(enabled)])
def begin(b: Begin):
    s = create(TMS(b.tms_api_key).find(b.awb), b.tms_api_key, "Sandbox")
    return dict(conversation_id=s["id"], messages=[] if s["muted"] else msgs(s)[:1])


def deliver(cid, b, channel):
    require(b.text.strip(), 422)
    with st.locked(cid) as db:
        s = load(db, cid)
        require(channel != "eval" or s["mode"] == "Sandbox")
        n = len(s["events"])
        if s["state"] == "Syncing" and not stop(b.text.lower()):
            tick(s, api_for(s), time.time())
        else:
            turn(s, b.text, api_for(s))
        save(db, s)
        if s["state"] == "Syncing" and channel == "eval":
            return JSONResponse({"messages": msgs(s, n)}, 503)
        return {"messages": msgs(s, n)}


@app.post("/api/eval/conversations/{cid}/messages", dependencies=[Depends(enabled)])
def evaluate(cid: str, b: Message):
    return deliver(cid, b, "eval")


# Private chat capability is distinct from both operations and evaluation access.
def chatid(request: Request):
    token = request.headers.get("x-chat", "")
    cid = token[:64]
    require(
        len(token) == 128 and hmac.compare_digest(token[64:], st.digest("chat" + cid))
    )
    return cid


@app.get("/api/chat")
def chat(request: Request):
    with st.connection() as db:
        s = load(db, chatid(request))
        return dict(
            lang=s["lang"],
            voice=bool(os.getenv("SPEECH_URL") and os.getenv("SPEECH_TOKEN")),
            brand=s["brand"],
            mode=s["mode"],
            state="Stopped" if s["muted"] else s["state"],
            events=[e for e in s["events"] if e["role"] != "system"],
        )


@app.post("/api/chat")
def send(request: Request, b: Message):
    return deliver(chatid(request), b, "chat")


@app.get("/api/desk", dependencies=ops)
def desk():
    with st.connection() as db:
        rows = [
            json.loads(st.box.decrypt(r[0].encode()))
            for r in st.sql(
                db, "SELECT payload FROM relay WHERE kind='row' ORDER BY due DESC"
            )
        ]

    def cost_for(mode):
        group = [r for r in rows if r["mode"] == mode]
        count = sum(
            r["outcome"] in ("reattempt", "address_update", "prepaid") for r in group
        )
        cost = sum(r["sent"] for r in group) * float(
            os.getenv("MESSAGE_INR", ".10")
        ) + float(os.getenv("FIXED_INR", "0"))
        return round(cost / count, 2) if count else None

    return dict(
        rows=rows,
        services=dict(
            database="PostgreSQL" if st.url else "SQLite",
            gemini=bool(os.getenv("GEMINI_API_KEY")),
            telegram=all(os.getenv(k) for k in ("BOT_TOKEN", "BOT_NAME", "BOT_SECRET")),
            voice=all(
                os.getenv(k)
                for k in (
                    "TWILIO_SID",
                    "TWILIO_TOKEN",
                    "TWILIO_FROM",
                    "VOICE_TEST_TO",
                    "VOICE_TEST_AWB",
                    "PUBLIC_URL",
                )
            )
            and os.getenv("VOICE_OPT_IN") == "yes",
            transcription=bool(os.getenv("SPEECH_URL") and os.getenv("SPEECH_TOKEN")),
            evaluation=os.getenv("EVAL_ENABLED", "").lower() in ("true", "1"),
        ),
        cost={m: cost_for(m) for m in ("Sandbox", "Demo")},
        connected=bool(os.getenv("TMS_API_KEY")),
    )


@app.get("/api/case/{cid}", dependencies=ops)
def detail(cid: str):
    with st.connection() as db:
        s = load(db, cid)
        return summary(s) | dict(
            events=s["events"],
            token=cid + st.digest("chat" + cid),
            muted=s["muted"],
            invite=bool(
                os.getenv("BOT_TOKEN")
                and os.getenv("BOT_NAME")
                and not s.get("telegram")
            ),
        )


@app.post("/api/case/{cid}", dependencies=ops)
def control(cid: str, b: Message):
    with st.locked(cid) as db:
        s = load(db, cid)
        a = b.text
        require(
            not s["muted"] and s["state"] not in ("Resolved", "Closed", "Syncing"), 409
        )
        if a == "take":
            s.update(state="Human")
            log(s, "Desk took over")
        elif a == "release" and s["state"] == "Human":
            s.update(state="Active", pending=None)
            log(s, "Agent resumed")
            reply(s, say(s, s["reason_code"]))
        elif (
            a in ("thanks", "slot", "ADDRESS_ISSUE", "help", "pin", "close_politely")
            and s["state"] == "Human"
        ):
            log(s, "Desk reply", say(s, a), "desk")
            if a == "close_politely":
                s.update(state="Closed", outcome="close_politely")
        elif a.startswith("custom:") and s["state"] == "Human":
            message = a[7:].strip()
            require(ai.safe_custom(message), 422)
            log(s, "Desk reply", message, "desk")
        else:
            raise HTTPException(409)
        save(db, s)
        return {"ok": True}


@app.post("/api/demo", dependencies=ops)
def demo():
    codes = [
        "CUSTOMER_NOT_REACHABLE",
        "ADDRESS_ISSUE",
        "COD_NOT_READY",
        "CUSTOMER_REFUSED",
        "FUTURE_DELIVERY_REQUESTED",
    ]
    for i in range(15):
        e = dict(
            awb="DEMO" + str(81032 + i),
            attempt_no=1 + i % 2,
            ndr_id="demo" + str(i),
            brand=[
                "Wakefit",
                "Plum",
                "boAt",
                "Snitch",
                "Bewakoof",
                "Mamaearth",
                "Sugar Cosmetics",
            ][i % 7],
            reason_code=codes[i % 5],
            customer={
                "preferred_language": ["en", "hi", "ta", "hinglish", "en"][i % 5]
            },
            address={
                "city": ["Mumbai", "Delhi", "Chennai", "Pune", "Bengaluru"][i % 5]
            },
            attempted_at=datetime.datetime.fromtimestamp(
                time.time() - (i + 1) * 420, datetime.timezone.utc
            ).isoformat(),
        )
        s = create(e)
        if i < 7 and not s.get("responded"):
            deliver(
                s["id"],
                Message(
                    text=[
                        "tomorrow evening",
                        "Flat 15, Green Road, near Metro, 110016",
                        "UPI",
                        "cancel",
                        "human please",
                        "tomorrow morning",
                        "Nobody called me but it was marked unavailable",
                    ][i]
                ),
                "demo",
            )
            if i < 4:
                deliver(s["id"], Message(text="yes"), "demo")
    return {"ok": True}


def poll(pages):
    key = os.getenv("TMS_API_KEY")
    require(key, 409)
    api = TMS(key)
    count = 0
    cursor = "page" + st.digest(key)
    for _ in range(pages):
        with st.locked(cursor) as db:
            n = st.get(db, cursor, 1)
            batch = api.page(n)
            for e in batch["data"]:
                if st.url:
                    st.advisory(db, st.digest("case:" + key + ":" + e["ndr_id"]))
                create(e, key, "Sandbox", db)
                count += 1
            nxt = batch["next_page"]
            st.put(db, cursor, nxt or 1)
        if not nxt:
            break
    return {"scanned": count, "next": nxt}


@app.post("/api/poll", dependencies=ops)
def sync():
    return poll(1)


@app.post("/api/jobs")
def jobs(request: Request):
    secret = os.getenv("CRON_SECRET")
    require(
        secret
        and hmac.compare_digest(
            request.headers.get("authorization", ""), "Bearer " + secret
        )
    )
    try:
        feed = poll(5) if os.getenv("TMS_API_KEY") else {}
    except (RuntimeError, ValueError):
        feed = {"poll_error": True}
    with st.connection() as db:
        ids = [
            r[0]
            for r in st.sql(
                db,
                "SELECT id FROM relay WHERE kind='case' AND due<=? ORDER BY due LIMIT 120",
                time.time(),
            )
        ]
    for cid in ids:
        with st.locked(cid) as db:
            s = load(db, cid)
            tick(s, api_for(s), time.time())
            dial = channels.voice_ready(s)
            if dial:
                s["voice_attempted"] = True
                log(s, "Voice test reserved")
            save(db, s)
        if dial:
            with st.locked(cid) as db:
                s = load(db, cid)
                if not s["muted"] and not s.get("responded") and s["state"] == "Human":
                    log(s, channels.voice(s))
                    save(db, s)
    if feed.get("poll_error"):
        raise HTTPException(503, "Feed unavailable")
    return {"processed": len(ids)} | feed


# A customer must initiate a private conversation using the one-use invitation.
@app.post("/api/invite/{cid}", dependencies=ops)
def invite(cid: str):
    require(
        os.getenv("BOT_TOKEN") and os.getenv("BOT_NAME") and os.getenv("BOT_SECRET"),
        409,
    )
    with st.locked(cid) as db:
        s = load(db, cid)
        require(not s["muted"] and not s.get("telegram"), 409)
        token = secrets.token_urlsafe(24)
        st.put(
            db, "invite" + st.digest(token), dict(cid=cid, expires=time.time() + 900)
        )
        return {"url": "https://t.me/" + os.environ["BOT_NAME"] + "?start=" + token}


@app.post("/api/telegram")
def telegram(update: dict, request: Request):
    secret = os.getenv("BOT_SECRET")
    require(
        secret
        and os.getenv("BOT_TOKEN")
        and hmac.compare_digest(
            request.headers.get("x-telegram-bot-api-secret-token", ""), secret
        )
    )
    m = update.get("message", {})
    chat = m.get("chat", {})
    text = m.get("text", "").strip()
    if (
        chat.get("type") != "private"
        or (not text and not m.get("voice"))
        or len(text) > 1200
    ):
        return {"ok": True}
    uid = chat["id"]
    alias = "tg" + st.digest(str(uid))
    if text.startswith("/start "):
        token = "invite" + st.digest(text[7:])
        with st.locked(token) as db:
            info = st.get(db, token, {})
            if info.get("expires", 0) < time.time() or st.get(db, alias):
                return {"ok": True}
            cid = info["cid"]
            if st.url:
                st.advisory(db, cid)
            s = load(db, cid)
            if s["muted"] or s.get("telegram"):
                return {"ok": True}
            s.update(telegram=uid, sent_to_bot=0)
            log(s, "Telegram linked")
            st.put(db, alias, cid)
            st.put(db, token, {})
            save(db, s)
    else:
        with st.connection() as db:
            cid = st.get(db, alias)
        if cid:
            with st.locked(cid) as db:
                s = load(db, cid)
                if s.get("telegram") == uid and m["message_id"] > s.get("last_tg", -1):
                    s["last_tg"] = m["message_id"]
                    if m.get("voice") and not s["muted"]:
                        text = channels.telegram_voice(m["voice"])
                        log(
                            s,
                            "Voice message",
                            "Transcribed" if text else "Transcript unavailable",
                        )
                        if not text:
                            reply(s, "Please type your message.")
                    if text:
                        turn(s, text, api_for(s))
                    save(db, s)
    return {"ok": True}


from fastapi.responses import Response
from urllib.parse import parse_qsl
from xml.sax.saxutils import escape


@app.post("/api/chat/transcribe")
async def transcribe(request: Request):
    cid = chatid(request)
    with st.connection() as db:
        s = load(db, cid)
        require(not s["muted"] and s["state"] not in ("Closed", "Resolved"), 409)
    require(0 < int(request.headers.get("content-length", "0")) <= 3000000, 413)
    from starlette.concurrency import run_in_threadpool

    text = await run_in_threadpool(channels.transcript, await request.body())
    require(text, 422)
    return {"text": text}


@app.post("/api/voice/{cid}/{stage}")
async def voice_callback(request: Request, cid: str, stage: str):
    from twilio.request_validator import RequestValidator
    from starlette.concurrency import run_in_threadpool

    require(
        stage in ("request", "confirm")
        and os.getenv("VOICE_OPT_IN") == "yes"
        and os.getenv("TWILIO_TOKEN")
        and os.getenv("PUBLIC_URL")
    )
    params = dict(parse_qsl((await request.body()).decode(), max_num_fields=100))
    url = os.environ["PUBLIC_URL"].rstrip("/") + request.url.path
    require(
        RequestValidator(os.environ["TWILIO_TOKEN"]).validate(
            url, params, request.headers.get("x-twilio-signature", "")
        )
    )
    return await run_in_threadpool(voice_turn, cid, stage, params)


def voice_turn(cid, stage, params):
    def xml(x):
        return Response(x, media_type="application/xml")

    def finish(msg):
        return xml("<Response><Say>" + escape(msg) + "</Say><Hangup/></Response>")

    with st.locked(cid) as db:
        s = load(db, cid)
        require(
            s.get("voice_attempted")
            and s["awb"] == os.getenv("VOICE_TEST_AWB")
            and params.get("To") == os.getenv("VOICE_TEST_TO")
            and params.get("CallSid")
        )
        if s["muted"]:
            return xml("<Response><Hangup/></Response>")
        text = params.get("SpeechResult", "").strip().lower()[:300]
        digit = params.get("Digits")
        if digit == "9" or stop(text):
            turn(s, "STOP", api_for(s))
            save(db, s)
            return xml("<Response><Hangup/></Response>")
        if (
            s.get("voice_closed")
            or s.get("voice_sid", params["CallSid"]) != params["CallSid"]
        ):
            return finish("This session has ended.")
        if stage == "request":
            if s["state"] != "Human" or s.get("responded"):
                return finish("Please continue in the chat.")
            s.update(voice_sid=params["CallSid"], state="Active", lang="en")
            log(s, "Voice response")
            if digit == "1" or not text:
                text = "human"
            # Only delivery slots are eligible for phone confirmation.
            from agent import slot_data, valid

            f = slot_data(text, today())
            if (
                f.get("slot")
                and valid(f.get("date", ""), today())
                and not re.search(
                    r"cancel|don.t|not |never|instead|return|refuse", text
                )
            ):
                turn(s, text, api_for(s))
            else:
                turn(s, "human", api_for(s))
            if s["state"] == "Confirm" and s["pending"][0] == "reattempt":
                s["voice_proposal"] = s["pending"]
                save(db, s)
                return xml(
                    channels.gather(
                        cid,
                        "confirm",
                        s["events"][-1]["text"]
                        + " Press 1 to confirm, 9 to opt out, or 2 to talk to the desk.",
                    )
                )
        elif (
            s.get("voice_sid")
            and s["state"] == "Confirm"
            and s.get("pending") == s.get("voice_proposal")
        ):
            if digit == "1" or text.rstrip(".") in ("yes", "confirm", "yes please"):
                turn(s, "yes", api_for(s))
                s["voice_closed"] = True
                save(db, s)
                return finish(
                    "Your request was accepted."
                    if s["state"] == "Resolved"
                    else "Check your delivery chat for updates."
                )
        else:
            return finish("Please continue in the chat.")
        s.update(state="Human", pending=None, voice_closed=True, responded=True)
        log(s, "Voice handoff")
        save(db, s)
        return finish("The delivery desk will review your request.")


from fastapi.staticfiles import StaticFiles

app.mount(
    "/assets", StaticFiles(directory=Path(__file__).parent / "assets"), name="assets"
)
