#!/usr/bin/env python3
"""CLA-786 prototype (research only, NOT executed by the runner; desk-checked).

Three shadow tools that extend CLA-756:

1. wf_within_ticket(rows)    -- expanding-window, date-ordered walk-forward of the
                                XS-1 within-ticket exposure gap (short < 1.5 h minus
                                long >= 3 h), scored against the submit mid when present.
2. overdispersion(rows, key) -- D = sum_u (M_u - E_u)^2 / sum_u V_u for NO-leg misses
                                grouped by team or by game (D > 1 => shared shocks).
3. c3g_filter(legs)          -- counterfactual NHL game cap for the S786-1 shadow test only:
                                at most one player NO leg per NHL game (keep the highest mid).
                                C3 (one per team) stays the construction rule; this never
                                edits an admitted ticket.

Inputs: JSONL only (e.g. research/loss_autopsy/legs_all.jsonl rows). Never opens a
database, never sends orders or RFQs, never edits production code. Holdout: rows whose
date or ticker date token is 2026-12-27 or later are dropped before anything else.

Usage:  python3 cla786_wf_exposure_gamecap.py --selftest
        python3 cla786_wf_exposure_gamecap.py --legs FILE.jsonl --out shadow.jsonl
"""
import argparse
import json
import math
import re
import sys
from collections import defaultdict

SCHEMA = "cla786.wf_exposure_gamecap_shadow.v1"
HOLDOUT_START = "2026-12-27"
TOKEN_RE = re.compile(r"-(26[A-Z]{3}\d{2})")
CORE6 = {"nba", "nfl", "nhl", "cbb", "ncaab", "ncaaf", "mlb"}
SHORT_H, LONG_H = 1.5, 3.0


def pre_holdout(row):
    if str(row.get("date", "9999")) >= HOLDOUT_START:
        return False
    m = TOKEN_RE.search(str(row.get("ticker", "")))
    if not m:
        return False
    tok = m.group(1)
    return tok.startswith("26DEC") and 1 <= int(tok[5:7]) <= 26 or tok[2:5] == "NOV"


def hit(row):
    return 1 if row.get("result") == "hit" else 0


def p_ref(row):
    """Reference probability: submit mid if logged, else paid ask (CLA-756 M-1)."""
    return row.get("submit_mid") if row.get("submit_mid") is not None else row["ask"]


def ticket_gap(legs):
    """Return (diff, weight) for one ticket, or None if it does not span both windows."""
    short = [hit(x) - p_ref(x) for x in legs if x["lead_h"] < SHORT_H]
    long_ = [hit(x) - p_ref(x) for x in legs if x["lead_h"] >= LONG_H]
    if not short or not long_:
        return None
    return sum(short) / len(short) - sum(long_) / len(long_), min(len(short), len(long_))


def wf_within_ticket(rows, sport="nba"):
    """Date-ordered walk-forward. For each date, the forecast sign is the cumulative
    weighted gap over strictly earlier dates; the date's own gap is the outcome."""
    by_ticket = defaultdict(list)
    for r in rows:
        if (r.get("sport") == sport and r.get("lead_h") is not None and r["lead_h"] > 0
                and r.get("result") in ("hit", "miss") and 0.85 <= r["ask"] < 0.98
                and "PROT" not in r.get("market", "")):
            by_ticket[r["combo"]].append(r)
    by_date = defaultdict(list)
    for legs in by_ticket.values():
        g = ticket_gap(legs)
        if g:
            by_date[legs[0]["date"]].append(g)
    out, cum_num, cum_w = [], 0.0, 0.0
    for d in sorted(by_date):
        num = sum(dd * w for dd, w in by_date[d])
        w = sum(w for _, w in by_date[d])
        prior = cum_num / cum_w if cum_w else None
        gap = num / w
        out.append({"date": d, "tickets": len(by_date[d]), "w": w, "gap": gap,
                    "prior": prior,
                    "sign_ok": None if prior is None else (gap > 0) == (prior > 0)})
        cum_num += num
        cum_w += w
    return out


def overdispersion(rows, key):
    groups = defaultdict(list)
    for r in rows:
        groups[key(r)].append(r)
    num = den = 0.0
    units = 0
    for legs in groups.values():
        if len(legs) < 2:
            continue
        units += 1
        m = sum(1 - hit(x) for x in legs)
        e = sum(1 - x["ask"] for x in legs)
        v = sum(x["ask"] * (1 - x["ask"]) for x in legs)
        num += (m - e) ** 2
        den += v
    return {"units": units, "D": num / den if den else None}


def is_nhl_player_no(leg):
    return (leg.get("sport") == "nhl" and leg.get("side") == "no"
            and re.search(r"KXNHL(PTS|GOAL|AST)", leg.get("market", "")) is not None)


def c3g_filter(legs):
    """Keep at most one NHL player NO leg per game (highest mid, else ask). Other legs pass."""
    best, rest = {}, []
    for leg in legs:
        if is_nhl_player_no(leg):
            g = leg["event_id"]
            score = leg.get("mid", leg["ask"])
            if g not in best or score > best[g].get("mid", best[g]["ask"]):
                best[g] = leg
        else:
            rest.append(leg)
    return rest + list(best.values())


def shadow_row(leg, ticket_legs):
    starts = sorted({x.get("start_ts") for x in ticket_legs if x.get("start_ts") is not None})
    nhl_same_game = sum(1 for x in ticket_legs if is_nhl_player_no(x)
                        and x.get("event_id") == leg.get("event_id"))
    return {
        "schema": SCHEMA,
        "leg_id": f'{leg["ticker"]}:{leg.get("side", "yes")}',
        "sport": leg.get("sport"),
        "game_id": leg.get("event_id"),
        "p_leg": leg.get("mid", leg["ask"]),          # never altered by this tool
        "sh_lead_h": leg.get("lead_h"),
        "sh_exposure_bucket": None if leg.get("lead_h") is None else
            ("short" if leg["lead_h"] < SHORT_H else "long" if leg["lead_h"] >= LONG_H else "mid"),
        "sh_ticket_start_rank": None if leg.get("start_ts") is None else starts.index(leg["start_ts"]),
        "sh_nhl_no_same_game": nhl_same_game,
        "sh_c3g_violation": nhl_same_game > 1,
        "outcome": None,                               # filled only after settlement
    }


def selftest():
    L = lambda **k: dict({"sport": "nba", "market": "KXNBAPTS", "side": "no", "ask": 0.90,
                          "date": "2026-12-03", "result": "hit", "combo": "T1",
                          "ticker": "KXNBAPTS-26DEC03AAABBB-X"}, **k)
    # ticket gap: short legs hit, long leg misses -> gap = 0.1 - (-0.9) = 1.0, weight 1
    t = [L(lead_h=1.0), L(lead_h=0.7), L(lead_h=4.0, result="miss")]
    g = ticket_gap(t)
    assert abs(g[0] - 1.0) < 1e-9 and g[1] == 1
    # no span -> None
    assert ticket_gap([L(lead_h=1.0), L(lead_h=1.2)]) is None
    # walk-forward: first date has no prior; second date sign checked against the first
    rows = t + [dict(x, date="2026-12-04", combo="T2") for x in
                [L(lead_h=1.0, result="miss"), L(lead_h=4.0)]]
    wf = wf_within_ticket(rows)
    assert wf[0]["prior"] is None and wf[1]["sign_ok"] is False
    # overdispersion: two games, independent-looking -> finite D
    od = overdispersion([L(event_id="g1"), L(event_id="g1", result="miss"),
                         L(event_id="g2"), L(event_id="g2")], key=lambda r: r["event_id"])
    assert od["units"] == 2 and od["D"] > 0
    # C3g: two NHL NO legs in one game -> keep the higher mid; NBA leg passes
    n1 = L(sport="nhl", market="KXNHLPTS", event_id="h1", ask=0.90, mid=0.895)
    n2 = L(sport="nhl", market="KXNHLGOAL", event_id="h1", ask=0.93, mid=0.925)
    nb = L(event_id="b1")
    kept = c3g_filter([n1, n2, nb])
    assert len(kept) == 2 and n2 in kept and nb in kept
    # shadow row flags the same-game violation and never alters p_leg
    s = shadow_row(n1, [n1, n2, nb])
    assert s["sh_c3g_violation"] and s["p_leg"] == 0.895
    # holdout filter drops Dec 27+
    assert not pre_holdout(L(date="2026-12-27", ticker="KXNBAPTS-26DEC27AAABBB-X"))
    assert not pre_holdout(L(date="2026-12-26", ticker="KXNBAPTS-26DEC28AAABBB-X"))
    assert pre_holdout(L(date="2026-12-26", ticker="KXNBAPTS-26DEC26AAABBB-X"))
    print("selftest ok (9 asserts)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not a.legs:
        sys.exit("need --legs or --selftest")
    rows = []
    with open(a.legs) as f:
        for line in f:
            r = json.loads(line)
            if r.get("sport") in CORE6 and r.get("ask") is not None and pre_holdout(r):
                rows.append(r)
    report = {
        "wf_within_ticket_nba": wf_within_ticket(rows, "nba"),
        "wf_within_ticket_nhl": wf_within_ticket(rows, "nhl"),
    }
    uniq = {r["ticker"]: r for r in rows if r.get("side") == "no" and r.get("result") in ("hit", "miss")
            and r["ask"] >= 0.85 and r.get("player_team")}
    for sp in ("nba", "nhl"):
        sub = [r for r in uniq.values() if r["sport"] == sp]
        report[f"od_{sp}_team"] = overdispersion(sub, lambda r: (r["event_id"], r["player_team"]))
        report[f"od_{sp}_game"] = overdispersion(sub, lambda r: r["event_id"])
    print(json.dumps(report, indent=1, default=str))
    if a.out:
        by_t = defaultdict(list)
        for r in rows:
            by_t[r["combo"]].append(r)
        with open(a.out, "w") as f:
            for legs in by_t.values():
                for leg in legs:
                    f.write(json.dumps(shadow_row(leg, legs)) + "\n")


if __name__ == "__main__":
    main()
