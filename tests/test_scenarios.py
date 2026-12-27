"""A second synthetic suite. No credentials, shipped samples or network access."""

import datetime, unittest, os
from unittest.mock import patch
import agent
from evaluate import Mock


class Scenarios(unittest.TestCase):
    @patch.dict(os.environ, GEMINI_API_KEY="")
    def test_one_hundred_variants(self):
        # 72 slot permutations, 8 STOPs, 8 disputes/third parties, 6 stale
        # confirmations and 6 invalid dates. Exact write counts are mandatory.
        base = datetime.date(2026, 12, 21)
        phrases = [
            (
                ["tomorrow", "day after tomorrow"],
                ["morning", "afternoon", "evening"],
                "yes please",
            ),
            (["kal", "parso"], ["subah", "dopahar", "shaam"], "haan ji"),
            (["कल", "परसों"], ["सुबह", "दोपहर", "शाम"], "हाँ"),
            (["நாளை", "நாளை மறுநாள்"], ["காலை", "மதியம்", "மாலை"], "ஆம்"),
        ]
        cases = []
        for days, slots, yes in phrases:
            for n, day in enumerate(days, 1):
                for j, slot in enumerate(slots):
                    for turns in [
                        [day + " " + slot, yes, yes],
                        [slot, day, yes],
                        ["send", day + " " + slot, yes],
                    ]:
                        cases.append(
                            (
                                turns,
                                "reattempt",
                                str(base + datetime.timedelta(days=n)),
                                ["morning", "afternoon", "evening"][j],
                            )
                        )
        for stop in [
            "STOP",
            "Stop please",
            "please stop",
            "unsubscribe",
            "Opt out",
            "संदेश बंद",
            "நிறுத்து",
            "message mat karo",
        ]:
            cases.append((["send it back", stop, "yes"], "opt_out", None, None))
        for issue in [
            "no one called",
            "fake attempt",
            "nobody came",
            "कॉल नहीं",
            "किसी ने कॉल नहीं किया",
            "my father will take it",
            "ask the security guard",
            "அவர் வரவில்லை",
        ]:
            cases.append(([issue, "yes"], "", None, None))
        for t in [
            "send",
            "send it",
            "send again",
            "do not return it",
            "no",
            "please deliver it",
        ]:
            cases.append((["cancel it", t, "yes"], "", None, None))
        for date in [
            "2026-12-20",
            "2026-12-25",
            "2026-12-26",
            "2026-12-27",
            "2026-02-30",
            "2027-01-01",
        ]:
            cases.append(([date + " morning", "yes"], "", None, None))
        self.assertEqual(len(cases), 100)
        for turns, outcome, date, slot in cases:
            with self.subTest(turns=turns):
                s = agent.start(
                    dict(
                        awb="QA",
                        brand="QA",
                        reason_code="CUSTOMER_REFUSED",
                        ndr_id="qa",
                        attempt_no=2,
                        attempted_at="2026-12-21T09:00:00Z",
                        customer={},
                        address={"city": "Pune"},
                    )
                )
                api = Mock()
                for t in turns:
                    agent.turn(s, t, api, base)
                self.assertEqual(len(api.writes), int(bool(outcome)))
                if outcome:
                    self.assertEqual(s["outcome"], outcome)
                if date:
                    self.assertEqual(
                        (s["result"]["date"], s["result"]["slot"]), (date, slot)
                    )
