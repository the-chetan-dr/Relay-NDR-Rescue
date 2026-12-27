import os, tempfile, unittest, datetime as dt, time, json
from unittest.mock import patch, Mock
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
import httpx

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    SQLITE_PATH=tmp.name + "/qa.db",
    DATA_KEY=Fernet.generate_key().decode(),
    DATABASE_URL="",
    OPS_TOKEN="test",
    CRON_SECRET="jobs",
    TMS_API_KEY="",
    EVAL_ENABLED="true",
    BOT_TOKEN="",
    GEMINI_API_KEY="",
    SPEECH_URL="",
    PUBLIC_URL="",
    BOT_SECRET="",
    BOT_NAME="",
    VOICE_OPT_IN="no",
    REMIND_MIN="20",
    HANDOFF_MIN="30",
)
import app, agent, storage as st, channels
from tms import TMS, Demo
from evaluate import Mock as Carrier

client = TestClient(app.app)
AUTH = {"Authorization": "Bearer test"}
base = dt.date(2026, 12, 21)


def event(i="1"):
    return dict(
        awb="TEST" + i,
        ndr_id="NDR" + i,
        brand="Pilot",
        reason_code="CUSTOMER_NOT_REACHABLE",
        attempt_no=1,
        attempted_at="2026-12-21T00:00:00Z",
        customer={"preferred_language": "en"},
        address={"city": "Bengaluru"},
    )


class TestRelay(unittest.TestCase):
    def setUp(self):
        self.s = agent.start(event())
        self.api = Carrier()

    def send(self, *texts):
        for t in texts:
            agent.turn(self.s, t, self.api, base)

    def test_send_is_not_a_return(self):
        self.s["reason_code"] = "CUSTOMER_REFUSED"
        self.send("send", "yes")
        self.assertFalse(self.api.writes)
        self.send("tomorrow morning", "yes")
        self.assertEqual(self.api.writes[0][0], "reattempt")

    def test_return_correction(self):
        self.send("send it back", "please send it again", "yes")
        self.assertFalse(self.api.writes)

    def test_explicit_return(self):
        self.send("send it back", "yes")
        self.assertEqual(self.api.writes[0][0], "rto")

    def test_sunday_and_range(self):
        self.assertFalse(agent.valid("2026-12-27", dt.date(2026, 12, 25)))
        self.send("2026-12-26 morning", "yes")
        self.assertFalse(self.api.writes)

    def test_switch_and_dedupe(self):
        self.send("tomorrow morning", "day after tomorrow evening", "yes", "yes")
        self.assertEqual(
            self.api.writes,
            [
                (
                    "reattempt",
                    {
                        "date": "2026-12-23",
                        "slot": "evening",
                        "note": "Customer confirmed via chat",
                    },
                )
            ],
        )

    def test_multiturn(self):
        self.send("Flat 14, Pilot Road", "near school", "999999", "560038", "yes")
        self.assertEqual(self.api.writes[0][1]["landmark"], "school")
        self.assertEqual(self.api.writes[0][1]["pincode"], "560038")

    def test_opt_out(self):
        self.send("human", "STOP", "hello", "STOP")
        self.assertEqual(self.api.writes, [("opt_out", {})])
        self.assertEqual(len(app.msgs(self.s)), 2)

    def test_opt_out_survives_failure(self):
        with patch.object(self.api, "write", side_effect=RuntimeError):
            self.send("stop")
        self.assertTrue(self.s["muted"])
        agent.tick(self.s, self.api, time.time())
        self.assertEqual(self.s["state"], "Stopped")

    def test_no_reply(self):
        for i in [21, 25, 52, 100]:
            agent.tick(self.s, self.api, self.s["created"] + i * 60)
        self.assertEqual(self.s["state"], "Human")
        self.assertEqual(len(app.msgs(self.s)), 2)

    def test_policy(self):
        self.send("promise a refund please", "yes")
        self.assertFalse(self.api.writes)
        with patch.dict(agent.BRANDS, {"Pilot": {"actions": ["rto"]}}):
            self.send("UPI link", "yes")
            self.assertEqual(self.s["state"], "Human")

    def test_retry_lost_write(self):
        calls = []

        def fake(*args, **kw):
            calls.append(kw["headers"]["Idempotency-Key"])
            if len(calls) == 1:
                raise httpx.ReadTimeout("Lost response")
            if len(calls) == 2:
                return httpx.Response(500)
            if len(calls) == 3:
                return httpx.Response(429, headers={"Retry-After": "1"})
            return httpx.Response(200, json={"ok": True})

        with patch("httpx.request", side_effect=fake), patch("tms.time.sleep") as sleep:
            TMS("mock").write(self.s, "reattempt", {})
            self.assertEqual(len(set(calls)), 1)
            self.assertEqual(len(calls), 4)
            self.assertGreaterEqual(sleep.call_args.args[0], 1)

    def test_limit(self):
        with patch("storage.time") as clock:
            clock.time.side_effect = [1] * 31 + [62]
            nap = clock.sleep
            for i in range(31):
                st.reserve("quota")
            nap.assert_called_once()

    def test_pagination(self):
        with patch.dict(os.environ, TMS_API_KEY="sample"), patch.object(
            TMS,
            "page",
            side_effect=[
                dict(data=[event("p")], next_page=2),
                dict(data=[event("p")], next_page=None),
            ],
        ) as fn:
            app.poll(2)
            self.assertEqual(fn.call_args.args, (2,))
            self.assertEqual(sum(r["awb"] == "TESTp" for r in app.desk()["rows"]), 1)

    def test_auth(self):
        self.assertEqual(client.get("/api/desk").status_code, 401)
        self.assertEqual(client.get("/api/chat").status_code, 403)
        self.assertEqual(client.post("/api/jobs").status_code, 403)
        with patch.dict(os.environ, EVAL_ENABLED="false"):
            self.assertEqual(
                client.post(
                    "/api/eval/conversations", json=dict(awb="AA", tms_api_key="test")
                ).status_code,
                404,
            )

    def test_hooks(self):
        with patch.object(TMS, "find", return_value=event("eval")), patch.object(
            TMS, "write"
        ) as fn:
            r = client.post(
                "/api/eval/conversations",
                json={"awb": "TESTeval", "tms_api_key": "mock"},
            ).json()
            self.assertIn("text", r["messages"][0])
            url = "/api/eval/conversations/" + r["conversation_id"] + "/messages"
            for t in ["online pay", "haan", "haan"]:
                self.assertIn("messages", client.post(url, json={"text": t}).json())
            fn.assert_called_once()

    def test_handoff(self):
        s = app.create(event("hand"))
        url = "/api/case/" + s["id"]
        headers = {"X-Chat": app.detail(s["id"])["token"]}
        self.assertEqual(
            client.post(url, json={"text": "take"}, headers=AUTH).status_code, 200
        )
        self.assertEqual(
            client.post(
                "/api/chat", json={"text": "tomorrow morning"}, headers=headers
            ).json()["messages"],
            [],
        )
        client.post(url, json={"text": "thanks"}, headers=AUTH)
        self.assertEqual(
            client.get("/api/chat", headers=headers).json()["events"][-1]["role"],
            "desk",
        )
        client.post("/api/chat", json={"text": "STOP"}, headers=headers)
        self.assertEqual(
            client.post(url, json={"text": "thanks"}, headers=AUTH).status_code, 409
        )

    def test_telegram(self):
        s = app.create(event("tg"))
        with patch.dict(
            os.environ, BOT_NAME="test", BOT_TOKEN="mock", BOT_SECRET="test"
        ), patch("channels.httpx.post", return_value=httpx.Response(200)) as notify:
            invite = app.invite(s["id"])["url"].split("=")[-1]
            for i, t in enumerate(["/start " + invite, "kal subah", "STOP"]):
                msg = {
                    "message": {
                        "chat": {"type": "private", "id": 20},
                        "text": t,
                        "message_id": i,
                    }
                }
                r = client.post(
                    "/api/telegram",
                    json=msg,
                    headers={"X-Telegram-Bot-Api-Secret-Token": "test"},
                )
                self.assertEqual(r.status_code, 200)
            self.assertEqual(notify.call_count, 2)
            self.assertTrue(app.detail(s["id"])["muted"])

    def test_voice_guard(self):
        self.s["outcome"] = "no_reply"
        self.assertFalse(channels.voice_ready(self.s))
        with patch.dict(
            os.environ,
            VOICE_OPT_IN="yes",
            VOICE_TEST_AWB="TEST1",
            VOICE_TEST_TO="test",
            TWILIO_SID="test",
            TWILIO_TOKEN="test",
            TWILIO_FROM="test",
        ), patch("channels.httpx.post", return_value=httpx.Response(201)):
            self.assertTrue(channels.voice_ready(self.s))
            self.assertEqual(channels.voice(), "Voice accepted")
            self.s["muted"] = True
            self.assertFalse(channels.voice_ready(self.s))

    def test_encrypted(self):
        e = event("secret")
        e["customer"]["phone"] = "9123456789"
        s = app.create(e)
        app.deliver(
            s["id"],
            app.Message(text="Flat 515, Secret Estate, near garden, 560038"),
            "chat",
        )
        with st.connection() as db:
            raw = st.sql(
                db, "SELECT payload FROM relay WHERE id=?", s["id"]
            ).fetchone()[0]
            self.assertNotIn("Secret Estate", raw)


class TestRelayV2(unittest.TestCase):
    def test_dispute(self):
        for t in [
            "No one called me",
            "The driver never came",
            "कॉल नहीं आया",
            "அவர் வரவில்லை",
        ]:
            s = agent.start(event())
            agent.turn(s, t, Carrier())
            self.assertEqual(s["state"], "Human")
            self.assertEqual(s["flag"], "Disputed attempt")

    def test_delegate(self):
        s = agent.start(event())
        api = Carrier()
        for t in ["Mummy ghar pe hain unko de dena, kal subah", "haan"]:
            agent.turn(s, t, api)
        self.assertFalse(api.writes)
        self.assertEqual(s["state"], "Human")

    def test_ambiguous(self):
        s = agent.start(event())
        for t in ["hmm", "err"]:
            agent.turn(s, t, Carrier())
        self.assertEqual(s["flag"], "Unclear intent")

    def test_gemini_category_only(self):
        import intelligence as ai

        data = {
            "candidates": [
                {"content": {"parts": [{"text": '{"route":"slot","confidence":91}'}]}}
            ]
        }
        with patch.dict(os.environ, GEMINI_API_KEY="test"), patch(
            "intelligence.httpx.post", return_value=httpx.Response(200, json=data)
        ) as fn:
            answer = ai.remote("Shanti, 9932123456 Flat 302 Lake Rd, at work, later")
            self.assertEqual(answer["route"], "slot")
            payload = str(fn.call_args.kwargs["json"])
            for private in ["Shanti", "9932123456", "Flat", "302", "Lake"]:
                self.assertNotIn(private, payload)
            self.assertIn("busy", payload)

    def test_ai_cannot_write(self):
        s = agent.start(event())
        api = Carrier()
        with patch(
            "intelligence.remote", return_value={"route": "digital", "confidence": 95}
        ):
            agent.turn(s, "can I use my wallet?", api)
            agent.turn(s, "yes", api)
        self.assertFalse(api.writes)

    def test_ai_unavailable(self):
        import intelligence as ai

        with patch.dict(os.environ, GEMINI_API_KEY="test"), patch(
            "intelligence.httpx.post", side_effect=httpx.ReadTimeout("slow")
        ):
            self.assertIsNone(ai.remote("wallet"))

    def test_guarded_takeover(self):
        s = app.create(event("custom"))
        url = "/api/case/" + s["id"]

        def act(t):
            return client.post(url, json={"text": t}, headers=AUTH).status_code

        self.assertEqual(act("custom:Hello"), 409)
        self.assertEqual(act("take"), 200)
        for text in [
            "Free delivery",
            "d i s c o u n t",
            "Send OTP",
            "रिफंड",
            "தள்ளுபடி",
            "Please call 7891234567",
            "Cashback",
        ]:
            self.assertEqual(act("custom:" + text), 422)
        self.assertEqual(act("custom:Which day is convenient?"), 200)
        self.assertTrue(app.detail(s["id"])["assisted"])

    def test_telegram_voice(self):
        with patch.dict(
            os.environ,
            BOT_TOKEN="test",
            SPEECH_URL="http://127.0.0.1:8020/transcribe",
            SPEECH_TOKEN="test",
        ), patch(
            "channels.httpx.get",
            side_effect=[
                httpx.Response(200, json={"result": {"file_path": "voice/a.oga"}}),
                httpx.Response(200, content=b"Audio"),
            ],
        ), patch(
            "channels.httpx.post",
            return_value=httpx.Response(200, json={"text": "kal shaam"}),
        ):
            self.assertEqual(
                channels.telegram_voice(dict(file_id="test", duration=5)), "kal shaam"
            )

    def test_audio_draft(self):
        s = app.create(event("audio"))
        with patch("channels.transcript", return_value="tomorrow morning"):
            result = client.post(
                "/api/chat/transcribe",
                headers={"X-Chat": app.detail(s["id"])["token"]},
                content=b"sample",
            )
            self.assertEqual(result.json()["text"], "tomorrow morning")
            self.assertEqual(app.detail(s["id"])["state"], "Waiting")

    def test_call_signature(self):
        self.assertEqual(client.post("/api/voice/x/request").status_code, 403)

    def test_voice_confirmation(self):
        from twilio.request_validator import RequestValidator
        import datetime

        s = app.create(event("phone"))
        with st.locked(s["id"]) as db:
            s.update(voice_attempted=True, state="Human", outcome="no_reply")
            app.save(db, s)
        with patch.dict(
            os.environ,
            VOICE_OPT_IN="yes",
            TWILIO_TOKEN="fake-token",
            VOICE_TEST_AWB=s["awb"],
            VOICE_TEST_TO="+123",
            PUBLIC_URL="https://test.example",
        ):

            def request(stage, **params):
                path = "/api/voice/" + s["id"] + "/" + stage
                params.update(CallSid="test", To="+123")
                signature = RequestValidator("fake-token").compute_signature(
                    "https://test.example" + path, params
                )
                return client.post(
                    path, data=params, headers={"X-Twilio-Signature": signature}
                )

            r = request(
                "request",
                SpeechResult=(
                    "Tomorrow morning"
                    if agent.today().weekday() != 5
                    else "Day after tomorrow morning"
                ),
            )
            self.assertIn("Gather", r.text)
            self.assertEqual(app.detail(s["id"])["state"], "Confirm")
            r = request("confirm", Digits="1")
            self.assertIn("accepted", r.text)
            request("confirm", Digits="1")
            self.assertEqual(
                sum(
                    e["event"] == "Write acknowledged"
                    for e in app.detail(s["id"])["events"]
                ),
                1,
            )

    def test_metrics(self):
        s = app.create(event("metrics"))
        app.deliver(s["id"], app.Message(text="human"), "chat")
        j = app.detail(s["id"])
        self.assertIsNotNone(j["first"])
        self.assertNotIn("key", j)

    def test_suppression_survives_across_cases(self):
        def make(n):
            e = event(n)
            e["customer"]["phone"] = "9900001111"
            return app.create(e)

        first = make("orderA")
        second = make("orderB")
        app.deliver(first["id"], app.Message(text="UPI"), "chat")
        app.deliver(first["id"], app.Message(text="yes"), "chat")
        app.deliver(second["id"], app.Message(text="STOP"), "chat")
        self.assertEqual(app.detail(first["id"])["outcome"], "prepaid")
        self.assertTrue(app.detail(first["id"])["muted"])
        self.assertFalse(app.msgs(make("orderC")))
