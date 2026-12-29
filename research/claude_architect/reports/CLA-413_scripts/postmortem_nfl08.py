#!/usr/bin/env python3
"""CLA-413 NFL-08 (red-zone snap share) pre-bet lint and post-mortem writer.

SHADOW ONLY. Never feeds a live decision. Standard library only.
Port of the inline jq passes documented in README.md (E2 join, lint, C1/C1b
counterfactuals, C2 cells, C4 walk-forward, C5 failure modes).

NOT EXECUTED in the CLA-413 session (python3 was refused by the runner).
First run:  python3 postmortem_nfl08.py --selftest
Then:       python3 postmortem_nfl08.py --run   (writes *_py.jsonl beside this file; diff against jq outputs)

Never opens a database. Never reads outcomes for tickets with any leg dated >= HOLDOUT_START.
"""
import argparse
import json
import math
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.dirname(HERE)
HOLDOUT_START = "261227"  # YYMMDD; tickets with any leg on/after this are dropped
SCHEMA = "cla413.nfl08.postmortem.v1"
SCHEMA_TICKET = "cla413.nfl08.postmortem_ticket.v1"
MON = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
       "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}
KALSHI_CODE = {"JAX": "JAC", "LA": "LAR"}  # nflverse -> Kalshi

# Thresholds (frozen)
T1_RZ_PRIMARY = 0.6
L2_MIN_ASK = 0.96
L2_BAND_SLACK = 0.02
L3_MODEL_GAP = 0.05
WF_MIN_PRIOR = 20
WF_SHRINK = 20


def kc(team):
    return KALSHI_CODE.get(team, team)


def name_key(s):
    k = re.sub(r"[^a-z]", "", (s or "").lower())
    return re.sub(r"(jr|sr|iii|ii|iv)$", "", k)


def key_match(candidate_key, key):
    return bool(key) and candidate_key.startswith(key[:1]) and candidate_key.endswith(key[1:])


def ticker_yymmdd(ticker):
    parts = ticker.split("-")
    s = parts[1] if len(parts) > 1 else ""
    return s[0:2] + MON.get(s[2:5], "99") + s[5:7]


def parse_leg(ticker):
    """KXNFLTD-26DEC21NEKC-KCPMAHOMES15-1 -> dict; None if not a touchdown-family leg."""
    p = ticker.split("-")
    ser = p[0]
    if not re.match(r"^KXNFL(TD|PASSTDS)", ser) or len(p) < 4:
        return None
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})([A-Z]+)", p[1])
    pm = re.match(r"^([A-Z]+)(\d*)", p[2])
    if not m or not pm:
        return None
    fam = "ptd" if ser.startswith("KXNFLPASSTDS") else ("dst" if "DST-" in ticker else "td")
    return {"ser": ser, "date": "20%s-%s-%s" % (m.group(1), MON[m.group(2)], m.group(3)),
            "teams": m.group(4), "pc": pm.group(1), "num": pm.group(2), "rung": int(p[3]),
            "family": fam, "prot": ser.endswith("PROT")}


def find_game(sched, date, teams):
    for g in sched:
        if g["gameday"] == date and kc(g["away"]) + kc(g["home"]) == teams:
            return g
    return None


def join_features(leg, sched, snaps_by_team, tdpred_by_gt, rz_by_gt, team_by_gt):
    """E2 port. All inputs are strictly pre-game (week < target week) except the
    box count `ycnt`, which is kept only for the join check."""
    g = find_game(sched, leg["date"], leg["teams"])
    out = {"g": None, "w": None, "tm": None, "key": None, "pos": None, "snn": 0, "sn4": None,
           "sn1": None, "bp": None, "ycnt": None, "itt": None, "conc": None, "conc5": None,
           "rzest": None, "ash": None, "tt_p0": None}
    if g is None:
        return out
    cands = [t for t in (g["away"], g["home"]) if leg["pc"].startswith(kc(t))]
    if not cands:
        out.update(g=g["g"], w=g["w"])
        return out
    tm = max(cands, key=len)
    key = name_key(leg["pc"][len(kc(tm)):])
    sh = sorted([r for r in snaps_by_team.get(tm, []) if r["w"] < g["w"] and key_match(r["nk"], key)],
                key=lambda r: r["w"])[-4:]
    tp = next((r for r in tdpred_by_gt.get(g["g"] + "|" + tm, []) if key_match(name_key(r["sn"]), key)), None)
    rz = next((r["z"] for r in rz_by_gt.get(g["g"] + "|" + tm, []) if key_match(name_key(r["sn"]), key)), None)
    tt = team_by_gt.get(g["g"] + "|" + tm)
    out.update(g=g["g"], w=g["w"], tm=tm, key=key,
               pos=(tp or {}).get("pos") or (sh[-1].get("pos") if sh else None),
               snn=len(sh), sn4=(sum(r["op"] for r in sh) / len(sh)) if sh else None,
               sn1=sh[-1]["op"] if sh else None,
               bp=(tp or {}).get("p"), ycnt=(tp or {}).get("y"),
               itt=((tp or {}).get("f") or {}).get("itt") or (tt or {}).get("itt"),
               conc=(rz or {}).get("conc"), conc5=(rz or {}).get("conc5"),
               rzest=(rz or {}).get("rz_snap_est"), ash=(rz or {}).get("ash"),
               tt_p0=(tt or {}).get("p0"))
    return out


def prebet_lint(leg):
    """leg: parsed + joined + {side, ask}. Returns (flags, verdict)."""
    fam, side, ask = leg["family"], leg["side"], leg.get("ask")
    flags = []
    if fam == "td" and side == "yes" and not leg["prot"]:
        flags.append("L1_YES_NOT_PROT")
    if fam in ("td", "dst") and side == "no":
        flags.append("L1_PLAYER_NO_CEILING")
    if fam == "ptd" and side == "yes" and leg["rung"] == 1:
        band = leg.get("tt_p0")
        if ask is None or ask < L2_MIN_ASK or band is None or band < ask - L2_BAND_SLACK:
            flags.append("L2_PASSTD_GATE")
    if fam == "td" and side == "yes" and leg.get("bp") is not None and ask is not None \
            and leg["bp"] < ask - L3_MODEL_GAP:
        flags.append("L3_MODEL_UNDER_ASK")
    if fam == "td" and side == "no" and leg.get("pos") != "QB" and leg.get("rzest") is not None \
            and leg["rzest"] >= T1_RZ_PRIMARY:
        flags.append("T1_RZ_PRIMARY")
    verdict = "BLOCK" if any(f.startswith("L") for f in flags) else "PASS"
    return flags, verdict


def failure_mode(leg):
    """C5 order; only for misses."""
    if leg.get("o") != "miss":
        return None
    if leg["family"] == "ptd":
        return "FM3"
    if leg["side"] == "yes":
        return "FM1b" if leg.get("ask") is None else "FM1a"
    if leg.get("pos") != "QB" and leg.get("rzest") is not None and leg["rzest"] >= 0.5:
        return "FM2a"
    if leg.get("ask") is not None and leg["ask"] < 0.8:
        return "FM2b"
    return "FM2c"


def counterfactual(tickets, rule):
    """C1 + C1b. tickets: [{m, legs:[{o, ask, td, ...}]}]; rule: leg -> bool.
    Only tickets with at least one touchdown-family leg are used."""
    res = dict(touched=0, emptied=0, removed=0, saved=0, passed=0, flipped=0,
               flipped_kept2=0, to1_kept2=0)
    xa = []
    for t in tickets:
        if not any(l["td"] for l in t["legs"]):
            continue
        legs = [l for l in t["legs"] if l["o"] != "void"]
        x = [l for l in legs if rule(l)]
        kept = len(legs) - len(x)
        rm = sum(1 for l in x if l["o"] == "miss")
        rh = sum(1 for l in x if l["o"] == "hit")
        if x:
            res["touched"] += 1
            if kept == 0:
                res["emptied"] += 1
        res["removed"] += rm + rh
        res["saved"] += rm
        res["passed"] += rh
        if t["m"] > 0 and rm == t["m"]:
            res["flipped"] += 1
            if kept >= 2:
                res["flipped_kept2"] += 1
        if t["m"] > 1 and t["m"] - rm == 1 and kept >= 2:
            res["to1_kept2"] += 1
        xa += [(1 if l["o"] == "hit" else 0, l["ask"]) for l in x if l.get("ask") is not None]
    res["wpm"] = round(res["passed"] / res["saved"], 2) if res["saved"] else None
    res["with_ask"] = len(xa)
    res["hit_ask"] = round(1000 * sum(y for y, _ in xa) / len(xa)) / 10 if xa else None
    res["mean_ask"] = round(1000 * sum(a for _, a in xa) / len(xa)) / 10 if xa else None
    return res


def cell_stats(rows, pred="ask", y="y", cluster="g"):
    """C2 helper: gap = mean(y - pred), game-clustered SE (no small-sample factor, as in jq)."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    gap = sum(r[y] - r[pred] for r in rows) / n
    cl = defaultdict(lambda: [0.0, 0])
    for r in rows:
        cl[r[cluster]][0] += r[y] - r[pred]
        cl[r[cluster]][1] += 1
    se = math.sqrt(sum((s - gap * c) ** 2 for s, c in cl.values())) / n
    return {"n": n, "games": len(cl), "hit": round(1000 * sum(r[y] for r in rows) / n) / 10,
            "ask": round(1000 * sum(r[pred] for r in rows) / n) / 10, "gap": round(1000 * gap) / 10,
            "z": round(100 * gap / se) / 100 if se > 0 else None}


def walk_forward_shift(legs, cell):
    """C4: legs with y, ask, date, g. Returns n, games, dates, brier_ask, gain, t (gain>0 = better)."""
    L = sorted([l for l in legs if l.get("ask") is not None], key=lambda l: l["date"])
    test = []
    for d in sorted({l["date"] for l in L}):
        prior = [l for l in L if l["date"] < d]
        if len(prior) < WF_MIN_PRIOR:
            continue
        c = [l for l in prior if cell(l)]
        sh = sum(l["y"] - l["ask"] for l in c) / (len(c) + WF_SHRINK) if c else 0.0
        for x in (l for l in L if l["date"] == d):
            p = min(0.99, max(0.01, x["ask"] + (sh if cell(x) else 0.0)))
            test.append((x["g"], d, x["y"], x["ask"], p))
    n = len(test)
    if n == 0:
        return {"n": 0}
    dd = [(y - a) ** 2 - (y - p) ** 2 for _, _, y, a, p in test]
    mu = sum(dd) / n
    cl = defaultdict(lambda: [0.0, 0])
    for (g, _, _, _, _), v in zip(test, dd):
        cl[g][0] += v
        cl[g][1] += 1
    se = math.sqrt(sum((s - mu * c) ** 2 for s, c in cl.values())) / n
    return {"n": n, "games": len(cl), "dates": len({t[1] for t in test}),
            "brier_ask": round(sum((y - a) ** 2 for _, _, y, a, _ in test) / n, 5),
            "gain": round(mu, 5), "t": round(mu / se, 2) if se > 0 else None}


def shadow_row(ticket, leg, mode, built_at):
    flags, verdict = prebet_lint(leg)
    return {"schema": SCHEMA, "built_at_utc": built_at, "mode": mode,
            "ticket": ticket.get("t"), "ticket_n_legs": ticket.get("n"),
            "ticket_n_miss": ticket.get("m") if mode == "postmortem" else None,
            "leg_ticker": leg["tk"], "series": leg["ser"], "side": leg["side"], "rung": leg["rung"],
            "family": leg["family"], "ask": leg.get("ask"), "game_id": leg.get("g"),
            "team": leg.get("tm"), "pos": leg.get("pos"), "sn4": leg.get("sn4"), "ash": leg.get("ash"),
            "conc": leg.get("conc"), "conc5": leg.get("conc5"), "rz_snap_est": leg.get("rzest"),
            "bp": leg.get("bp"), "itt": leg.get("itt"), "passtd_band_rate": leg.get("tt_p0"),
            "placed_lead_h": leg.get("lead_h"), "flags": flags, "verdict": verdict,
            "outcome": leg.get("o") if mode == "postmortem" else None,
            "failure_mode": failure_mode(leg) if mode == "postmortem" else None,
            "promoted": False, "decision_used": False}


# ---------------------------------------------------------------- self-test
def selftest():
    p = parse_leg("KXNFLTD-26DEC21NEKC-KCPMAHOMES15-1")
    assert p["date"] == "2026-12-21" and p["teams"] == "NEKC" and p["pc"] == "KCPMAHOMES" and p["rung"] == 1
    assert parse_leg("KXNFLTD-26DEC21NEKC-KCKCDST-1")["family"] == "dst"
    assert parse_leg("KXNFLPASSTDSPROT-26DEC26WASMIN-MINKCOUSINS8-1")["prot"] is True
    assert parse_leg("KXNFLRECYDS-26NOV29LVCLE-CLEJJEUDY3-50") is None
    assert ticker_yymmdd("KXNFLTD-26DEC27ABCD-X-1") == "261227"
    assert key_match("christianmccaffrey", "cmccaffrey") and key_match("cmccaffrey", "cmccaffrey")
    assert not key_match("jamesmccaffrey", "cmccaffrey")
    sched = [{"g": "2026_16_LA_SEA", "w": 16, "gameday": "2026-12-25", "away": "LA", "home": "SEA"}]
    assert find_game(sched, "2026-12-25", "LARSEA")["g"] == "2026_16_LA_SEA"
    snaps = {"LA": [{"w": 14, "nk": "matthewstafford", "op": 1.0, "pos": "QB"},
                    {"w": 16, "nk": "matthewstafford", "op": 0.0, "pos": "QB"}]}
    leg = dict(parse_leg("KXNFLPASSTDSPROT-26DEC25LARSEA-LARMSTAFFORD9-1"))
    j = join_features(leg, sched, snaps, {}, {}, {"2026_16_LA_SEA|LA": {"itt": 17.5, "p0": 0.668}})
    assert j["tm"] == "LA" and j["key"] == "mstafford" and j["sn4"] == 1.0  # week-16 snap row excluded
    leg.update(j, side="yes", ask=0.90, tk="x")
    flags, verdict = prebet_lint(leg)
    assert "L2_PASSTD_GATE" in flags and verdict == "BLOCK"
    no_leg = dict(parse_leg("KXNFLTD-26NOV29NELAC-NEMHOLLINS10-1"), side="no", ask=0.85, pos="WR", rzest=0.82, tk="y")
    flags, _ = prebet_lint(no_leg)
    assert flags == ["L1_PLAYER_NO_CEILING", "T1_RZ_PRIMARY"]
    qb = dict(no_leg, pos="QB", rzest=1.0)
    assert prebet_lint(qb)[0] == ["L1_PLAYER_NO_CEILING"]
    assert failure_mode(dict(no_leg, o="miss")) == "FM2a"
    assert failure_mode(dict(no_leg, o="miss", rzest=0.3, ask=0.75)) == "FM2b"
    tickets = [{"m": 2, "legs": [{"o": "miss", "td": True, "ask": 0.6, "k": 1}, {"o": "miss", "td": True, "ask": None, "k": 1},
                                 {"o": "hit", "td": False, "ask": 0.9, "k": 0}, {"o": "hit", "td": False, "ask": 0.9, "k": 0}]},
               {"m": 1, "legs": [{"o": "miss", "td": True, "ask": 0.5, "k": 1}]}]
    r = counterfactual(tickets, lambda l: l["k"] == 1)
    assert r["flipped"] == 2 and r["flipped_kept2"] == 1 and r["emptied"] == 1 and r["saved"] == 3
    c = cell_stats([{"y": 1, "ask": 0.8, "g": "a"}, {"y": 0, "ask": 0.8, "g": "b"}])
    assert c["n"] == 2 and abs(c["gap"] - (-30.0)) < 1e-9
    legs = [{"date": "2026-11-%02d" % (1 + i // 10), "g": "g%d" % (i // 5), "y": i % 2, "ask": 0.8} for i in range(40)]
    w = walk_forward_shift(legs, lambda l: True)
    assert w["n"] == 20 and w["gain"] > 0
    print("selftest OK")


# ---------------------------------------------------------------- full run
def read_jsonl(path, pred=None):
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if pred is None or pred(r):
                yield r


def run():
    s = REPORTS
    raw = list(read_jsonl(os.path.join(s, "CLA-409_scripts", "nfl_tickets_raw.jsonl")))
    raw = [t for t in raw if max(ticker_yymmdd(l["tk"]) for l in t["legs"]) < HOLDOUT_START]
    sched = list(read_jsonl(os.path.join(s, "CLA-221_scripts", "sched_2026.jsonl")))
    snaps = defaultdict(list)
    for r in read_jsonl(os.path.join(s, "CLA-224_scripts", "sn.jsonl"), lambda r: r.get("s") == 2026):
        snaps[r["tm"]].append(r)
    tdp = defaultdict(list)
    for r in read_jsonl(os.path.join(s, "CLA-134_scripts", "tdpred.jsonl"), lambda r: r.get("s") == 2026 and r.get("kind") == "p"):
        tdp[r["g"] + "|" + r["tm"]].append(r)
    rz = defaultdict(list)
    for r in read_jsonl(os.path.join(s, "CLA-224_scripts", "rzsnap_asof.jsonl")):
        rz[r["g"] + "|" + r["tm"]].append(r)
    tt = {r["g"] + "|" + r["tm"]: r for r in read_jsonl(os.path.join(s, "CLA-319_scripts", "team_passtd_wf.jsonl"), lambda r: r.get("s") == 2026)}
    enriched, tickets = [], []
    for t in raw:
        legs = []
        for l in t["legs"]:
            p = parse_leg(l["tk"])
            row = {"tk": l["tk"], "side": l["side"], "o": l["o"], "ask": l.get("ask"), "td": p is not None}
            if p:
                row.update(p)
                row.update(join_features(p, sched, snaps, tdp, rz, tt))
                enriched.append(dict(row, t=t["t"], n=t["n"], m=t["m"]))
            legs.append(row)
        tickets.append({"t": t["t"], "n": t["n"], "m": t["m"], "legs": legs})
    rules = {
        "U all TD-family legs": lambda l: l["td"],
        "N0 all NO-TD": lambda l: l["td"] and l["side"] == "no" and l.get("family") != "dst",
        "N1 NO-TD rzest>=0.5 non-QB": lambda l: l["td"] and l["side"] == "no" and (l.get("rzest") or 0) >= 0.5 and l.get("pos") != "QB",
        "Y0 all YES-TD non-PROT": lambda l: l["td"] and l["side"] == "yes" and not l.get("prot") and l.get("family") == "td",
        "Y4 YES-TD bp<0.40": lambda l: l["td"] and l["side"] == "yes" and l.get("family") == "td" and l.get("bp") is not None and l["bp"] < 0.4,
        "P2 PASSTDS PROT <96c or askless": lambda l: l["td"] and l.get("ser", "").startswith("KXNFLPASSTDSPROT") and (l.get("ask") is None or l["ask"] < 0.96),
    }
    with open(os.path.join(HERE, "c1b_flips_kept2_py.jsonl"), "w") as fh:
        for name, f in rules.items():
            fh.write(json.dumps(dict(rule=name, **counterfactual(tickets, f))) + "\n")
    built = "postmortem-run"
    with open(os.path.join(HERE, "shadow_postmortem_py.jsonl"), "w") as fh:
        for e in enriched:
            fh.write(json.dumps(shadow_row(e, e, "postmortem", built)) + "\n")
    print("enriched legs", len(enriched), "tickets", len(tickets))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    if a.run:
        run()
    if not (a.selftest or a.run):
        ap.print_help()
        sys.exit(2)
