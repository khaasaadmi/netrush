"""Write static/site-info.json: the prices, courts, hours and arena details the home page shows.

The home page normally asks the server at the arena. If the laptop is offline (power cut, internet down, not set up
yet) it falls back to this file, which Netlify serves, so prices never disappear.

    python tools/snapshot.py                 # copy from the live site (the laptop must be online)
    python tools/snapshot.py --local         # build from this folder's settings (.env if present, else defaults)

Then commit and push static/site-info.json; Netlify publishes it within a minute.
Run it whenever prices, plans, academy batches, hours or the arena's phone / address change.
"""
import json
import os
import sys
import tempfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "static", "site-info.json")
LIVE = "https://netrush.in"

# Only what the public home page needs; nothing private.
CONFIG_KEYS = ("facility", "sports", "open_hour", "close_hour", "arena", "referral_reward", "reserve_hours",
               "refund_policy", "first_discount_pct", "online_pay", "players_per_court", "club_monthly", "enquiry_only")


def from_live():
    def get(path):
        req = urllib.request.Request(LIVE + path, headers={"User-Agent": "netrush-snapshot"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())
    return get("/api/pricing"), get("/api/config")


def from_local():
    os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "snapshot.db")   # fresh database, never the live one
    sys.path.insert(0, ROOT)
    import server
    from app import db
    db.init()
    return server.pricing(None), server.get_config(None)


def main():
    pricing, cfg = from_local() if "--local" in sys.argv else from_live()
    cfg = {k: cfg[k] for k in CONFIG_KEYS if k in cfg}
    cfg["otp"] = False          # the offline copy never offers the code-based discount
    if (cfg.get("arena") or {}).get("phone", "").endswith("90000 00000"):
        cfg.pop("arena")        # placeholder phone: keep the page's own text instead of publishing it
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"pricing": pricing, "config": cfg}, f, ensure_ascii=False, indent=1)
    print(f"wrote {OUT}: {len(pricing['plans'])} plan(s), {len(pricing['batches'])} batch(es), "
          f"courts {[(c['sport'], c['per_hour']) for c in pricing['courts']]}")


if __name__ == "__main__":
    main()
