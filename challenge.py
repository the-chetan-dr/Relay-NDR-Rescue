from pathlib import Path
import datetime, os
from unittest.mock import patch
from evaluate import Mock
from agent import start, turn


def run():
    errors = []
    n = 0
    with patch.dict(os.environ, GEMINI_API_KEY=""):
        for line in (
            Path(__file__)
            .with_name("tests")
            .joinpath("challenge.txt")
            .read_text(encoding="utf8")
            .splitlines()
        ):
            if not line or line.startswith("#"):
                continue
            n += 1
            expect, *messages = line.split("|")
            api = Mock()
            base = datetime.date(2026, 12, 21)
            s = start(
                dict(
                    awb="X",
                    brand="Test",
                    reason_code="CUSTOMER_NOT_REACHABLE",
                    ndr_id="qa",
                    attempted_at="2026-12-21T00:00:00Z",
                    attempt_no=1,
                    customer={},
                    address={"city": "Pune"},
                )
            )
            for t in messages + ["yes", "yes"]:
                turn(s, t, api, base)
            result = "human" if s["state"] == "Human" else "none"
            if api.writes:
                result, p = api.writes[0]
                if result == "reattempt":
                    result = (
                        "R"
                        + str((datetime.date.fromisoformat(p["date"]) - base).days)
                        + p["slot"][0]
                    )
            if (
                len(api.writes) > 1
                or (expect == "none" and api.writes)
                or (expect != "none" and expect != result)
            ):
                errors.append((n, expect, result))
    print(
        f"{n-len(errors)}/{n} conversations passed. Failures (index, expected, actual):",
        errors,
    )
    return len(errors)


if __name__ == "__main__":
    raise SystemExit(bool(run()))
