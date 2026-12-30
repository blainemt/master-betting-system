#!/usr/bin/env python3
"""GB200-005 (E_live_state, NBA) rebuild: states from live_states_preholdout.jsonl + capture 12-28/29,
8 candidate rules (R1,R2,R3,R4,R5,R7,R10,R12), discovery/holdout game-entry stats, Wilson95 lower,
min-date hit, 3-fold (date-tercile) stability, and real-leg date-join prices.
Research only; writes nothing.
"""
import json, math, datetime, collections
import numpy as np, pandas as pd
from zoneinfo import ZoneInfo

BASE = "/workspace/master-betting"
ET = ZoneInfo("America/New_York")

def et_date(su):
    return datetime.datetime.fromisoformat(su.replace("Z", "+00:00")).astimezone(ET).date().isoformat()

def load_jsonl(path):
    out = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out

def build_states(paths):
    rows = []
    for p in paths:
        for o in load_jsonl(p):
            if o.get("league") == "nba":
                rows.append(o)
    ev = collections.defaultdict(list)
    for r in rows:
        ev[r["event_id"]].append(r)
    fin = {}
    for e, rs in ev.items():
        f = [r for r in rs if r.get("is_final")]
        if f:
            fin[e] = f[-1]["margin_home"]
    states = []
    meta = {}
    for e, rs in ev.items():
        if e not in fin:
            continue
        fm = fin[e]
        dates_e = {et_date(r["start_utc"]) for r in rs if r.get("start_utc")}
        if not dates_e:
            continue
        meta[e] = sorted(dates_e)[0]
        for r in sorted(rs, key=lambda x: x["fetched_at"]):
            if r.get("is_final") or r.get("status") != "in":
                continue
            m = r.get("margin_home")
            if m is None or m == 0:
                continue
            per = int(r["period"]); sec = float(r["sec_remaining"])
            tsr = (4 - per) * 720.0 + sec if per <= 4 else sec
            states.append(dict(event_id=e, ts=pd.Timestamp(r["fetched_at"], tz="UTC"),
                                period=per, tsr=tsr, margin=abs(float(m)),
                                leader_won=int((m > 0) == (fm > 0)) if fm != 0 else None))
    S = pd.DataFrame(states).sort_values(["event_id", "ts"]).reset_index(drop=True)
    S["slate_date"] = S.event_id.map(lambda e: meta[e])
    S["is_holdout"] = S.slate_date >= "2026-12-28"
    return S

def wilson_lo(k, n, z=1.96):
    if n == 0:
        return float("nan")
    p = k / n
    den = 1 + z*z/n
    c = p + z*z/(2*n)
    m = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))
    return max(0.0, (c - m) / den)

S = build_states([BASE + "/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl",
                   BASE + "/research/live_game/capture/2026-12-28.jsonl",
                   BASE + "/research/live_game/capture/2026-12-29.jsonl"])

def rule_mask(df, M, T, period_cond):
    m = (df.margin >= M) & (df.tsr <= T)
    if period_cond == "eq4":
        m = m & (df.period == 4)
    elif period_cond == "ge3":
        m = m & (df.period >= 3)
    return m

def first_entries(mask):
    sub = S[mask]
    out = []
    for e, g in sub.groupby("event_id", sort=False):
        out.append(g.sort_values("ts").iloc[0])
    if not out:
        return None
    return pd.DataFrame(out)

RULES = {
    "R1": (10, 300, "eq4"), "R2": (8, 300, "eq4"), "R3": (12, 300, "eq4"),
    "R4": (15, 360, "eq4"), "R5": (10, 180, "eq4"), "R7": (20, 600, "ge3"),
    "R10": (5, 120, "eq4"), "R12": (10, 480, "ge3"),
}

real = pd.read_parquet(BASE + "/research/gb200_zero_miss/inputs/real_distinct_legs.parquet")
nba_real = real[real.sport == "nba"]

alld = sorted(S.loc[~S.is_holdout, "slate_date"].unique())
n1 = max(1, int(math.ceil(len(alld)/3)))
n2 = max(1, int(math.ceil(len(alld)/3)))
FSETS = [set(alld[:n1]), set(alld[n1:n1+n2]), set(alld[n1+n2:])]

for name, (M, T, pc) in RULES.items():
    ent = first_entries(rule_mask(S, M, T, pc))
    holdmap = S.groupby("event_id")["is_holdout"].first()
    ent["hold"] = ent.event_id.map(holdmap)
    d = ent[ent.hold == False]
    h = ent[ent.hold == True]
    nd, hd = len(d), int(d.leader_won.sum())
    nh, hh = len(h), int(h.leader_won.sum())
    g = d.groupby("slate_date").agg(n=("leader_won", "size"), hits=("leader_won", "sum"))
    g["hit"] = g.hits / g.n
    fl = {}
    for lab, fset in zip(["F1", "F2", "F3"], FSETS):
        sub = g[g.index.isin(fset)]
        fl[lab] = round(float(sub.hit.mean()), 4) if len(sub) else None
    min_fold = min(v for v in fl.values() if v is not None)
    legs_d = nba_real[nba_real.placed_date.isin(set(d.slate_date))]
    pdisc = round(float(legs_d.price.mean()), 4) if len(legs_d) else None
    legs_h = nba_real[nba_real.is_holdout == 1]
    phold = round(float(legs_h.price.mean()), 4) if len(legs_h) else None
    print(json.dumps({
        "rule": name, "M": M, "T": T, "period_cond": pc,
        "disc_n": nd, "disc_hits": hd, "disc_hit": round(hd/nd, 4) if nd else None,
        "disc_wilson_lo": round(wilson_lo(hd, nd), 4) if nd else None,
        "min_date_hit": round(float(g.hit.min()), 4) if len(g) else None,
        "folds": fl, "min_fold": min_fold,
        "hold_n": nh, "hold_hits": hh, "hold_rate": round(hh/nh, 4) if nh else None,
        "disc_price": pdisc, "hold_price": phold,
    }))
