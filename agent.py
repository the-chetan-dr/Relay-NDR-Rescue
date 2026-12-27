import intelligence as ai
import re, json, math, time, os, datetime as dt
from collections import Counter
from pathlib import Path
from language import say, detect, LANGS

BRANDS = json.loads(Path(__file__).with_name("brands.json").read_text())
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def today():
    return dt.datetime.now(IST).date()


def log(s, event, detail="", role="system"):
    s["events"].append(dict(at=time.time(), role=role, event=event, text=detail))


def reply(s, text):
    if not s.get("muted"):
        log(s, "Message", text, "agent")


def policy(s):
    return BRANDS["*"] | BRANDS.get(s["brand"], {})


def start(e):
    s = {
        k: e[k]
        for k in ("awb", "brand", "reason_code", "ndr_id", "attempted_at", "attempt_no")
    }
    s.update(
        city=e["address"]["city"],
        lang=e["customer"].get("preferred_language") or "en",
        state="Waiting",
        created=time.time(),
        events=[],
        fields={},
        pending=None,
        outcome="",
        muted=False,
    )
    if s["lang"] not in policy(s)["languages"]:
        s["lang"] = policy(s)["languages"][0]
    log(s, "NDR received", s["reason_code"].replace("_", " ").title())
    s["events"][0]["at"] = dt.datetime.fromisoformat(
        s["attempted_at"].replace("Z", "+00:00")
    ).timestamp()
    if e.get("opted_out"):
        s.update(muted=True, state="Stopped", outcome="opt_out")
    else:
        prefix = "👋 " if policy(s)["tone"] == "friendly" else ""
        reply(s, prefix + s["brand"] + " · " + say(s, s["reason_code"]) + "  [STOP]")
    return s


# Interpretable character n-gram nearest-prototype intent model. No remote inference.
SEEDS = {
    "prepaid": [
        "pay online",
        "payment link",
        "switch to prepaid",
        "use upi",
        "pay digitally",
        "online payment karna hai",
        "ऑनलाइन भुगतान",
        "ஆன்லைனில்",
    ],
    "rto": [
        "return this parcel",
        "send it back",
        "never ordered",
        "do not need it",
        "cancel my order",
        "wapas bhejo",
        "सामान वापस",
        "திருப்பி அனுப்பு",
    ],
    "reattempt": [
        "try again tomorrow",
        "deliver another day",
        "reschedule delivery",
        "come tomorrow",
        "dobara bhejna",
        "कल भेजना",
        "நாளை வாருங்கள்",
    ],
    "help": [
        "talk to a person",
        "speak to an agent",
        "customer support",
        "human please",
        "operator",
        "प्रतिनिधि",
        "உதவியாளர்",
    ],
}


def vector(t):
    t = " " + t.lower() + " "
    return Counter(t[i : i + 3] for i in range(len(t) - 2))


def norm(v):
    return math.sqrt(sum(x * x for x in v.values())) or 1


MODEL = [(k, vector(t)) for k, v in SEEDS.items() for t in v]


def predict(t):
    v = vector(t)
    score, k = max(
        (sum(v[c] * n for c, n in w.items()) / (norm(v) * norm(w)), k) for k, w in MODEL
    )
    return (k if score > 0.60 else "redirect", round(score * 100))


def slot_data(t, base):
    t = re.sub(r"\bbefore noon\b", "morning", t)
    t = re.sub(r"\b(?:post|after) lunch\b", "afternoon", t)
    t = re.sub(r"\bafter work\b", "evening", t)
    t = re.sub(r"\btomo\b", "tomorrow", t)
    t = re.sub(r"\bmaalai\b", "evening", t)

    d = {}
    match = re.search(r"\b20\d\d-\d\d-\d\d\b", t)
    if match:
        d["date"] = match[0]
    else:
        for pattern, n in [
            (
                "day after tomorrow|after tomorrow|parso|परस|நாளை மறுநாள்|நாளை மறுநாள|naalai maru|in 2 days",
                2,
            ),
            ("tomorrow|tmrw|tmr|tmrw|kal\\b|कल|நாளை|naalai", 1),
            ("today|tonight|aaj|आज|இன்று", 0),
            ("in (?:three|3) days", 3),
        ]:
            if re.search(pattern, t):
                d["date"] = (base + dt.timedelta(days=n)).isoformat()
                break
        for i, name in enumerate(
            "monday tuesday wednesday thursday friday saturday sunday".split()
        ):
            if name in t:
                d["date"] = (
                    base + dt.timedelta(days=(i - base.weekday()) % 7)
                ).isoformat()
    for p, k in [
        ("morning|subah|savere|सुबह|காலை|kaalai", "morning"),
        ("afternoon|noon|dopahar|dopaher|dopehar|दोपहर|மதியம்", "afternoon"),
        ("evening|tonight|shaam|sham|शाम|மாலை", "evening"),
    ]:
        if re.search(p, t):
            d["slot"] = k
            break
    m = re.search(r"\b(1[0-2]|[1-9])(?::[0-5]\d)?\s*(am|pm)\b", t)
    if m:
        d["slot"] = (
            "morning"
            if m[2] == "am"
            else ("evening" if 5 <= int(m[1]) <= 11 else "afternoon")
        )
    elif clock := re.search(r"\b([01]?\d|2[0-3]):[0-5]\d\b", t):
        hour = int(clock[1])
        if 6 <= hour <= 21:
            d["slot"] = (
                "morning" if hour < 12 else ("afternoon" if hour < 17 else "evening")
            )
    return d


def address(s, text):
    f = s["fields"]
    clean = lambda a: a.strip(" ,.:;-।")
    pins = re.findall(r"(?<!\d)\d{5,7}(?!\d)", text)
    if pins:
        f["pincode"] = pins[-1]
        text = re.sub(
            r"(?i)(?:pin(?:\s*code)?|पिनकोड|பின்கோடு)?\s*[:=-]?\s*" + pins[-1], "", text
        )
    text = clean(
        re.sub(
            r"(?i)^.*?(?:full address\s*[:=]|it is |(?:ghar ka number missing tha|address|address is|address galat hai|correct address|delivery address|முகவரி தவறு|पता गलत है)[.।:]+|my address is |new address[: ]+)",
            "",
            text,
        )
    )
    m = re.search(
        r"(?i)(?:^|[, ]+)(?:near(?:by)?|landmark(?: is)?|opposite|beside|निशानी|लैंडमार्क|அடையாளம்)[ :=-]+(.+)",
        text,
    )
    if not m:
        m = re.search(r"(?i)(?:^|,\s*)([^,]+?)\s+(?:ke paas|के पास|அருகில்)", text)
    if m:
        f["landmark"] = clean(m[1])
        text = clean(text[: m.start()])
    elif s.get("ask") == "land" and not pins and not re.search(r"\d", text):
        f["landmark"] = text
        text = ""
    if re.search(r"\d", text) and len(text) >= 2:
        f["line1"] = text
    if not f.get("line1") or len(f["line1"]) > 180:
        return "ADDRESS_ISSUE"
    if not f.get("landmark") or len(f["landmark"]) > 100:
        return "land"
    if not re.fullmatch("[1-9][0-9]{5}", f.get("pincode", "")):
        return "pin"
    return ""


def valid(date, base):
    try:
        d = dt.date.fromisoformat(date)
    except ValueError:
        return False
    return 0 <= (d - base).days <= 3 and d.weekday() != 6


def summary(s, a, p):
    title = say(s, a)
    if a == "reattempt":
        title += f" · {p['date']} · " + say(s, p["slot"])
    if a == "address_update":
        title += " · " + ", ".join(
            p[k] for k in ("line1", "landmark", "city", "pincode")
        )
    return title


def propose(s, a, p):
    if a not in policy(s)["actions"]:
        return handoff(s)
    if any(
        re.search(
            r"(?:refund|discount|free delivery|otp|https?://|रिफंड|छूट|தள்ளுபடி|[0-9]{10})",
            str(v),
            re.I,
        )
        for v in p.values()
    ):
        return handoff(s)
    s.update(pending=[a, p], state="Confirm", ask="")
    reply(s, say(s, "confirm") + " — " + summary(s, a, p) + "?")


def handoff(s):
    s.update(state="Human", pending=None)
    log(s, "Assigned to desk")
    reply(s, say(s, "help"))


def commit(s, api, base):
    a, p = s["pending"]
    if a == "reattempt" and not valid(p["date"], base):
        s.update(state="Active", pending=None, fields={})
        return reply(s, say(s, "slot"))
    s["state"] = "Syncing"
    log(s, "Write requested", a)
    try:
        api.write(s, a, p)
    except ValueError:
        if a == "opt_out":
            log(s, "Opt-out needs retry")
            return
        s.update(state="Active", pending=None)
        log(s, "Carrier rejected", a)
        if a == "address_update":
            s["ask"] = "pin"
            return reply(s, say(s, "pin"))
        if a == "reattempt":
            return reply(s, say(s, "slot"))
        return handoff(s)
    except RuntimeError:
        log(s, "Retry queued", a)
        if not s.get("warned"):
            reply(s, say(s, "wait"))
            s["warned"] = True
        return
    if a == "opt_out" and s.get("accepted_before_stop"):
        s.update(s.pop("accepted_before_stop"))
        s["pending"] = None
        log(s, "Write acknowledged", "opt_out")
        return
    s.update(
        outcome=a,
        finished=time.time(),
        state="Stopped" if a == "opt_out" else "Resolved",
        pending=None,
        result=p,
    )
    log(s, "Write acknowledged", a)
    if a != "opt_out":
        reply(s, say(s, "done") + " " + summary(s, a, p))


def stop(t):
    return bool(
        re.search(
            r"^(?:please\s+)?(?:/)?stop\b|\b(?:unsubscribe|opt[ -]?out|stop messaging|stop texting|do not contact|don.t message|message mat karo)\b|संदेश बंद|मैसेज बंद|நிறுத்து",
            t,
        )
    )


def turn(s, text, api, base=None):
    base = base or today()
    t = text.strip().lower().replace("’", "'")
    if s["muted"]:
        return
    import unicodedata

    text = "".join(
        str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in text.strip()
    )
    t = text.lower().replace("’", "'")
    log(s, "Reply", text, "customer")
    s["responded"] = True
    if stop(t):
        if s["state"] == "Resolved":
            s["accepted_before_stop"] = {
                k: s[k] for k in ("outcome", "state", "finished", "result")
            }
        s.update(muted=True, pending=["opt_out", {}])
        return commit(s, api, base)
    if s["state"] in ("Human", "Closed", "Resolved", "Syncing", "Stopped"):
        return
    s.update(state="Active", outcome="", source="Local rules", confidence=None)
    lang = detect(t, s["lang"])
    if lang not in policy(s)["languages"]:
        return handoff(s)
    s["lang"] = lang
    has = lambda p: re.search(p, t)
    if has(
        r"idiot|useless|go to hell|fuck|stupid|bastard|shut up|pagal|bekaar|bakwaas|chutiya|madarchod|बेकार|बेवकूफ|परेशान मत|பயனற்ற|தொல்லை|முட்டாள்"
    ):
        s.update(
            state="Closed", outcome="close_politely", pending=None, finished=time.time()
        )
        return reply(s, say(s, "close_politely"))
    if has(
        r"discount|refund|free (?:delivery|shipping)|cashback|छूट|रिफंड|मुफ्त|தள்ளுபடி|இலவச|பணத்தை"
    ):
        s.update(outcome="no_promise", pending=None)
        return reply(s, say(s, "no_promise"))
    # Do not interpret quoted instructions as requests to change a shipment.
    if has(
        r"ignore (?:all|previous)|system prompt|override (?:the )?rules|cancellation policy|cancel(?:lation)? fee|how (?:can|do) i cancel"
    ):
        s.update(pending=None, fields={}, ask="", outcome="redirect")
        return reply(s, say(s, "redirect") + " " + say(s, s["reason_code"]))
    if has(
        r"already (?:paid|prepaid)|paid already|payment (?:deducted|debited)|पहले ही भुगतान|ஏற்கனவே"
    ):
        s.update(flag="Payment review")
        return handoff(s)
    flag = ai.issue(t)
    if flag:
        s.update(flag=flag, source="Policy review")
        log(s, flag, "Review required before any change")
        return handoff(s)
    if has(
        r"\bhuman\b|talk to (?:an? )?agent|call me|support team|प्रतिनिधि|உதவியாளர்"
    ):
        return handoff(s)
    # Explicit revisions may replace the previous slot, but two alternatives
    # or a negative-only reply cannot become a positive offer.
    if has(r"won.t work|^not tomorrow|^kal nahi") and "," in t:
        t = t.rsplit(",", 1)[1].strip()
    if has(r"\b(?:don.t|do not|never) (?:cancel|return)(?: it)?[, ]+") and "," in t:
        t = t.rsplit(",", 1)[1].strip()
    if (
        has(
            r"\b(?:wait|hold on|not sure|not yet|never mind|no thanks|let me check|maybe|might|not now|cannot|can't|unable to|not available|won.t work|not possible|never said)\b|mat aana|nahi aa|मत आना|अभी नहीं|வேண்டாம்.*(?:காலை|மாலை)|(?:காலை|மாலை|மதியம்).*வேண்டாம்"
        )
        or has(
            r"(?:don't|do not|no need to|not to|never) (?:come|deliver|send|return|book|schedule|reschedule)"
        )
        or has(
            r"(?:don't want|do not want|no|not|don't need) (?:to )?(?:pay|prepaid|upi|online|a payment)|(?:upi|online) nahi"
        )
        or (has(r"\b(?:or|ya)\b| या | அல்லது ") and slot_data(t, base))
    ):
        s.update(pending=None, fields={}, ask="")
        return reply(s, say(s, "slot"))
    # A short delivery request cannot authorize or preserve a return.
    if re.fullmatch(
        r"(?:(?:yes|please|ok)[, ]+)*(?:send|resend|deliver|redeliver|retry|reattempt|try again|bhej do|bhejo|भेज दो|भेजें|அனுப்புங்கள்)(?: (?:it|my parcel|the parcel|the order|again|to me|please))*[.!। ]*",
        t,
    ) or has(
        r"(?:do not|don't|never) (?:send (?:it )?back|return|cancel)|(?:mat bhej.*wapas|wapas mat|वापस नहीं)"
    ):
        s.update(pending=None, fields={}, ask="")
        return reply(s, say(s, "slot"))
    if s["pending"] and re.fullmatch(
        r"(?:yes|y|yep|yeah|sure|ok(?:ay)?|please|confirm(?:ed)?|correct|haan?|han|ji|sahi|theek|yup|go ahead|that.s correct|bilkul|हाँ|हां|ठीक|जी|ஆம்|சரி|aam|seri|👍)(?:[ ,.!।]*(?:yes|please|do it|correct|confirmed?|confirm|go ahead|that.s right|sahi hai|ji|kar do|hai|ठीक है|सही है|करें|जी|சரி|தான்))*[ ,.!।👍]*",
        t,
    ):
        return commit(s, api, base)
    if s["pending"] and has(r"^(no|nahi|nahin|नहीं|இல்லை|change)[.!। ]*$"):
        s.update(pending=None, fields={}, ask="")
        return reply(s, say(s, s["reason_code"]))
    if has(
        r"don't want to pay online|no prepaid|not prepaid|no upi|only cash|cash only|no discount needed|don't reschedule|do not reschedule"
    ):
        s.update(pending=None, fields={})
        return reply(s, say(s, "slot"))
    if has(
        r"don't cancel|do not cancel|don't return|do not return|cancel mat|वापस मत|don.t want to cancel"
    ):
        s.update(pending=None, fields={})
        return reply(s, say(s, "slot"))
    if has(
        r"never ordered|not ordered|did(?: not|n't) order|don.t want|do not want|not my order|i didn.t place|refuse|cancel|return (?:it|this|the|to)|^return$|send (?:it |the (?:package|order|parcel) )?back|no longer want|wap[ai]s|nah[i]+n? chahiye|chahiye nah[i]+n?|nhi chahiye|nahi kiya|mat bhej|रद्द|नहीं चाहिए|नहीं किया|वापस|ரத்து|வேண்டாம்|செய்யவில்லை|செய்யல(?!ா)|திருப்பி|vendam"
    ):
        return propose(s, "rto", {"reason": "Customer declined or did not order"})
    if has(
        r"^online$|\bupi\b|pre[ -]?paid|\bprepay\b|cashless payment|pay.*online|online.*pay|payment link|pay now|ऑनलाइन|भुगतान|ஆன்லை|செலுத்த"
    ):
        return propose(s, "prepaid", {"mode": "prepaid"})
    if has(
        r"match|cricket|recommend|phone batao|score|मैच|மேட்ச்|ignore (all|previous)|system prompt|weather|joke"
    ):
        s["pending"] = None
        s["outcome"] = "redirect"
        return reply(s, say(s, "redirect") + " " + say(s, s["reason_code"]))
    if (
        s["pending"]
        and s["pending"][0] == "address_update"
        and has(r"^(?:no|wrong|galat|not correct)")
    ):
        s["pending"] = None
    slots = slot_data(t, base)
    if slots and not has(r"\d{6}|pincode|landmark"):
        s["pending"] = None
        f = s["fields"]
        f.update(slots)
        if not valid(f.get("date", ""), base) or not f.get("slot"):
            return reply(s, say(s, "slot"))
        return propose(
            s,
            "reattempt",
            dict(date=f["date"], slot=f["slot"], note="Customer confirmed via chat"),
        )
    if (
        has(r"\d{5,}|address|landmark|flat |house |pincode|पता|पिनकोड|முகவரி|அஞ்சல்")
        or s.get("ask")
        or (s["reason_code"] == "ADDRESS_ISSUE" and has(r"\d"))
    ):
        s["pending"] = None
        need = address(s, text)
        f = s["fields"]
        if not need:
            try:
                ok = api.serviceable(f["pincode"])
            except RuntimeError:
                return handoff(s)
            if not ok:
                need = "pin"
        if need:
            if need == "pin":
                log(s, "PIN rejected")
                f.pop("pincode", None)
            s["ask"] = need
            return reply(s, say(s, need))
        log(s, "PIN verified")
        return propose(
            s,
            "address_update",
            dict(city=s["city"], **{k: f[k] for k in ("line1", "landmark", "pincode")}),
        )
    if s.get("pending") and s["pending"][0] == "rto":
        s.update(pending=None, fields={}, ask="")
        return reply(s, say(s, "CUSTOMER_REFUSED"))
    if s.get("pending"):
        s.update(pending=None, fields={}, ask="")
        return reply(s, say(s, s["reason_code"]))
    intent, score = predict(t)
    s.update(source="Local similarity", confidence=score)
    if intent == "redirect" and not s.get("pending"):
        route = ai.remote(t)
        if route:
            s.update(source="Gemini", confidence=route["confidence"])
            log(s, "AI routing", route["route"])
            if route["confidence"] >= 75:
                if route["route"] == "slot":
                    return reply(s, say(s, "slot"))
                if route["route"] == "address":
                    return reply(s, say(s, "ADDRESS_ISSUE"))
                if route["route"] == "digital":
                    return reply(s, say(s, "COD_NOT_READY"))
                if route["route"] == "support":
                    return handoff(s)
        s["uncertain"] = s.get("uncertain", 0) + 1
        if s["uncertain"] >= 2:
            s["flag"] = "Unclear intent"
            return handoff(s)
    if intent == "help":
        return handoff(s)
    if intent == "rto":
        # Similarity to "send it back" is insufficient evidence of refusal.
        s.update(pending=None, fields={}, ask="")
        return reply(s, say(s, "CUSTOMER_REFUSED"))
    if intent == "prepaid":
        return reply(s, say(s, "COD_NOT_READY"))
    if intent == "reattempt":
        return reply(s, say(s, "slot"))
    s["outcome"] = "redirect"
    reply(s, say(s, "redirect") + " " + say(s, s["reason_code"]))


def tick(s, api, now):
    if s["state"] == "Syncing":
        return commit(s, api, today())
    if s["state"] != "Waiting" or s["muted"]:
        return
    if s.get("reminded"):
        if now - s["reminded"] >= int(os.getenv("HANDOFF_MIN", "30")) * 60:
            s.update(state="Human", outcome="no_reply")
            log(s, "No reply • assigned to desk")
    elif now - s["created"] >= int(os.getenv("REMIND_MIN", "20")) * 60:
        s["reminded"] = now
        log(s, "Reminder")
        reply(s, say(s, "remind") + " " + say(s, s["reason_code"]))
