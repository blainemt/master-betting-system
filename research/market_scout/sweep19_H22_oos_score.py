#!/usr/bin/env python3
"""Sweep 19 H22 OOS scoring (Dec 9-22, 2026) per prereg_2026-12-09_sweep19_H22_drift_information.md.
Paper only, read-only inputs. Fetches market settlement results from Kalshi public API only.
"""
import collections
import csv
import json
import os
import random
import time
import urllib.parse
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
LEDGER = os.path.join(ROOT, "research", "line_movement", "clv", "clv_ledger.csv")
CACHE_PATH = os.path.join(OUT_DIR, "sweep19_H22_oos_settlements_2026-12-23.json")
RESULTS_PATH = os.path.join(OUT_DIR, "sweep19_H22_oos_results_2026-12-09_2026-12-22.json")

API_URL = "https://api.elections.kalshi.com/trade-api/v2/markets"


def fetch_markets_batch(tickers):
    out = {}
    batch_size = 50
    for i in range(0, len(tickers), batch_size):
        batch = tickers[i : i + batch_size]
        qs = urllib.parse.urlencode({"tickers": ",".join(batch), "limit": 1000})
        url = f"{API_URL}?{qs}"
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "kalshi-market-scout/1.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                for m in data.get("markets", []):
                    t = m.get("ticker")
                    if t:
                        out[t] = {
                            "status": m.get("status"),
                            "result": m.get("result"),
                        }
                break
            except Exception as e:
                if attempt == 2:
                    print(f"WARN batch {i}: {e}")
                time.sleep(1.0 * (attempt + 1))
        time.sleep(0.12)
    return out


def main():
    # 1. Load OOS eligible unique Kalshi legs (Dec 9-22, earliest pick kept)
    elig = {}
    dec22_statuses = collections.Counter()
    with open(LEDGER, newline="") as fh:
        for r in csv.DictReader(fh):
            if r["platform"] != "kalshi":
                continue
            sd = r["slate_date"]
            if sd == "2026-12-22":
                dec22_statuses[r["status"]] += 1
            if not ("2026-12-09" <= sd <= "2026-12-22"):
                continue
            if r["status"] != "closed":
                continue
            try:
                age = float(r["close_age_min"]) if r["close_age_min"] else 999.0
                a = float(r["pick_ask"])
                b = float(r["pick_bid"]) if r["pick_bid"] else None
                cm = float(r["close_prob"]) if r["close_prob"] else None
                d = float(r["clv_mid_pts"]) if r["clv_mid_pts"] else None
            except Exception:
                continue
            if age > 60.0 or b is None or cm is None or d is None or not (0.03 <= a <= 0.97):
                continue
            key = (r["event_key"], r["side"])
            if key not in elig or (r["pick_ts"] or "") < (elig[key]["pick_ts"] or ""):
                elig[key] = r

    print(f"Eligible OOS unique Kalshi legs: {len(elig)}")
    print(f"Dec 22 ledger statuses: {dict(dec22_statuses)}")

    # 2. Load or fetch settlements
    cache = {}
    if os.path.exists(CACHE_PATH):
        cache = json.load(open(CACHE_PATH))

    need = sorted({k[0] for k, r in elig.items() if r["result"] not in ("hit", "miss") and k[0] not in cache})
    print(f"Need API settlements for {len(need)} tickers (cached: {len(cache)})")
    if need:
        fetched = fetch_markets_batch(need)
        cache.update(fetched)
        with open(CACHE_PATH, "w") as fh:
            json.dump(cache, fh, indent=1, sort_keys=True)
        print(f"Fetched {len(fetched)} markets; cache now {len(cache)}")

    # 3. Build scored legs
    legs = []
    excl = collections.Counter()
    for (ticker, side), s in sorted(elig.items()):
        r = s["result"]
        if r not in ("hit", "miss"):
            if r == "void":
                excl["ledger_void"] += 1
                continue
            info = cache.get(ticker)
            if info is None:
                excl["not_found"] += 1
                continue
            mr = (info.get("result") or "").lower()
            if mr not in ("yes", "no"):
                excl["api_nonbinary:" + (mr or "blank")] += 1
                continue
            r = "hit" if mr == side else "miss"
            src = "api"
        else:
            src = "ledger"

        a = float(s["pick_ask"])
        b = float(s["pick_bid"])
        pm = (a + b) / 2.0
        cm = float(s["close_prob"])
        d = float(s["clv_mid_pts"])
        fee = 0.07 * a * (1.0 - a)
        y = 1.0 if r == "hit" else 0.0
        g = "A" if d <= -0.02 + 1e-9 else ("F" if d >= 0.02 - 1e-9 else "Z")
        ca = min(0.99, max(0.01, cm + (a - b) / 2.0))
        cfee = 0.07 * ca * (1.0 - ca)
        game = ticker.split("-")[1] if "-" in ticker else ticker
        sd = s["slate_date"]
        half = "early_dec09_12" if sd <= "2026-12-12" else "late_dec16_21"
        legs.append(
            dict(
                ticker=ticker,
                side=side,
                slate_date=sd,
                game=game,
                sport=s["sport"],
                market_type=s["market_type"],
                half=half,
                grp=g,
                y=y,
                ask=a,
                bid=b,
                spread=a - b,
                pm=pm,
                cm=cm,
                d=d,
                roi=(y - a - fee) / (a + fee),
                roi_close=(y - ca - cfee) / (ca + cfee),
                roi_wait_diff=((y - ca - cfee) / (ca + cfee)) - ((y - a - fee) / (a + fee)),
                bp=(pm - y) ** 2,
                bc=(cm - y) ** 2,
                src=src,
            )
        )

    print(f"Scored legs: {len(legs)}, excluded: {dict(excl)}")

    random.seed(19)

    def boot(L, stat, reps=2000):
        G = collections.defaultdict(list)
        for l in L:
            G[l["game"]].append(l)
        keys = list(G)
        if not keys:
            return None
        out = []
        for _ in range(reps):
            smp = [l for k in random.choices(keys, k=len(keys)) for l in G[k]]
            v = stat(smp)
            if v is not None:
                out.append(v)
        if not out:
            return None
        out.sort()
        return [round(out[int(0.025 * len(out))], 4), round(out[int(0.975 * len(out)) - 1], 4)]

    mean = lambda L, k: sum(l[k] for l in L) / len(L) if L else None

    def diffFA(L):
        F = [l for l in L if l["grp"] == "F"]
        A = [l for l in L if l["grp"] == "A"]
        return mean(F, "roi") - mean(A, "roi") if F and A else None

    def brier_diff(L):
        return mean(L, "bc") - mean(L, "bp") if L else None

    def wait_diff(L):
        return mean(L, "roi_wait_diff") if L else None

    def block(L):
        o = {
            "n": len(L),
            "games": len({l["game"] for l in L}),
            "slates": sorted({l["slate_date"] for l in L}),
            "mean_ask": round(mean(L, "ask"), 4) if L else None,
            "mean_spread": round(mean(L, "spread"), 4) if L else None,
            "mean_clv_mid": round(mean(L, "d"), 5) if L else None,
            "hit_rate": round(mean(L, "y"), 4) if L else None,
            "roi_pick": round(mean(L, "roi"), 4) if L else None,
        }
        for g in "AZF":
            G = [l for l in L if l["grp"] == g]
            o[g] = {
                "n": len(G),
                "hit": round(mean(G, "y"), 4) if G else None,
                "mean_ask": round(mean(G, "ask"), 4) if G else None,
                "mean_spread": round(mean(G, "spread"), 4) if G else None,
                "hit_minus_ask": round(mean(G, "y") - mean(G, "ask"), 4) if G else None,
                "roi": round(mean(G, "roi"), 4) if G else None,
                "roi_ci": boot(G, lambda x: mean(x, "roi"), 1000) if len(G) >= 15 else None,
            }
        v = diffFA(L)
        o["H22a_F_minus_A_roi"] = round(v, 4) if v is not None else None
        o["H22a_ci"] = boot(L, diffFA) if v is not None else None
        bd = brier_diff(L)
        o["H22b_brier_close_minus_pick"] = round(bd, 5) if bd is not None else None
        o["H22b_ci"] = boot(L, brier_diff) if bd is not None else None
        wd = wait_diff(L)
        o["H22c_wait_for_close_roi_diff"] = round(wd, 4) if wd is not None else None
        o["H22c_ci"] = boot(L, wait_diff) if wd is not None else None
        return o

    res = {
        "window": "2026-12-09..2026-12-22",
        "dec22_ledger_statuses": dict(dec22_statuses),
        "n_eligible": len(elig),
        "n_scored": len(legs),
        "excluded": dict(excl),
        "outcome_sources": dict(collections.Counter(l["src"] for l in legs)),
        "pooled": block(legs),
        "by_sport": {},
        "by_half": {},
        "by_side": {},
    }
    for sp in ("nba", "nhl", "ncaab", "nfl"):
        sub = [l for l in legs if l["sport"] == sp]
        if sub:
            res["by_sport"][sp] = block(sub)
    for hf in ("early_dec09_12", "late_dec16_21"):
        sub = [l for l in legs if l["half"] == hf]
        if sub:
            res["by_half"][hf] = block(sub)
    for sd in ("yes", "no"):
        sub = [l for l in legs if l["side"] == sd]
        if sub:
            res["by_side"][sd] = block(sub)

    with open(RESULTS_PATH, "w") as fh:
        json.dump(res, fh, indent=2)

    print("=== POOLED ===")
    print(json.dumps(res["pooled"], indent=2))
    print("=== BY SPORT ===")
    for sp, b in res["by_sport"].items():
        print(sp, "n=", b["n"], "games=", b["games"], "mean_clv_mid=", b["mean_clv_mid"],
              "H22a=", b["H22a_F_minus_A_roi"], b["H22a_ci"],
              "H22b=", b["H22b_brier_close_minus_pick"], b["H22b_ci"],
              "H22c=", b["H22c_wait_for_close_roi_diff"], b["H22c_ci"],
              "A:", b["A"], "F:", b["F"])
    print("=== BY HALF ===")
    for hf, b in res["by_half"].items():
        print(hf, "n=", b["n"], "games=", b["games"],
              "H22a=", b["H22a_F_minus_A_roi"], b["H22a_ci"],
              "H22b=", b["H22b_brier_close_minus_pick"], b["H22b_ci"],
              "H22c=", b["H22c_wait_for_close_roi_diff"], b["H22c_ci"])


if __name__ == "__main__":
    main()
