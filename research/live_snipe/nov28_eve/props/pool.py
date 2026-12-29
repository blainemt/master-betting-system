#!/usr/bin/env python3
"""Build T250 / T500 / T800 for Nov 28 from official eligible 75%+ legs only."""
import json, math, sys, collections
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, "/workspace/master-betting")
from spec_helpers import dt, key, canon

PT = ZoneInfo("America/Los_Angeles")
NOW = datetime.now(timezone.utc)
MIN_PREGAME = 20
BAD = {
    "out", "doubtful", "questionable", "injured reserve", "ir", "suspended",
    "suspension", "day-to-day", "day to day", "gtd",
}

M = {m["ticker"]: m for m in json.load(open("markets_raw.json"))}
R = json.load(open("scored.json"))
nhl_rosters = {k: set(v) for k, v in json.load(open("nhl_rosters.json")).items()}


def inj_map(path):
    blob = json.load(open(path))
    data = blob.get("data") or blob
    mp = {}
    for t in data.get("injuries") or []:
        for i in t.get("injuries") or []:
            n = (i.get("athlete") or {}).get("displayName") or ""
            if n:
                mp[key(n)] = (i.get("status") or "").strip()
    return mp


INJ = {}
INJ.update(inj_map("espn_injuries_nba.json"))
INJ.update(inj_map("espn_injuries_nhl.json"))


def on_roster(r):
    pteam = r.get("team")
    if r["sport"] != "nhl":
        return pteam in (r["game"].replace(" @ ", " ").split())
    teams = {canon("nhl", t) for t in r["game"].replace(" @ ", " ").split()}
    clubs = nhl_rosters.get(key(r.get("player") or ""), set())
    if clubs:
        return bool(clubs & teams)
    return pteam in teams


def inj_ok(player, file_inj):
    st = (INJ.get(key(player)) or file_inj or "Not listed").strip().lower()
    if st in {"none"}:
        st = "not listed"
    return st not in BAD, st


def skip_no(series, line):
    if series in ("KXNBAREB", "KXNBAAST") and line <= 2.5:
        return True
    if series in ("KXNBA3PT", "KXNHLGOAL") and line <= 0.5:
        return True
    if series in ("KXNHLSOG", "KXNHLSHOTS") and line <= 1.5:
        return True
    if series == "KXNFLRECYDS" and line <= 29.5:
        return True
    if series == "KXNFLRSHYDS" and line <= 29.5:
        return True
    if series == "KXNFLREC" and line <= 2.5:
        return True
    if series == "KXNFLPASSYDS" and line <= 149.5:
        return True
    if series == "KXNHLPTS" and line <= 0.5:
        return True
    if series == "KXNBAPTS" and line <= 5.5:
        return True
    return False


# Borderline 75-78% star unders — allowed by the 75% rule but kept off T250/T500.
CAUTION = {key(n) for n in (
    "Matthew Tkachuk", "Tim Stutzle", "Mika Zibanejad", "Sidney Crosby",
)}

cands = []
for r in R:
    if not r.get("eligible") or r.get("status") != "active" or not r.get("player"):
        continue
    mins = (dt(r["start_utc"]) - NOW).total_seconds() / 60
    if mins < MIN_PREGAME:
        continue
    ok, st = inj_ok(r["player"], r.get("injury"))
    if not ok or not on_roster(r):
        continue
    p_yes = r.get("p")
    raw = r.get("raw_p")
    if p_yes is None or raw is None:
        continue
    mkt = M.get(r["ticker"])
    if not mkt:
        continue
    ya = float(mkt.get("yes_ask_dollars") or r.get("ask_now") or 0)
    yb = float(mkt.get("yes_bid_dollars") or r.get("bid_now") or 0)
    series = r["series"]
    line = float(r.get("line") or 0)

    def pack(side, p, ask, bid, size, leg):
        if not (p >= 0.70 and 0.70 <= ask <= 0.96 and ask <= p and (p - ask) < 0.08 and size >= 1):
            return
        cands.append(dict(
            ticker=r["ticker"], event=r["event"], series=series, sport=r["sport"],
            game=r["game"], start_utc=r["start_utc"], tip_pt=r["tip_pt"],
            leg=leg, line=r.get("line"), side=side, price=ask, ask_now=ask, bid_now=bid,
            kind="PROP", market=r.get("market"), player=r["player"], team=r.get("team"),
            raw_p=raw, p=p, gap=p - ask, ask_size=size,
            injury=st, p_method=r.get("p_method"), mins_to_start=mins,
        ))

    pack("yes", p_yes, ya, yb, float(mkt.get("yes_ask_size_fp") or r.get("ask_size") or 0), r["leg"])
    if yb > 0 and not skip_no(series, line):
        pack(
            "no", 1 - p_yes, round(1 - yb, 4), round(1 - ya, 4) if ya else 0,
            float(mkt.get("yes_bid_size_fp") or r.get("bid_size") or 0),
            "NOT: " + r["leg"],
        )

print("cands", len(cands))


def unique_smart(rows, pmin=0.75):
    best = {}
    for c in rows:
        if c["p"] < pmin:
            continue
        k = (c["sport"], key(c["player"]))
        soft = -float(c.get("line") or 0) if c["side"] == "no" else float(c.get("line") or 0)
        if k not in best:
            best[k] = c
            continue
        cur = best[k]
        cheaper = cur["ask_now"] - c["ask_now"]
        if cheaper >= 0.03:
            best[k] = c
        elif cheaper > -0.03:
            score = (soft, -c["p"], -c["gap"])
            cur_soft = -float(cur.get("line") or 0) if cur["side"] == "no" else float(cur.get("line") or 0)
            if score < (cur_soft, -cur["p"], -cur["gap"]):
                best[k] = c
    return list(best.values())


# One unique rung per player at 75%+; we'll filter 80%+ when picking
U = unique_smart(cands, 0.70)
by = collections.defaultdict(list)
for c in U:
    by[c["game"]].append(c)
for g in by:
    by[g].sort(key=lambda c: (c["ask_now"], -c["p"], -c["gap"]))

print("unique", len(U), "games", len(by))
for g, rows in sorted(by.items(), key=lambda kv: kv[1][0]["tip_pt"]):
    print(f"  {rows[0]['tip_pt'][11:16]} {g:16} {len(rows)}")



import json
used=set()
for t in ("A","E","C3","T2"):
    import glob
G=json.load(open("../../nov28_altparlay/placed.json"))
for t in ("A","E","C3","T2"):
    for l in G[t]["legs"]: used.add(l["ticker"])
json.dump(dict(U=U,used=sorted(used)),open("pool.json","w"),default=str)
from collections import Counter
print("used tickers",len(used))
print(Counter((c["sport"],c["series"],c["side"]) for c in U))
for p in (0.70,0.75,0.80):
    V=[c for c in U if c["p"]>=p and c["ticker"] not in used]
    print(p,len(V),"games",len({c["game"] for c in V}))
