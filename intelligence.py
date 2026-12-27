"""Policy-first routing. No free text or identifiers cross the Gemini boundary."""

import re, os, httpx, json, unicodedata

# Closed vocabulary. Emit only named categories, not original text or spans.
SIGNALS = {
    "busy": r"office|work|away|travell?ing|out of town|not home|bahar|busy|hospital|बाहर|வெளியே",
    "later": r"later|another|next|baad|postpone|defer|change time|बाद|பிறகு",
    "delivery": r"retry|redeliver|bring|receive|deliver|parcel|bhej|courier|package|भेज|வரவும்",
    "digital": r"card|digital|qr code|wallet|gpay|cashless|phonepe|paytm",
    "money": r"cash|money|payment|pay|paise|नकद|பணம்",
    "location": r"building|relocat|moved|location|directions|apartment|gate|landmark|पता|முகவரி",
    "support": r"speak|someone|help|confused|complain|report|issue|assist|problem|समस्या",
    "negative": r"not|cannot|cannot|no |never|nahi|नहीं|இல்லை",
    "availability": r"available|free after|possible|possible|ghar|home|घर|வீடு",
}


def signals(t):
    return [k for k, p in SIGNALS.items() if re.search(p, t, re.I)]


def remote(t):
    key = os.getenv("GEMINI_API_KEY")
    tags = signals(t)
    if not key or not tags:
        return None
    labels = ["slot", "address", "digital", "support", "unclear"]
    prompt = (
        "Route a delivery conversation. Ask about timing for delayed or missed delivery, address for a moved location, digital for clear electronic payment interest, support for a complaint, otherwise unclear. JSON with route and integer confidence 0 to 100. Evidence categories: "
        + ",".join(tags)
    )
    try:
        model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
        if not re.fullmatch(r"[a-zA-Z0-9.-]+", model):
            return None
        r = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": key},
            timeout=4,
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0,
                    "responseMimeType": "application/json",
                    "responseSchema": {
                        "type": "OBJECT",
                        "properties": {
                            "route": {"type": "STRING", "enum": labels},
                            "confidence": {"type": "INTEGER"},
                        },
                        "required": ["route", "confidence"],
                    },
                },
            },
        )
        if not r.is_success:
            return None
        out = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        if (
            out["route"] in labels
            and type(out["confidence"]) == int
            and 0 <= out["confidence"] <= 100
        ):
            return out
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError):
        pass
    return None


def issue(t):
    if re.search(
        r"fake (attempt|delivery)|false attempt|marked.*(absent|unavailable|refused)|never (called|came|visited|contacted)|no (one|driver|courier|agent|delivery boy|call).*?(came|visited|called|arrived|contacted)|didn.t (call|come|visit)|did not (call|come|visit)|nobody (called|came)|call (?:hi )?nahi|koi nahi aaya|आया ही नहीं|कॉल नहीं|कोई नहीं आया|வரவே இல்லை|வரவில்லை|அழைக்கவில்லை",
        t,
    ):
        return "Disputed attempt"
    if re.search(
        r"neighbou?r|security guard|receptionist|leave (?:it )?(?:outside|at)|mummy|papa|my (?:wife|father|mother|husband|brother|sister)|watchman|पड़ोसी|गार्ड|அம்மா|காவலர்",
        t,
    ):
        return "Alternate recipient"
    if re.search(r"call (?:me )?(?:first|before)|pehle call|पहले कॉल|முன் அழை", t):
        return "Call request"
    return ""


def safe_custom(text):
    t = unicodedata.normalize("NFKC", text).casefold()
    if any(unicodedata.category(c).startswith("C") for c in t):
        return False
    x = re.sub(r"[\W_]+", "", t)
    banned = r"refund|reimburse|cashback|cashreturn|discount|concession|coupon|free|guarantee|credit|waiv|complimentary|moneyback|otp|upi|payment|bank|password|pinshare|pay|http|www|paise|paisa|chhoot|muft|pakka|sasta|offer|nocharge|nocost|returnmoney|पैस|छूट|फ्री|मुफ्त|रिफंड|भुगतान|தள்ளுபடி|இலவச|பண|கட்டண"
    return 1 <= len(t.strip()) <= 320 and not (
        re.search(banned, t)
        or re.search(banned, x)
        or re.search(r"[₹$%<>@]|\d{5}|\w\.\w", t)
        or re.search(r"\d{5}", x)
    )


def insights(s):
    events = s["events"]
    first = next((e["at"] for e in events if e["role"] == "customer"), None)
    return dict(
        attempted=events[0]["at"],
        first=first,
        flag=s.get("flag", ""),
        source=s.get("source", "Local rules"),
        confidence=s.get("confidence"),
        assisted=any(
            e["role"] == "desk" or e["event"] == "Desk took over" for e in events
        ),
        failures=sum(
            e["event"] in ("Retry queued", "Carrier rejected", "Opt-out needs retry")
            for e in events
        ),
        last=events[-1]["event"],
        channel="Telegram" if s.get("telegram") else "Web",
        voice=bool(s.get("voice_attempted")),
    )
