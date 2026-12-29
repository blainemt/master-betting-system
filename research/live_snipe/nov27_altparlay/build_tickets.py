#!/usr/bin/env python3
"""Build T250 / T500 / T800 for Nov 27 from official eligible 75%+ legs only."""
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
INJ.update(inj_map("espn_injuries_nfl.json"))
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
        if not (p >= 0.75 and 0.75 <= ask <= 0.95 and ask <= p and (p - ask) < 0.08 and size >= 1):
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
U = unique_smart(cands, 0.75)
by = collections.defaultdict(list)
for c in U:
    by[c["game"]].append(c)
for g in by:
    by[g].sort(key=lambda c: (c["ask_now"], -c["p"], -c["gap"]))

print("unique", len(U), "games", len(by))
for g, rows in sorted(by.items(), key=lambda kv: kv[1][0]["tip_pt"]):
    print(f"  {rows[0]['tip_pt'][11:16]} {g:16} {len(rows)}")


def opposite_pick(rows, n, exclude, min_p=0.75, allow_caution=False):
    avail = []
    for c in rows:
        if key(c["player"]) in exclude:
            continue
        if c["p"] < min_p:
            continue
        if (not allow_caution) and key(c["player"]) in CAUTION:
            continue
        avail.append(c)
    avail.sort(key=lambda c: (c["ask_now"], -c["p"]))
    picked, used_team = [], set()
    def take(pred=lambda c: True):
        for c in avail:
            if c in picked or not pred(c):
                continue
            picked.append(c)
            used_team.add(c["team"])
            return True
        return False
    if avail:
        take()
    while len(picked) < n:
        if take(lambda c: c["team"] not in used_team):
            continue
        if not take():
            break
    return picked


def write_ticket(tag, legs):
    prod = math.prod(c["ask_now"] for c in legs) if legs else 1.0
    mj = math.prod(c["p"] for c in legs) if legs else 0
    posted = 1 / prod if prod else None
    cnt = collections.Counter(c["game"] for c in legs)
    print(f"\n{tag} n={len(legs)} posted={posted:.1f}x model_joint_indep={mj:.4%} payout_implied={prod:.4%} games={len(cnt)}")
    print("  per-game", dict(cnt))
    print("  sports", dict(collections.Counter(c["sport"] for c in legs)),
          "sides", dict(collections.Counter(c["side"] for c in legs)),
          "p>=80", sum(c["p"] >= 0.80 for c in legs),
          "p>=85", sum(c["p"] >= 0.85 for c in legs),
          "mean_p", sum(c["p"] for c in legs) / len(legs),
          "mean_ask", sum(c["ask_now"] for c in legs) / len(legs))
    for c in sorted(legs, key=lambda x: (x["tip_pt"], x["game"], x["leg"])):
        print(f"  {c['tip_pt'][11:16]} {c['game']:16} {c['leg'][:52]:52} {c['side']} ask={c['ask_now']:.2f} p={c['p']:.3f} gap={c['gap']:+.3f} {c['team']}")
    json.dump([dict(c) for c in legs], open(f"legs_{tag}.json", "w"), indent=1)
    return dict(
        tag=tag, n=len(legs), posted=posted, model_joint=mj, implied=prod,
        games=len(cnt), per_game=dict(cnt),
        sports=dict(collections.Counter(c["sport"] for c in legs)),
        sides=dict(collections.Counter(c["side"] for c in legs)),
        legs=[dict(leg=c["leg"], side=c["side"], game=c["game"], tip_pt=c["tip_pt"],
                   ticker=c["ticker"], ask=c["ask_now"], p=round(c["p"], 4),
                   gap=round(c["gap"], 4), sport=c["sport"], team=c.get("team")) for c in legs],
    )


games = sorted(by, key=lambda g: (by[g][0]["tip_pt"], g))

# T250: 80%+ where possible, 3/game on early/deep slates, 2 on thinner later games,
# plus Engram YES and Grimes YES. Target posted ~450-600x.
t250 = []
used250 = set()
# Always try to include the two official YES alts first
for c in U:
    if c["side"] == "yes":
        t250.append(c)
        used250.add(key(c["player"]))
for g in games:
    # leave 2 slots if a YES already occupies this game
    have = sum(1 for c in t250 if c["game"] == g)
    # deeper early NHL + DEN@PIT get 3; later thinner get 2 unless still below target
    cap = 3
    add = opposite_pick(by[g], cap - have, used250, min_p=0.80)
    for c in add:
        t250.append(c)
        used250.add(key(c["player"]))
# If posted still short of 400x, add 80%+ leftovers (3rd/4th) from games under cap 3
prod = math.prod(c["ask_now"] for c in t250)
if prod > 1 / 400:
    for g in games:
        have = sum(1 for c in t250 if c["game"] == g)
        if have >= 3:
            continue
        add = opposite_pick(by[g], 3 - have, used250, min_p=0.80)
        for c in add:
            t250.append(c)
            used250.add(key(c["player"]))
            prod = math.prod(x["ask_now"] for x in t250)
            if prod <= 1 / 400:
                break
        if prod <= 1 / 400:
            break
s250 = write_ticket("T250", t250)

# T500: rotate to mid-board 80%+ (skip the cheapest already on T250 when a replacement exists)
# 3 per game across all games, target posted ~900-1200x
t500 = []
used500 = set()
# Start with YES only if not already the sole cheap NBA/NFL diversifier we want elsewhere —
# Put Waddle/Coleman type NFL NOs and leave Engram to T250. Include Grimes on only one ticket if possible.
# For each game, pick from players not in T250 first; if fewer than 3, fill with T250 players from rank 2+.
t250_keys = {key(c["player"]) for c in t250}
for g in games:
    primary = opposite_pick(by[g], 3, t250_keys, min_p=0.80)
    if len(primary) < 3:
        # fill from full 80%+ including some T250 overlap
        more = opposite_pick(by[g], 3, {key(c["player"]) for c in primary}, min_p=0.80)
        # prefer non-overlap then overlap
        primary = primary + more
        # dedup
        seen = set()
        uniq = []
        for c in primary:
            k = key(c["player"])
            if k in seen:
                continue
            seen.add(k)
            uniq.append(c)
        primary = uniq[:3]
    for c in primary[:3]:
        t500.append(c)
        used500.add(key(c["player"]))
# If posted < 900x, add 4th legs on the deepest games (prefer non-overlap, opposite team)
prod = math.prod(c["ask_now"] for c in t500)
if prod > 1 / 900:
    deep = [g for g in games if len(by[g]) >= 8]
    for g in deep:
        have = sum(1 for c in t500 if c["game"] == g)
        if have >= 4:
            continue
        add = opposite_pick(by[g], 1, used500, min_p=0.80)
        for c in add:
            t500.append(c)
            used500.add(key(c["player"]))
            prod = math.prod(x["ask_now"] for x in t500)
            if prod <= 1 / 900:
                break
        if prod <= 1 / 900:
            break
s500 = write_ticket("T500", t500)

# T800: cheapest 3 per game at 75%+ (still skip caution stars unless needed), then
# 4th legs on deepest games to push posted toward ~1800x.
t800 = []
used800 = set()
# Diversify vs T250/T500: prefer players not on both already; still need cheap asks to hit 800x filled.
both = t250_keys & used500
for g in games:
    add = opposite_pick(by[g], 3, both, min_p=0.75, allow_caution=False)
    if len(add) < 3:
        add = opposite_pick(by[g], 3, used800, min_p=0.75, allow_caution=False)
    for c in add[:3]:
        t800.append(c)
        used800.add(key(c["player"]))
prod = math.prod(c["ask_now"] for c in t800)
if prod > 1 / 1800:
    deep = [g for g in games if len(by[g]) >= 7]
    for g in deep:
        add = opposite_pick(by[g], 1, used800, min_p=0.80, allow_caution=False)
        for c in add:
            t800.append(c)
            used800.add(key(c["player"]))
            prod = math.prod(x["ask_now"] for x in t800)
            if prod <= 1 / 1800:
                break
        if prod <= 1 / 1800:
            break
# last resort: 75%+ 4th legs including caution if still short of 1200x posted
if prod > 1 / 1200:
    for g in games:
        add = opposite_pick(by[g], 1, used800, min_p=0.75, allow_caution=True)
        for c in add:
            t800.append(c)
            used800.add(key(c["player"]))
            prod = math.prod(x["ask_now"] for x in t800)
            if prod <= 1 / 1200:
                break
        if prod <= 1 / 1200:
            break
s800 = write_ticket("T800", t800)

summaries = [s250, s500, s800]
# overlap report
def names(s):
    return {leg["leg"] for leg in s["legs"]}
print("\nOverlap legs T250∩T500", len(names(s250) & names(s500)),
      "T250∩T800", len(names(s250) & names(s800)),
      "T500∩T800", len(names(s500) & names(s800)))
json.dump(
    dict(
        built_at_pt=datetime.now(PT).isoformat(),
        tickets=summaries,
        note=(
            "Official YES pool was almost empty after tail_runtime book_strike (NBA overs "
            "mostly ask>model or ask>0.95). Tickets use official 75%+ NHL/NFL NO alts plus "
            "Engram 10+ rec YES and Grimes 1+ threes YES. 3 legs/game (4 on deepest slates "
            "for T800) required to approach 250-800x on a 13-game qualifying board. "
            "Kel'el Ware excluded (21 projected minutes). Caution 75-78% star unders "
            "(Tkachuk, Stutzle, Zibanejad, Crosby) kept off T250/T500."
        ),
    ),
    open("ticket_summary.json", "w"),
    indent=1,
)
print("\nWROTE", len(summaries), "tickets")
for s in summaries:
    print(s["tag"], "n", s["n"], "posted", round(s["posted"], 1), "games", s["games"],
          "joint", f"{s['model_joint']:.3%}")
