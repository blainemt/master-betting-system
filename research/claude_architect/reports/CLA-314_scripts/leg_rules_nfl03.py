#!/usr/bin/env python3
"""CLA-314 leg-selection rules for NFL-03 (catchable target rate): shadow prototype.

NOT EXECUTED. The runner that produced this file refused every python3 form on
2026-12-27, so this module has never run. It restates three jq stages that did run
(s1_leg_rules.jq, s2_assemble.jq, s3_ticket_lint.jq). The jq outputs on disk are the
reference; run test_leg_rules_nfl03.py first and believe the tests over this text.

Research only. PROMOTED is False: nothing here places, prices or vetoes a live leg.
Standard library only.

  python3 leg_rules_nfl03.py legs     [--lookup F] [--pool F]   # S1, one JSON row per leg
  python3 leg_rules_nfl03.py assemble [--tiers F]               # S2, one JSON object
  python3 leg_rules_nfl03.py lint     [--ledger F]              # S3, one JSON object
"""
import argparse
import json
import math
import os
import re
import sys

PROMOTED = False
SCHEMA = "cla314.nfl03.legrules.v1"
GENERATED_AT = "2026-12-27T16:05:00Z"  # hard-coded in the jq run (pool snapshot time)
LEAGUE_CATCHABLE = 0.80689             # 1 - league uncatchable-like share (CLA-219 text twin)
TIER_ANCHOR = 0.94
TIER_SUPPORT = 0.915
MARGIN_FLOOR = -0.01                   # q_vol - ask below this -> ASK_ABOVE_BASE_RATE
WIDE_QUOTE = 0.051                     # ask - bid above this -> WIDE_QUOTE (more than 5 cents)
EMPTY_BOOK_BID = 0.30
LADDER = [
    {"m": 1000, "n": 1, "tier": "ANCHOR", "p2": 0.96},
    {"m": 500, "n": 1, "tier": "ANCHOR", "p2": 0.96},
    {"m": 250, "n": 2, "tier": "ANCHOR", "p2": 0.96},
    {"m": 100, "n": 2, "tier": "SUPPORT", "p2": 0.93},
]
WAVE_OFFENSE_CAP = 2                   # tickets per offense (game + team) in one wave
# The jq run wrote `x // null`, which turns false into null. True reproduces
# shadow_legrules_dec27_0805.jsonl; False reproduces the _fixed copy (false kept).
JQ_ALT_COMPAT = True

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))


# ---------- jq emulation helpers ----------

def jq_round(x):
    """C round(): halves go away from zero (Python round() goes to even)."""
    a = abs(x)
    f = math.floor(a)
    r = f + 1 if (a - f) >= 0.5 else f
    return -r if x < 0 else r


def r4(x):
    return jq_round(x * 10000) / 10000


def r2(x):
    return jq_round(x * 100) / 100


def alt(x):
    """jq `x // null`: null and false both give null."""
    if JQ_ALT_COMPAT and x is False:
        return None
    return x


def jq_add(xs):
    """jq `add`: left fold, null for an empty list, null is the identity."""
    out = None
    for x in xs:
        if x is None:
            continue
        out = x if out is None else out + x
    return out


def load_jsonl(path, contains=None):
    rows = []
    with open(path) as fh:
        for line in fh:
            if not line.strip():
                continue
            if contains is not None and contains not in line:
                continue
            rows.append(json.loads(line))
    return rows


# ---------- S1: leg rules ----------

def vol_band(v):
    if v < 4:
        return "a_3-4"
    if v < 5:
        return "b_4-5"
    if v < 6:
        return "c_5-6"
    if v < 7:
        return "d_6-7"
    if v < 8:
        return "e_7-8"
    if v < 10:
        return "f_8-10"
    return "g_10+"


def rung_idx(mk, rung):
    """Kalshi rung -> lookup rung index. Yards 10 and 20 are scored with the 15+ and
    25+ rows (conservative). In jq a null rung sorts below every number, so it maps to 0."""
    cuts = (2, 3, 4) if mk == "rec" else (15, 25, 40)
    for i, c in enumerate(cuts):
        if rung is None or rung <= c:
            return i
    return None


def load_lookup(path):
    with open(path) as fh:
        table = json.load(fh)["table"]
    return {"%s|%s|%s" % (r[0], r[1], r[2]): r[4] for r in table}


def leg_rule(l, T, generated_at=GENERATED_AT):
    """One pool leg (pool_0805_join.jsonl row) -> one shadow row."""
    sh = l.get("sh")
    prot = "PROT" in l["tk"]
    ri = rung_idx(l["mk"], l.get("rung"))
    ask, bid = l.get("ask"), l.get("bid")
    q = None
    if sh is not None and sh.get("vol4") is not None and ri is not None:
        q = T.get("%s|%s|%s" % (l["mk"], ri, vol_band(sh["vol4"])))

    v = []
    if l.get("side") == "no":
        v.append("NO_PLAYER_CEILING")
    if (not prot) and l.get("side") == "yes":
        v.append("YES_NOT_PROT")
    if l.get("phase") != "pregame":
        v.append("NOT_PREGAME")
    if sh is None:
        v.append("OUT_OF_SCOPE")
    if sh is not None and sh.get("status") != "OK":
        v.append("LOW_VOLUME")
    if bid is None or bid < EMPTY_BOOK_BID:
        v.append("EMPTY_BOOK")
    if ri is None:
        v.append("NOT_A_FLOOR_RUNG")
    if q is not None and q < TIER_SUPPORT:
        v.append("VOLUME_BELOW_RUNG")
    if q is not None and q >= TIER_SUPPORT and (q - ask) < MARGIN_FLOOR:
        v.append("ASK_ABOVE_BASE_RATE")

    rv = []
    if bid is not None and (ask - bid) > WIDE_QUOTE:
        rv.append("WIDE_QUOTE")
    if sh is not None:
        rv.append("FLOOR_QB_UNCONFIRMED")

    if "OUT_OF_SCOPE" in v:
        decision = "PASS_THROUGH"
    elif v:
        decision = "VETO"
    elif "WIDE_QUOTE" in rv:
        decision = "REVIEW"
    else:
        decision = "INCLUDE"

    if q is None:
        tier = None
    elif q >= TIER_ANCHOR:
        tier = "ANCHOR"
    elif q >= TIER_SUPPORT:
        tier = "SUPPORT"
    else:
        tier = "NONE"

    def sget(key):
        return None if sh is None else sh.get(key)

    vol4 = sget("vol4")
    return {
        "schema": SCHEMA,
        "generated_at": generated_at,
        "promoted": PROMOTED,
        "ticker": l["tk"],
        "game_key": l.get("gk"),
        "team": alt(sget("tm")),
        "player": l.get("pl"),
        "market": l["mk"],
        "rung": l.get("rung"),
        "side": l.get("side"),
        "ask": ask,
        "bid": bid,
        "mid": r4(l["mid"]),
        "kickoff_utc": l.get("start"),
        "vol4": alt(vol4),
        "exp_catchable_tgts": r4(vol4 * LEAGUE_CATCHABLE) if vol4 is not None else None,
        "rung_idx": ri,
        "q_vol": q,
        "margin": r4(q - ask) if q is not None else None,
        "p_book": r4(min(q, l["mid"])) if q is not None else None,
        "tier": tier,
        "decision": decision,
        "veto_codes": v,
        "review_codes": rv,
        "notes": {
            "catch_heat_third": alt(sget("third")),
            "profile_cold_catch": alt(sget("prof")),
            "prev_game_passer": alt(sget("qb")),
        },
        "caps": {
            "player_key": (l.get("gk") or "") + "|" + (l.get("pl") or ""),
            "offense_key": (l["gk"] + "|" + sh["tm"]) if sh is not None else None,
            "game_key": l.get("gk"),
        },
        "result": None,
    }


def stage_legs(T, pool_rows, generated_at=GENERATED_AT):
    return [leg_rule(l, T, generated_at) for l in pool_rows]


# ---------- S2: wave assembly with caps ----------

def candidates(week_rows):
    """jq: group_by(.pid) | map(max_by(.p2)) | sort_by([tier rank, 0 - p2]).
    max_by keeps the LAST maximal row (hence >=); group_by and sort_by are stable,
    so equal ratings stay in player-id order."""
    best = {}
    for r in week_rows:
        b = best.get(r["pid"])
        if b is None or r["p2"] >= b["p2"]:
            best[r["pid"]] = r
    out = [best[p] for p in sorted(best)]
    out.sort(key=lambda r: (0 if r["tier"] == "ANCHOR" else 1, -r["p2"]))
    return out


def _gate(t, c):
    return (t["tier"] == "SUPPORT" or c["tier"] == "ANCHOR") and c["p2"] >= t["p2"]


def _offense(c):
    return c["g"] + "|" + c["tm"]


def assemble(cands, ladder=LADDER):
    """Strictest ticket first. A player goes in one ticket of the wave, an offense in at
    most WAVE_OFFENSE_CAP tickets, and at most one leg per offense inside a ticket."""
    used_p, used_o, tickets = set(), {}, []
    for t in ladder:
        legs = []
        for c in cands:
            o = _offense(c)
            if (len(legs) < t["n"] and _gate(t, c) and c["pid"] not in used_p
                    and used_o.get(o, 0) < WAVE_OFFENSE_CAP
                    and all(_offense(x) != o for x in legs)):
                legs.append(c)
                used_p.add(c["pid"])
                used_o[o] = used_o.get(o, 0) + 1
        tickets.append({"m": t["m"], "legs": legs})
    return tickets


def no_caps(cands, ladder=LADDER):
    """Comparator: every ticket takes the same top legs (no wave caps)."""
    return [{"m": t["m"], "legs": [c for c in cands if _gate(t, c)][:t["n"]]} for t in ladder]


def _summ(weeks, key, ladder):
    by = []
    for t in ladder:
        tk = [x for w in weeks for x in w[key] if x["m"] == t["m"]]
        with_legs = [x for x in tk if x["legs"]]
        n_legs = jq_add([len(x["legs"]) for x in tk]) or 0
        hits = jq_add([jq_add([l["y"] for l in x["legs"]]) or 0 for x in tk])
        p2s = jq_add([jq_add([l["p2"] for l in x["legs"]]) or 0 for x in tk])
        all_hit = [x for x in with_legs if min(l["y"] for l in x["legs"]) == 1]
        by.append({
            "m": t["m"],
            "tickets_with_legs": len(with_legs),
            "legs": n_legs,
            "hit": r4(hits / max(n_legs, 1)),
            "p2": r4(p2s / max(n_legs, 1)),
            "block_all_hit": r4(len(all_hit) / max(len(with_legs), 1)),
        })
    hurt = {}
    for w in weeks:
        n = len([x for x in w[key] if x["legs"] and min(l["y"] for l in x["legs"]) == 0])
        hurt[n] = hurt.get(n, 0) + 1
    return {
        "weeks": len(weeks),
        "by_ladder": by,
        "wave": {
            "legs": sum(len(x["legs"]) for w in weeks for x in w[key]),
            "distinct_players": sum(len({l["pid"] for x in w[key] for l in x["legs"]}) for w in weeks),
            "tickets_hurt_dist": [[k, hurt[k]] for k in sorted(hurt)],
        },
    }


def stage_assemble(rows, ladder=LADDER, example_week=202615):
    by_week = {}
    for r in rows:
        by_week.setdefault(r["wk"], []).append(r)
    weeks = []
    for wk in sorted(by_week):
        c = candidates(by_week[wk])
        weeks.append({"wk": wk, "cap": assemble(c, ladder), "nocap": no_caps(c, ladder)})
    out = {"caps": _summ(weeks, "cap", ladder), "no_caps": _summ(weeks, "nocap", ladder)}
    ex = [w for w in weeks if w["wk"] == example_week]
    if ex:
        out["example_%d" % example_week] = {
            "cap": [{"m": x["m"], "legs": [[l["nm"], l["tm"], l["mk"], l["vol4"], r4(l["p2"]),
                                             r4(l["q"]), l["tier"], l["y"]] for l in x["legs"]]}
                    for x in ex[0]["cap"]],
            "nocap": [{"m": x["m"], "legs": [[l["nm"], l["tm"], l["mk"], r4(l["p2"]), l["y"]]
                                               for l in x["legs"]]} for x in ex[0]["nocap"]],
        }
    return out


# ---------- S3: placed-ticket lint ----------

def parse_ticker(ticker):
    """SERIES-YYMONDDAWAYHOME-TEAMINITIALSURNAMEJERSEY-RUNG -> game, team, player keys.
    Same rule as jq `tmof`, including its latent fault: a two-letter team whose player
    initial equals the next letter of the game string is read as three letters."""
    s = ticker.split("-")
    game = s[1][7:]
    pn = re.sub("[0-9]", "", s[2])
    tm = pn[0:3] if (game.startswith(pn[0:3]) or game.endswith(pn[0:3])) else pn[0:2]
    return {"gm": s[1], "tm": tm, "pl": s[2], "prot": "PROT" in ticker}


def _max_group(rows, keyf):
    counts = {}
    for r in rows:
        counts[keyf(r)] = counts.get(keyf(r), 0) + 1
    return max(counts.values()) if counts else 0


def lint_ticket(rows):
    """rows: the NFL receiving legs of one ticket (legs_all.jsonl rows)."""
    legs = []
    for r in rows:
        d = dict(r)
        d.update(parse_ticker(r["ticker"]))
        d["hit"] = 1 if r.get("result") == "hit" else 0
        legs.append(d)
    yes = [l for l in legs if l.get("side") == "yes"]
    first = legs[0]
    return {
        "tag": first.get("tag"),
        "d": first.get("date"),
        "won": first.get("ticket_won"),
        "pnl": first.get("ticket_pnl"),
        "nl": first.get("ticket_n_legs"),
        "nmiss": first.get("ticket_n_missed"),
        "rec_legs": len(legs),
        "rec_miss": sum(1 - l["hit"] for l in legs),
        "lint": {
            "E1_same_player": _max_group(legs, lambda l: l["gm"] + l["pl"]) >= 2,
            "E2_same_offense_yes": _max_group(yes, lambda l: l["gm"] + l["tm"]) >= 2,
            "V1_yes_not_prot": any(not l["prot"] for l in yes),
            "V2_no_ceiling": any(l.get("side") == "no" for l in legs),
        },
        "kc_yes_miss": len([l for l in yes if l["gm"] == "26DEC21NEKC" and l["tm"] == "KC"
                            and l["hit"] == 0]),
    }


def stage_lint(rows):
    by_combo = {}
    for r in rows:
        by_combo.setdefault(r["combo"], []).append(r)
    T = [lint_ticket(by_combo[c]) for c in sorted(by_combo)]  # jq group_by sorts by combo
    kc = [t for t in T if t["kc_yes_miss"] > 0]
    flags = ["E1_same_player", "E2_same_offense_yes", "V1_yes_not_prot", "V2_no_ceiling"]
    counts = {f: len([t for t in T if t["lint"][f]]) for f in flags}
    counts["clean"] = len([t for t in T if not any(t["lint"].values())])
    return {
        "tickets": len(T),
        "won": len([t for t in T if t["won"]]),
        "pnl_total": r2(jq_add([t["pnl"] for t in T])),
        "lint_counts": counts,
        "kc": {
            "tickets": len(kc),
            "pnl": r2(jq_add([t["pnl"] for t in kc])) if kc else None,
            "only_kc_rec_miss": len([t for t in kc if t["nmiss"] == t["kc_yes_miss"]]),
            "nmiss_dist": [[t["nl"], t["nmiss"], t["kc_yes_miss"], t["pnl"]] for t in kc],
        },
        "rec_miss_vs_ticket": [[t["d"], t["nl"], t["nmiss"], t["rec_legs"], t["rec_miss"],
                                t["won"], t["pnl"]] for t in T],
    }


# ---------- CLI ----------

def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-314 NFL-03 leg rules (shadow, PROMOTED = False)")
    sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("legs", help="S1: leg rules on a joined pool")
    a.add_argument("--lookup", default=os.path.join(HERE, "volume_lookup.json"))
    a.add_argument("--pool", default=os.path.join(HERE, "pool_0805_join.jsonl"))
    b = sub.add_parser("assemble", help="S2: wave assembly replay")
    b.add_argument("--tiers", default=os.path.join(HERE, "wf_floor_tiers.jsonl"))
    c = sub.add_parser("lint", help="S3: placed-ticket lint")
    c.add_argument("--ledger", default=os.path.join(REPO, "research", "loss_autopsy", "legs_all.jsonl"))
    args = ap.parse_args(argv)
    if args.cmd == "legs":
        for row in stage_legs(load_lookup(args.lookup), load_jsonl(args.pool)):
            sys.stdout.write(json.dumps(row) + "\n")
    elif args.cmd == "assemble":
        sys.stdout.write(json.dumps(stage_assemble(load_jsonl(args.tiers))) + "\n")
    elif args.cmd == "lint":
        sys.stdout.write(json.dumps(stage_lint(load_jsonl(args.ledger, contains="NFLREC"))) + "\n")
    else:
        ap.print_help()
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
