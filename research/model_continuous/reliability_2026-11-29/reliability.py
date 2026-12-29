#!/usr/bin/env python3
"""Reliability of recorded model_p vs hits on CURRENT-4 held-out unique ticker+side rows.
Does not open any settlement source except the already-scored round results*.json cohorts.
Does not change R_prod or production.
"""
import json, math, re
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict, Counter

base = Path("/workspace/master-betting/research/model_continuous")
T0 = datetime(2026, 11, 29, 8, 25, 44, tzinfo=timezone.utc)

def parse(s):
    if not s:
        return None
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))

def y_of(r):
    if r.get("result") in (0, 1, 0.0, 1.0):
        return int(r["result"])
    mr = str(r.get("market_result", "")).lower()
    side = str(r.get("side", "")).lower()
    if mr in ("yes", "no") and side in ("yes", "no"):
        return 1 if mr == side else 0
    return None

def sport_of(r):
    tk = str(r.get("ticker") or "")
    if "NHL" in tk:
        return "NHL"
    if "NBA" in tk:
        return "NBA"
    if "NFL" in tk:
        return "NFL"
    if "CFB" in tk or "NCAAF" in tk:
        return "CFB"
    if "CBB" in tk or "NCAAM" in tk or "NCAAB" in tk:
        return "CBB"
    return "OTH"

def mkt_of(r):
    fam = str(r.get("market_family") or r.get("market_type") or "").lower()
    tk = str(r.get("ticker") or "")
    if fam and fam not in ("none", "null"):
        return fam
    # Kalshi ticker guesses, labeled as ticker-inferred
    u = tk.upper()
    if "3PT" in u or "THREES" in u or "3PM" in u:
        return "ticker:threes"
    if "REB" in u:
        return "ticker:reb"
    if "AST" in u:
        return "ticker:ast"
    if "PTS" in u:
        return "ticker:pts"
    if "SPREAD" in u or "-SP" in u:
        return "ticker:spread"
    if "TOTAL" in u or "-TOTAL" in u:
        return "ticker:total"
    if "GAME" in u or "ML" in u or "WINNER" in u:
        return "ticker:game"
    return "unknown"

seen = {}
fail = Counter()
rows = []
per_round = Counter()
for i in range(48, 130):
    d = base / f"round_{i}"
    if not d.is_dir():
        continue
    for p in sorted(d.glob("results*.json")):
        try:
            data = json.loads(p.read_text())
        except Exception as e:
            print("bad json", p, e)
            continue
        coh = data.get("cohort")
        if not isinstance(coh, list):
            continue
        for r in coh:
            key = (r.get("ticker"), r.get("side"))
            start = parse(r.get("start_utc") or r.get("scheduled_start"))
            pobs = parse(r.get("model_p_observed_at"))
            aobs = parse(r.get("ask_observed_at"))
            sett = parse(r.get("settlement_ts") or r.get("settlement_utc"))
            y = y_of(r)
            bad = []
            if not start or not (start > T0):
                bad.append("start")
            if not pobs or not start or not (pobs >= T0 and pobs < start):
                bad.append("pobs")
            if not aobs or not start or not (aobs >= T0 and aobs < start):
                bad.append("aobs")
            if not sett or not (sett > T0):
                bad.append("sett")
            if y is None:
                bad.append("y")
            if "model_p" not in r or r["model_p"] is None:
                bad.append("p")
            if bad:
                fail[(i, tuple(bad))] += 1
                continue
            if key in seen:
                fail[(i, ("dup",))] += 1
                continue
            seen[key] = i
            r = dict(r)
            r["_round"] = i
            r["_sport"] = sport_of(r)
            r["_mkt"] = mkt_of(r)
            r["_y"] = y
            r["_p"] = float(r["model_p"])
            r["_ask"] = float(r["ask"])
            r["_rp"] = float(r.get("r_prod", r["model_p"]))
            rows.append(r)
            per_round[i] += 1

print("unique_ok", len(rows))
print("fail_kinds", sum(fail.values()), "sample", list(fail.items())[:8])
print("rounds_with_rows", dict(sorted(per_round.items())))
print("sports", Counter(r["_sport"] for r in rows))
print("mkts", Counter((r["_sport"], r["_mkt"]) for r in rows))
print("basis", Counter(r.get("model_p_observation_basis") for r in rows))
print("games", len({r.get("event_id") or r.get("game") for r in rows}))

def bucket(p):
    if p < 0.50:
        return "lt50"
    if p < 0.60:
        return "50-60"
    if p < 0.70:
        return "60-70"
    if p < 0.80:
        return "70-80"
    if p < 0.90:
        return "80-90"
    if p < 0.95:
        return "90-95"
    return "95+"

def wilson(k, n, z=1.96):
    if n == 0:
        return None, None
    ph = k / n
    den = 1 + z * z / n
    c = ph + z * z / (2 * n)
    m = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return (c - m) / den, (c + m) / den

def summarize(rs, label):
    if not rs:
        print(f"{label}: n=0")
        return
    n = len(rs)
    ys = [r["_y"] for r in rs]
    ps = [r["_p"] for r in rs]
    asks = [r["_ask"] for r in rs]
    games = len({r.get("event_id") or r.get("game") for r in rs})
    print(f"\n{label}: n={n} games={games} hits={sum(ys)} hit_rate={sum(ys)/n:.4f} mean_p={sum(ps)/n:.4f} mean_ask={sum(asks)/n:.4f}")
    by = defaultdict(list)
    for r in rs:
        by[bucket(r["_p"])].append(r)
    order = ["lt50", "50-60", "60-70", "70-80", "80-90", "90-95", "95+"]
    print("  bucket | n | games | mean_p | hit | wilson95 | mean_ask | hit-p pp | hit-ask pp")
    for b in order:
        grp = by.get(b) or []
        if not grp:
            continue
        nn = len(grp)
        k = sum(r["_y"] for r in grp)
        mp = sum(r["_p"] for r in grp) / nn
        ma = sum(r["_ask"] for r in grp) / nn
        lo, hi = wilson(k, nn)
        gg = len({r.get("event_id") or r.get("game") for r in grp})
        hr = k / nn
        print(f"  {b:7} | {nn:5} | {gg:3} | {mp:.4f} | {hr:.4f} | [{lo:.4f},{hi:.4f}] | {ma:.4f} | {(hr-mp)*100:+.1f} | {(hr-ma)*100:+.1f}")

# implied shrink of p toward 0.5 that would match hit rate in 80-90, if n allows
# p' = 0.5 + a*(p-0.5); a = (hit-0.5)/(mean_p-0.5)

summarize(rows, "ALL held-out unique")
for sp in ["NBA", "NFL", "NHL", "CBB", "CFB"]:
    summarize([r for r in rows if r["_sport"] == sp], sp)
    mkts = sorted({r["_mkt"] for r in rows if r["_sport"] == sp})
    for m in mkts:
        summarize([r for r in rows if r["_sport"] == sp and r["_mkt"] == m], f"  {sp} {m}")

# 80-90 specifically and 90-95, 95+ by sport
print("\n=== suggested multiplicative shrink toward 0.5 on mean_p to match hit, DESCRIPTIVE only, not applied ===")
for sp in ["ALL", "NBA", "NFL", "NHL"]:
    rs = rows if sp == "ALL" else [r for r in rows if r["_sport"] == sp]
    for b in ["70-80", "80-90", "90-95", "95+"]:
        grp = [r for r in rs if bucket(r["_p"]) == b]
        if len(grp) < 10:
            print(f"  {sp} {b} n={len(grp)} skip")
            continue
        mp = sum(r["_p"] for r in grp) / len(grp)
        hr = sum(r["_y"] for r in grp) / len(grp)
        if abs(mp - 0.5) < 1e-6:
            a = None
        else:
            a = (hr - 0.5) / (mp - 0.5)
        print(f"  {sp} {b} n={len(grp)} mean_p={mp:.4f} hit={hr:.4f} a_toward_0.5={a:.3f} if a else a" if a is not None else f"  {sp} {b} n={len(grp)} mean_p={mp:.4f} hit={hr:.4f} a undef")

# opposite-side note
opp = 0
keys = {(r.get("ticker"), str(r.get("side")).lower()) for r in rows}
for r in rows:
    o = "no" if str(r.get("side")).lower() == "yes" else "yes"
    if (r.get("ticker"), o) in keys:
        opp += 1
print("\nrows whose opposite side is also in the set", opp, "approx pairs", opp // 2)

# YES-only vs as-recorded (both sides)
print("\nside counts", Counter(str(r.get("side")).lower() for r in rows))
