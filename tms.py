import httpx, random, time, hashlib
import storage

ROOT = "https://d2fx6o52qv8n2b.cloudfront.net/v1/"
ROUTES = dict(
    reattempt="reattempt",
    address_update="address",
    rto="rto",
    prepaid="payment-mode",
    opt_out="opt-out",
)


class TMS:
    def __init__(self, key):
        self.key = key

    def request(self, path, payload=None, idem=None):
        headers = {"Authorization": "Bearer " + self.key}
        if idem:
            headers["Idempotency-Key"] = idem
        for n in range(5):
            storage.reserve(storage.digest(self.key))
            wait = 0
            try:
                r = httpx.request(
                    "GET" if payload is None else "POST",
                    ROOT + path,
                    json=payload,
                    headers=headers,
                    timeout=10,
                )
                if r.is_success:
                    try:
                        return r.json() if r.content else {}
                    except ValueError:
                        pass
                elif r.status_code == 429:
                    try:
                        wait = float(r.headers.get("Retry-After", "2"))
                    except ValueError:
                        wait = 60
                elif r.status_code in (400, 404, 422):
                    raise ValueError("Rejected")
                elif r.status_code not in (408, 409) and r.status_code < 500:
                    raise RuntimeError("TMS unavailable")
            except httpx.HTTPError:
                pass
            if n < 4:
                time.sleep(max(wait, 0.35 * 2**n) + random.random() * 0.25)
        raise RuntimeError("Retry later")

    def find(self, awb):
        result = self.request("ndr?awb=" + awb)
        for e in result["data"]:
            if e["awb"] == awb:
                shipment = self.request("shipments/" + awb)
                e["opted_out"] = shipment.get("opted_out", False)
                if not e["opted_out"] and shipment["status"] != "NDR":
                    raise ValueError("Closed")
                return e
        raise ValueError("Not found")

    def page(self, n):
        return self.request(f"ndr?status=open&page={n}&per_page=50")

    def serviceable(self, pin):
        try:
            return self.request("pincodes/" + pin).get("serviceable") is True
        except ValueError:
            return False

    def write(self, s, a, p):
        idem = hashlib.sha256(
            f"{s['ndr_id']}:{s['awb']}:{s['attempt_no']}:{a}".encode()
        ).hexdigest()
        self.request("shipments/" + s["awb"] + "/" + ROUTES[a], p, idem)


class Demo:
    def serviceable(self, pin):
        return pin[:3] in (
            "110",
            "560",
            "400",
            "600",
            "641",
            "411",
            "800",
            "226",
            "302",
            "500",
        )

    def write(self, s, a, p):
        pass
