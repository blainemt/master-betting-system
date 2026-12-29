"""CLA-107: legs per game on the Dec 26 in-game protected receipts (read-only)."""
import collections
import glob
import json
import os

ROOT = "/workspace/master-betting/data/real_bets"


def find_legs(obj):
    if isinstance(obj, list):
        if obj and all(isinstance(x, dict) for x in obj) and any(
            ("ticker" in x or "market_ticker" in x) for x in obj
        ):
            return obj
        for x in obj:
            r = find_legs(x)
            if r:
                return r
    elif isinstance(obj, dict):
        for k in ("legs", "ticket"):
            if k in obj:
                r = find_legs(obj[k])
                if r:
                    return r
        for v in obj.values():
            if isinstance(v, (list, dict)):
                r = find_legs(v)
                if r:
                    return r
    return None


def game_of(leg):
    g = leg.get("game_key")
    if g:
        return str(g)
    t = leg.get("ticker") or leg.get("market_ticker") or ""
    parts = t.split("-")
    return parts[1] if len(parts) > 1 else t


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "2026-12-26_D26LIVE_PROT_*.json"))) + sorted(
        glob.glob(os.path.join(ROOT, "2026-12-26_D26LATE_PROT_*.json"))
    )
    for f in files:
        with open(f) as fh:
            d = json.load(fh)
        legs = find_legs(d) or []
        c = collections.Counter(game_of(x) for x in legs)
        prot = sum(1 for x in legs if "PROT" in (x.get("ticker") or x.get("market_ticker") or ""))
        print(os.path.basename(f), "legs", len(legs), "prot_legs", prot, "games", len(c), "ts", d.get("ts_pt") or d.get("ts"))
        print("   ", c.most_common(12))


if __name__ == "__main__":
    main()
