#!/usr/bin/env python3
"""CLA-305: booster-leg counts, version 1.1 (follow-through on CLA-262).

STATUS: THIS MODULE HAS NOT BEEN EXECUTED. The runner that produced CLA-305
refused every python3 command, so the executed prototype is the set of jq
stage programs saved beside this file (stage1_vet_v11.jq,
stage4_ticket_budget_v11.jq, stage6_wave_alloc_replay.jq,
stage6_wave_alloc_forward.jq, stage6b_swap_candidates.jq). This file is a
line-by-line port of those programs, written against their saved outputs.
First step for whoever picks it up:

    python3 cla305_booster_counts_v11.py --selftest
    python3 tests/test_cla305_booster_counts_v11.py

Research and shadow use only. Standard library only. Reads JSON Lines files
passed by the caller; opens no database, no network connection, sends no RFQ
and places no order. It never grades anything: outcomes (`y`) are read only
when the caller supplies them, and forward rows always carry `misses: null`.

What changed from CLA-262 version 1
-----------------------------------
* Stage 1: moneyline and spread legs on one game share one unit
  (`GAME|margin`). Every leg also gets `var` (the underlying random
  variable), `dir` (+1 when the leg wins as that variable goes up, -1 when it
  wins as it goes down), `th` (threshold) and `unit_family`.
* Stage 4: two legs on the same variable are `nested` (same direction: the
  chance both hit is the smaller probability) or a `range` (opposite
  directions: the chance both hit is p_up + p_down - 1, floored at zero).
  The rho adjustment of CLA-214 is applied only across different stats of
  one player. Two line legs on different variables of one unit (two team
  totals, a full-game and a first-half leg) are counted as
  `pairs_unmeasured_line` and left at independence.
* Stage 6 (new): a wave allocator that deals safest rungs to tickets under a
  per-rung cap and an optional per-unit cap, and never offers a tighter rung
  (`switch_player`). The `drop_rung` policy exists for the replay comparison
  only and must not be used to build a ticket.
* Stage 6b (new): an ordered list of substitute players for a capped unit.
"""

import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(HERE, "tests")

PROP_STATS = [
    "PTS", "REB", "AST", "3PT", "PRA", "STL", "BLK", "STOCK", "2D", "3D",
    "GOAL", "FIRSTGOAL", "SOG", "SAVES", "PASSYDS", "PASSTDS", "PASSINT",
    "PASSCOMP", "PASSATT", "REC", "RECYDS", "RSHYDS", "RSHATT", "RRYDS", "TD",
    "FIRSTTD", "KS", "HITS", "TB", "HR", "OUTS", "HRR", "RBI", "SB",
]
MONTHS = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05",
    "JUN": "06", "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10",
    "NOV": "11", "DEC": "12",
}
SPORT_PREFIXES = (
    ("KXNCAAMB", "ncaab"),
    ("KXNCAAWB", None),      # women's college basketball is not a core sport
    ("KXNCAAF", "ncaaf"),
    ("KXNBA", "nba"),
    ("KXNHL", "nhl"),
    ("KXNFL", "nfl"),
    ("KXMLB", "mlb"),
)
YES_ONLY_SERIES = ["KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE"]
RHO = {"same_side": 0.12, "opp_side": -0.06}     # CLA-214, NBA props
FLOOR_90 = 0.8999
HASH_MOD = 1000003
REPLAY_POLICY_LABEL = {
    "switch_player": "switch",
    "switch_player_unit_cap2": "switch_ucap2",
    "drop_rung": "drop",
}

_TOK = re.compile(r"^([A-Z]*)([0-9.]*)")
_NUM = re.compile(r"^[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$")


# ---------------------------------------------------------------------------
# jq-compatible helpers
# ---------------------------------------------------------------------------

def jq_round(x):
    """jq `round`: half away from zero (Python's round is half to even)."""
    if x is None:
        return None
    ax = abs(x)
    fl = math.floor(ax)
    r = fl + 1 if (ax - fl) >= 0.5 else fl
    return r if x >= 0 else -r


def jq_key(v):
    """Sort key reproducing jq's ordering: null < false < true < numbers <
    strings < arrays < objects."""
    if v is None:
        return (0,)
    if v is False:
        return (1,)
    if v is True:
        return (2,)
    if isinstance(v, (int, float)):
        return (3, v)
    if isinstance(v, str):
        return (4, v)
    if isinstance(v, (list, tuple)):
        return (5, tuple(jq_key(x) for x in v))
    return (6, tuple(sorted((k, jq_key(val)) for k, val in v.items())))


def jq_sort_by(seq, keyf):
    """jq `sort_by(f)`: stable, ascending in jq order."""
    return sorted(seq, key=lambda r: jq_key(keyf(r)))


def jq_group_by(seq, keyf):
    """jq `group_by(f)`: groups in ascending key order, input order kept
    inside each group."""
    out = []
    for r in jq_sort_by(seq, keyf):
        k = jq_key(keyf(r))
        if out and out[-1][0] == k:
            out[-1][1].append(r)
        else:
            out.append((k, [r]))
    return [g for _, g in out]


def jq_unique(seq):
    """jq `unique`: sorted, duplicates removed."""
    out = []
    for v in sorted(seq, key=jq_key):
        if not out or jq_key(out[-1]) != jq_key(v):
            out.append(v)
    return out


def min_by_first(seq, keyf):
    """jq `min_by(f)`: the FIRST minimal element; None on an empty list."""
    best = None
    best_k = None
    for r in seq:
        k = jq_key(keyf(r))
        if best_k is None or k < best_k:
            best, best_k = r, k
    return best


def max_by_last(seq, keyf):
    """jq `max_by(f)`: the LAST maximal element; None on an empty list."""
    best = None
    best_k = None
    for r in seq:
        k = jq_key(keyf(r))
        if best_k is None or k >= best_k:
            best, best_k = r, k
    return best


def jq_add(seq):
    """jq `add` on numbers: left fold; None on an empty list."""
    acc = None
    for x in seq:
        acc = x if acc is None else acc + x
    return acc


def prodp(seq):
    """jq `reduce .[] as $x (1; . * $x)`."""
    acc = 1
    for x in seq:
        acc = acc * x
    return acc


def ascii_upcase(s):
    return "".join(chr(ord(c) - 32) if "a" <= c <= "z" else c for c in s)


def ascii_downcase(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def tonumber_or_none(s):
    """jq `tonumber? // null` for the tokens met here (plain decimals)."""
    if isinstance(s, bool):
        return None
    if isinstance(s, (int, float)):
        return s
    if not isinstance(s, str) or not _NUM.match(s):
        return None
    v = float(s)
    return int(v) if v.is_integer() else v


def clampp(x):
    if x < 0.01:
        return 0.01
    if x > 0.995:
        return 0.995
    return x


def hsh(s):
    """Deterministic tie-break hash: fold 7, x*31 + code point, mod 1000003."""
    h = 7
    for ch in s:
        h = (h * 31 + ord(ch)) % HASH_MOD
    return h


# ---------------------------------------------------------------------------
# Ticker keys (shared by stage 1 and stage 4)
# ---------------------------------------------------------------------------

def sport_of(series):
    for prefix, sport in SPORT_PREFIXES:
        if series.startswith(prefix):
            return sport, prefix
    return None, ""


def fam_of(base):
    if base in ("TOTAL", "TOTALPRECISE", "1HTOTAL", "1QTOTAL", "1PTOTAL"):
        return "game_total"
    if base in ("TEAMTOTAL", "1HTEAMTOTAL"):
        return "team_total"
    if base in ("SPREAD", "1HSPREAD", "1QSPREAD", "1PSPREAD", "WINMARGIN"):
        return "spread"
    if base in ("GAME", "1H", "1Q", "1P", "RACE"):
        return "moneyline"
    return "other"


def per_of(base):
    if base.startswith("1H"):
        return "1H"
    if base.startswith("1Q"):
        return "1Q"
    if base.startswith("1P"):
        return "1P"
    return "FG"


def band(a):
    if a < 0.7999:
        return "lt80"
    if a < 0.8499:
        return "80-84"
    if a < 0.8999:
        return "85-89"
    if a < 0.9499:
        return "90-94"
    if a < 0.9801:
        return "95-98"
    return "gt98"


def ticker_keys(ticker, side):
    """Keys of one leg from its ticker and side. Mirrors the head of `vet`
    (stage 1) and of `keys11` (stage 4)."""
    if not ticker:
        raise ValueError("empty ticker")
    s = ascii_upcase(ticker).split("-")
    series = s[0]
    sport, prefix = sport_of(series)
    fam = series[len(prefix):]
    prot = fam.endswith("PROT")
    base = fam[:-4] if prot else fam
    is_prop = base in PROP_STATS
    lf = fam_of(base)
    game = s[1] if len(s) > 1 else ""
    tok = s[2] if len(s) > 2 else ""
    sd = ascii_downcase(side)
    m = _TOK.match(tok)
    team, digits = m.group(1), m.group(2)
    if is_prop:
        uf = "player"
    elif lf in ("spread", "moneyline"):
        uf = "margin"
    else:
        uf = lf
    unit = game + "|" + (tok if is_prop else uf)
    if is_prop:
        ladder = unit + "|" + base + "|" + sd
    else:
        ladder = unit + "|" + base + "|" + team + "|" + sd
    per = per_of(base)
    if is_prop:
        var = unit + "|" + base
    elif uf == "margin":
        var = (unit + "|RACE|" + team) if base == "RACE" else (unit + "|" + per)
    elif uf == "game_total":
        var = unit + "|" + per
    elif uf == "team_total":
        var = unit + "|" + per + "|" + team
    else:
        var = unit + "|" + base + "|" + tok
    d0 = 1 if sd == "yes" else -1
    # Margin legs are oriented to the first team in the game code: a leg on
    # the second team is the mirror image. MLB game codes carry a four-digit
    # start time after the date (26SEP231905TBNYY); strip it before matching.
    if uf == "margin" and not re.sub(r"^[0-9]{4}", "", game[7:]).startswith(team):
        direction = -d0
    else:
        direction = d0
    if is_prop:
        th = tonumber_or_none(s[3] if len(s) > 3 else None)
    else:
        th = tonumber_or_none(digits)
    if is_prop:
        if sd == "yes":
            cls = "PROT_FLOOR_YES" if prot else "STD_PROP_YES"
        else:
            cls = "PROT_NO_TWIN" if prot else "PROP_CEILING_NO"
    elif lf in ("game_total", "team_total"):
        cls = "TAIL_TOTAL_NO" if sd == "no" else "TOTAL_FLOOR_YES"
    elif lf == "spread":
        cls = "ALT_SPREAD_NO" if sd == "no" else "SPREAD_YES"
    elif lf == "moneyline":
        cls = "MONEYLINE_YES" if sd == "yes" else "MONEYLINE_NO"
    else:
        cls = "OTHER"
    return {
        "tk": ascii_upcase(ticker), "sd": sd, "sport": sport, "series": series,
        "base": base, "prot": prot, "is_prop": is_prop, "lf": lf, "uf": uf,
        "game": game, "tok": tok, "team": team, "unit": unit, "ladder": ladder,
        "var": var, "dir": direction, "th": th, "cls": cls,
    }


# ---------------------------------------------------------------------------
# Stage 1 v1.1: vet one quote
# ---------------------------------------------------------------------------

def vet_v11(q):
    """q: {tk, sd, a, b, size (optional), state (optional)}. Returns the
    stage-1 v1.1 row (same fields as stage1_vet_v11.jq)."""
    k = ticker_keys(q["tk"], q["sd"])
    a = q.get("a")
    b = q.get("b")
    size = q.get("size")
    two = (b is not None) and (b > 0) and (a is not None)
    reasons = []
    if k["sport"] is None:
        reasons.append("non_core_sport")
    if not two:
        reasons.append("no_two_sided_quote")
    else:
        if a < 0.7999 or a > 0.9801:
            reasons.append("ask_outside_80_98")
        if (a - b) > 0.0401:
            reasons.append("width_over_4c")
    if size is not None and size < 5:
        reasons.append("size_under_5")
    if k["sd"] == "no" and k["series"] in YES_ONLY_SERIES:
        reasons.append("no_side_on_yes_only_event")
    if k["cls"] == "STD_PROP_YES":
        reasons.append("yes_prop_without_prot")
    if k["cls"] == "PROT_NO_TWIN":
        reasons.append("prot_no_twin")
    if k["cls"] == "OTHER":
        reasons.append("unknown_family")
    flags = []
    if size is None:
        flags.append("size_not_checked")
    if k["sport"] == "ncaab":
        flags.append("ncaab_gate_refuses")
    if k["cls"] == "PROT_FLOOR_YES" and a is not None and a < 0.9599:
        flags.append("prot_floor_below_96c")
    if k["cls"] == "PROP_CEILING_NO" and a is not None and a > 0.9701:
        flags.append("no_ceiling_98c_plus")
    game = k["game"]
    if len(game) >= 7:
        slate = "20" + game[0:2] + "-" + MONTHS.get(game[2:5], "00") + "-" + game[5:7]
    else:
        slate = None
    if a is None:
        p = None
    elif two:
        p = clampp((a + b) / 2)
    else:
        p = clampp(a - 0.01)
    st = q.get("state")
    return {
        "v": "1.1",
        "tk": k["tk"],
        "sd": k["sd"],
        "sport": k["sport"],
        "series": k["series"],
        "base": k["base"],
        "prot": k["prot"],
        "is_prop": k["is_prop"],
        "line_family": None if k["is_prop"] else k["lf"],
        "unit_family": k["uf"],
        "game": game,
        "slate": slate,
        "unit": k["unit"],
        "ladder": k["ladder"],
        "var": k["var"],
        "dir": k["dir"],
        "th": k["th"],
        "cls": k["cls"],
        "state": "pre" if (st is None or st is False) else st,
        "a": a,
        "b": b,
        "mid": ((a + b) / 2) if two else None,
        "w": (jq_round((a - b) * 100) / 100) if two else None,
        "p": p,
        "band": None if a is None else band(a),
        "ok": len(reasons) == 0,
        "reasons": reasons,
        "flags": flags,
    }


# ---------------------------------------------------------------------------
# Stage 4 v1.1: ticket count budget
# ---------------------------------------------------------------------------

def keys11(leg, use_mid_when_bid=False):
    """leg: {m, s, a, y (optional), b (optional)}."""
    k = ticker_keys(leg["m"], leg["s"])
    a = leg.get("a")
    b = leg.get("b")
    if use_mid_when_bid and b is not None and b > 0:
        p = clampp((a + b) / 2)        # extension; the jq stage has no bids
    else:
        p = clampp(a - 0.01)
    blocks = []
    if k["sport"] is None:
        blocks.append("non_core_sport")
    if k["is_prop"] and (not k["prot"]) and k["sd"] == "yes":
        blocks.append("yes_prop_without_prot")
    if k["is_prop"] and k["prot"] and k["sd"] == "no":
        blocks.append("prot_no_twin")
    return {
        "sport": k["sport"], "base": k["base"], "sd": k["sd"], "game": k["game"],
        "unit": k["unit"], "uf": k["uf"], "var": k["var"], "dir": k["dir"],
        "isprop": k["is_prop"], "lf": k["lf"], "a": a, "y": leg.get("y"), "p": p,
        "prot_yes": k["is_prop"] and k["prot"] and k["sd"] == "yes",
        "blocks": blocks,
    }


def ticket_budget_v11(legs, use_mid_when_bid=False):
    """Count budget for one ticket. Mirrors `budget11` in
    stage4_ticket_budget_v11.jq. Every leg needs an ask."""
    L = [keys11(x, use_mid_when_bid) for x in legs]
    p = [r["p"] for r in L]
    c = prodp(p)
    V = []
    for g in jq_group_by(L, lambda r: r["var"]):
        ups = [r["p"] for r in g if r["dir"] > 0]
        dns = [r["p"] for r in g if r["dir"] < 0]
        up = min(ups) if ups else None
        dn = min(dns) if dns else None
        nup, ndn = len(ups), len(dns)
        if up is not None and dn is not None:
            pv = max(0, up + dn - 1)
        elif up is not None:
            pv = up
        else:
            pv = dn
        V.append({
            "var": g[0]["var"], "unit": g[0]["unit"], "isprop": g[0]["isprop"],
            "uf": g[0]["uf"], "lfs": jq_unique([r["lf"] for r in g]),
            "up": up, "dn": dn, "nup": nup, "ndn": ndn, "pv": pv,
            "nested": (nup - 1 if nup > 1 else 0) + (ndn - 1 if ndn > 1 else 0),
            "rng": 1 if (up is not None and dn is not None) else 0,
        })
    reps = []
    for v in V:
        if not v["isprop"]:
            continue
        if v["up"] is not None:
            reps.append({"unit": v["unit"], "var": v["var"], "d": 1, "p": v["up"]})
        if v["dn"] is not None:
            reps.append({"unit": v["unit"], "var": v["var"], "d": -1, "p": v["dn"]})
    pairs = []
    for g in jq_group_by(reps, lambda r: r["unit"]):
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                if g[i]["var"] != g[j]["var"]:
                    pairs.append({
                        "t": "same_side" if g[i]["d"] == g[j]["d"] else "opp_side",
                        "pi": g[i]["p"], "pj": g[j]["p"],
                    })
    adj = prodp([
        1 + (RHO[x["t"]] * math.sqrt(x["pi"] * (1 - x["pi"]) * x["pj"] * (1 - x["pj"])))
        / (x["pi"] * x["pj"])
        for x in pairs
    ])
    unmeas = 0
    for g in jq_group_by([v for v in V if not v["isprop"]], lambda v: v["unit"]):
        unmeas += len(g) * (len(g) - 1) // 2
    em = jq_add([1 - x for x in p])
    stack = 0
    for g in jq_group_by(reps, lambda r: r["unit"]):
        for h in jq_group_by(g, lambda r: r["d"]):
            stack = max(stack, len(h))
    mlsp = any(
        v["uf"] == "margin" and ("spread" in v["lfs"]) and ("moneyline" in v["lfs"])
        for v in V
    )
    # Display line only: two margin legs of one game pointing the same way is
    # the pattern the production gate CoS-104 / BP-90 refuses. The gate covers
    # GAME and SPREAD series; this count also takes RACE and WINMARGIN.
    cos_n = {}
    for r in L:
        if r["uf"] == "margin":
            cos_n[(r["unit"], r["dir"])] = cos_n.get((r["unit"], r["dir"]), 0) + 1
    cos = any(n >= 2 for n in cos_n.values())
    advisories = []
    if em > 3:
        advisories.append("exp_miss_gt_3")
    elif em > 1.68:
        advisories.append("exp_miss_gt_1.68")
    if any(v["rng"] == 1 for v in V):
        advisories.append("range_pair")
    if any(v["nested"] > 0 for v in V):
        advisories.append("nested_redundant_leg")
    if any(x["t"] == "opp_side" for x in pairs):
        advisories.append("yes_floor_with_no_ceiling_same_player")
    if stack >= 3:
        advisories.append("same_side_stack_ge_3")
    if mlsp:
        advisories.append("moneyline_with_spread_same_game")
    if cos:
        advisories.append("gate_cos104_same_side_game_line_stack")
    if unmeas > 0:
        advisories.append("unmeasured_line_pair")
    if any(r["prot_yes"] and r["a"] < 0.9599 for r in L):
        advisories.append("prot_floor_below_96c")
    blocks = [b for r in L for b in r["blocks"]]
    if any(v["rng"] == 1 and (v["up"] + v["dn"]) <= 1 for v in V):
        blocks.append("contradictory_pair")
    graded = all(r["y"] is not None for r in L)
    if graded:
        misses = jq_add([1 - r["y"] for r in L])
        unit_misses = len([
            g for g in jq_group_by(L, lambda r: r["unit"])
            if any(r["y"] == 0 for r in g)
        ])
    else:
        misses = None
        unit_misses = None
    return {
        "n_legs": len(L),
        "n_units": len(jq_unique([r["unit"] for r in L])),
        "n_vars": len(V),
        "n_games": len(jq_unique([r["game"] for r in L])),
        "n_band_80_98": len([r for r in L if r["a"] >= 0.7999 and r["a"] <= 0.9801]),
        "n_95_plus": len([r for r in L if r["a"] >= 0.9499]),
        "n_prot_yes": len([r for r in L if r["prot_yes"]]),
        "n_prot_floor_below_96c": len([r for r in L if r["prot_yes"] and r["a"] < 0.9599]),
        "p_source": "ask_minus_1c",
        "exp_miss": em,
        "exp_miss_ask": jq_add([1 - r["a"] for r in L]),
        "p_clean_indep": c,
        "p_le1_indep": c * (1 + jq_add([(1 - x) / x for x in p])),
        "p_clean_pair": prodp([v["pv"] for v in V]) * adj,
        "p_clean_ask": prodp([clampp(r["a"]) for r in L]),
        "pairs_nested": jq_add([v["nested"] for v in V]),
        "pairs_range": jq_add([v["rng"] for v in V]),
        "pairs_same_side": len([x for x in pairs if x["t"] == "same_side"]),
        "pairs_opp_side": len([x for x in pairs if x["t"] == "opp_side"]),
        "pairs_unmeasured_line": unmeas,
        "max_same_side_legs_on_unit": stack,
        "posted_mult_at_ask": 1 / prodp([r["a"] for r in L]),
        "advisories": advisories,
        "rule_blocks": jq_unique(blocks),
        "misses": misses,
        "unit_misses": unit_misses,
    }


def ticket_budget_rows(rows, use_mid_when_bid=False):
    """Wrapper of stage 4: rows are ticket-legs {tk, tag, ld, stake, sp, m, s,
    a, y}. Tickets with an unpriced leg or a women's college basketball leg
    are skipped, as in the jq."""
    out = []
    for g in jq_group_by(rows, lambda r: r.get("tk")):
        if not all(r.get("a") is not None and r.get("sp") != "cwbb" for r in g):
            continue
        h = g[0]
        row = ticket_budget_v11(g, use_mid_when_bid)
        if use_mid_when_bid and any(r.get("b") for r in g):
            row["p_source"] = "mid_when_bid"
        row.update({
            "schema": "cla305_ticket_budget_v1_1",
            "ticket": h.get("tk"),
            "ticket_tag": h.get("tag"),
            "slate_date": h.get("ld"),
            "stake_usd": h.get("stake"),
        })
        out.append(row)
    return out


# ---------------------------------------------------------------------------
# Stage 6: wave allocator
# ---------------------------------------------------------------------------

def _ladders(rows):
    """Ladders of one slate, sport and class: each a list of rungs, safest
    first (highest mid, ties by ticker), with `rr` = rung rank."""
    slim = [{
        "tk": r["tk"], "unit": r["unit"], "ladder": r["ladder"], "mid": r["mid"],
        "p": r["p"], "a": r["a"], "y": r.get("y"), "tbk": hsh(r["tk"]),
    } for r in rows]
    out = []
    for g in jq_group_by(slim, lambda r: r["ladder"]):
        rungs = jq_sort_by(g, lambda r: [0 - r["mid"], r["tk"]])
        out.append([dict(r, rr=i + 1) for i, r in enumerate(rungs)])
    return out


def _order(safe, tie_break):
    if tie_break == "tk":
        return jq_sort_by(safe, lambda r: [0 - r["mid"], r["tk"]])
    if tie_break == "tkd":
        return list(reversed(jq_sort_by(safe, lambda r: [r["mid"], r["tk"]])))
    return jq_sort_by(safe, lambda r: [0 - r["mid"], r["tbk"], r["tk"]])


def deal(cands, T, L, cap, ucap):
    """Deal candidates to T tickets of at most L legs. Each candidate (one
    rung) goes on at most `cap` tickets, each unit on at most `ucap` tickets
    and at most once per ticket. Copy k of candidate j starts looking at
    ticket (j + k * (1 + j // T)) % T, and goes to the least-loaded eligible
    ticket nearest after that start. Without the rotating start, copies one
    and two always land on the same pair and tickets come out in duplicate."""
    tickets = [{"legs": [], "u": {}} for _ in range(T)]
    uc = {}
    for j, c in enumerate(cands):
        unit = c["unit"]
        for k in range(cap):
            s0 = (j + k * (1 + j // T)) % T
            if uc.get(unit, 0) >= ucap:
                continue
            elig = [
                i for i in range(T)
                if len(tickets[i]["legs"]) < L and tickets[i]["u"].get(unit) is not True
            ]
            if not elig:
                continue
            i = min_by_first(elig, lambda i: [len(tickets[i]["legs"]), (i - s0 + T) % T])
            tickets[i]["legs"].append(c)
            tickets[i]["u"][unit] = True
            uc[unit] = uc.get(unit, 0) + 1
    return [t["legs"] for t in tickets]


def wave_alloc(rows, T=10, L=10, rung_cap=2, unit_cap=None, policy="switch_player",
               tie_break="hash", floor=FLOOR_90):
    """Allocate one wave. `rows` are eligible stage-1 rows of ONE slate, sport
    and class (the caller filters on `ok`, `cls`, `sport`).

    policy:
      switch_player            safest rungs only; a capped rung is replaced by
                               another player (standing rule)
      switch_player_unit_cap2  the same, and no unit on more than two tickets
      drop_rung                REPLAY COMPARATOR ONLY: after a ladder's safest
                               rung is capped its next rung is offered
    """
    if policy not in REPLAY_POLICY_LABEL:
        raise ValueError("unknown policy " + str(policy))
    if unit_cap is None:
        ucap = 2 if policy == "switch_player_unit_cap2" else 9999
    else:
        ucap = unit_cap
    LD = _ladders(rows)
    LM = {l[0]["ladder"]: l for l in LD}
    safe = [l[0] for l in LD if l[0]["mid"] >= floor]
    csw = _order(safe, tie_break)
    if policy == "drop_rung":
        cands = [r for s in csw for r in LM[s["ladder"]]]
    else:
        cands = csw
    return {
        "tickets": deal(cands, T, L, rung_cap, ucap),
        "ladders": LD, "csw": csw, "ucap": ucap, "T": T, "L": L,
        "rung_cap": rung_cap, "policy": policy, "tie_break": tie_break,
    }


def wave_meta(alloc, slate, sport, cls="PROP_CEILING_NO", asof=None):
    """`cla305_wave_meta_v1` row for one allocation."""
    T, L, cap, ucap = alloc["T"], alloc["L"], alloc["rung_cap"], alloc["ucap"]
    csw = alloc["csw"]
    TL = alloc["tickets"]
    lpu = [len(g) for g in jq_group_by(csw, lambda r: r["unit"])]
    all_legs = [x for t in TL for x in t]
    placed = jq_add([len(t) for t in TL])
    per_unit = [len(g) for g in jq_group_by(all_legs, lambda r: r["unit"])]
    return {
        "schema": "cla305_wave_meta_v1",
        "asof": asof,
        "slate": slate,
        "sport": sport,
        "cls": cls,
        "policy": alloc["policy"],
        "tie_break": alloc["tie_break"],
        "T": T,
        "L": L,
        "rung_cap": cap,
        "unit_cap": None if ucap > 100 else ucap,
        "slots_needed": T * L,
        "safest_rungs_90": len(csw),
        "units_90": len(lpu),
        "slots_rung_cap": cap * len(csw),
        "slots_unit_cap": jq_add([min(T, ucap, cap * n) for n in lpu]),
        "legs_placed": placed,
        "short_legs": T * L - placed,
        "fits": placed == T * L,
        "units_used": len(jq_unique([x["unit"] for x in all_legs])),
        "max_tickets_per_unit": max(per_unit) if per_unit else None,
        "tighter_rungs_used": len([x for x in all_legs if x["rr"] > 1]),
        # Counts every eligible rung of rank 2+ on the slate, on any ladder.
        "tighter_rungs_not_offered": jq_add([len(l) - 1 for l in alloc["ladders"]]),
        "exp_clean_tickets": jq_add([prodp([x["p"] for x in t]) for t in TL if len(t) > 0]),
        "exp_miss_total": jq_add([1 - x["p"] for x in all_legs]),
        "graded": False,
    }


def wave_ticket_rows(alloc, slate, sport, cls="PROP_CEILING_NO", asof=None):
    """`cla305_wave_alloc_v1` rows. `misses` is always null: this module does
    not grade."""
    out = []
    L = alloc["L"]
    for ix, legs in enumerate(alloc["tickets"]):
        if not legs:
            continue
        pc = prodp([x["p"] for x in legs])
        out.append({
            "schema": "cla305_wave_alloc_v1",
            "asof": asof,
            "slate": slate,
            "sport": sport,
            "cls": cls,
            "policy": alloc["policy"],
            "tie_break": alloc["tie_break"],
            "ticket_ix": ix,
            "n_legs": len(legs),
            "short_legs": L - len(legs),
            "exp_miss": jq_add([1 - x["p"] for x in legs]),
            "p_clean_indep": pc,
            "p_le1_indep": pc * (1 + jq_add([(1 - x["p"]) / x["p"] for x in legs])),
            "posted_mult_at_ask": 1 / prodp([x["a"] for x in legs]),
            "n_tighter_rungs": len([x for x in legs if x["rr"] > 1]),
            "legs": [{
                "ticker": x["tk"], "unit_key": x["unit"], "ladder_key": x["ladder"],
                "rung_rank": x["rr"], "p_count": x["p"], "ask": x["a"],
            } for x in legs],
            "misses": None,
        })
    return out


def _wave_pool(rows, need_outcome):
    return [
        r for r in rows
        if r.get("ok") and r.get("cls") == "PROP_CEILING_NO"
        and r.get("sport") in ("nba", "nhl")
        and (not need_outcome or r.get("y") is not None)
    ]


def forward_rows(rows, asof=None, T=10, L=10, cap=2, slate_field="d", floor=FLOOR_90):
    """Mirror of stage6_wave_alloc_forward.jq: per slate and sport, a meta row
    then ticket rows, for the two switch policies. Never emits `drop_rung`."""
    out = []
    for g in jq_group_by(_wave_pool(rows, False),
                         lambda r: [r.get(slate_field), r.get("sport")]):
        slate, sport = g[0].get(slate_field), g[0].get("sport")
        for policy in ("switch_player", "switch_player_unit_cap2"):
            al = wave_alloc(g, T, L, cap, None, policy, "hash", floor)
            out.append(wave_meta(al, slate, sport, asof=asof))
            out.extend(wave_ticket_rows(al, slate, sport, asof=asof))
    return out


def replay_rows(rows, tie_breaks=("tk", "tkd", "hash"), shapes=((10, 10), (10, 20)),
                cap=2, floor=FLOOR_90):
    """Mirror of stage6_wave_alloc_replay.jq on GRADED history only (rows
    without an outcome are dropped before allocation). Emits the compact
    replay row: d, sport, pol, tb, T, L, ix, n, em, miss, tight, mult, pc,
    legs."""
    out = []
    for g in jq_group_by(_wave_pool(rows, True), lambda r: [r.get("d"), r.get("sport")]):
        for tb in tie_breaks:
            for (T, L) in shapes:
                for policy in ("switch_player", "switch_player_unit_cap2", "drop_rung"):
                    al = wave_alloc(g, T, L, cap, None, policy, tb, floor)
                    for ix, legs in enumerate(al["tickets"]):
                        if not legs:
                            continue
                        out.append({
                            "d": g[0].get("d"), "sport": g[0].get("sport"),
                            "pol": REPLAY_POLICY_LABEL[policy], "tb": tb,
                            "T": T, "L": L, "ix": ix, "n": len(legs),
                            "em": jq_add([1 - x["p"] for x in legs]),
                            "miss": jq_add([1 - x["y"] for x in legs]),
                            "tight": len([x for x in legs if x["rr"] > 1]),
                            "mult": 1 / prodp([x["a"] for x in legs]),
                            "pc": prodp([x["p"] for x in legs]),
                            "legs": [{"tk": x["tk"], "u": x["unit"], "rr": x["rr"],
                                      "p": x["p"], "a": x["a"], "y": x["y"]} for x in legs],
                        })
    return out


def replay_summary(replay):
    """Aggregate replay rows by (sport, L, pol, tb)."""
    out = {}
    for r in replay:
        k = (r["sport"], r["L"], r["pol"], r["tb"])
        s = out.setdefault(k, {"tickets": 0, "legs": 0, "hits": 0, "tight": 0,
                               "clean": 0, "le1": 0})
        s["tickets"] += 1
        s["legs"] += r["n"]
        s["hits"] += r["n"] - r["miss"]
        s["tight"] += r["tight"]
        s["clean"] += 1 if r["miss"] == 0 else 0
        s["le1"] += 1 if r["miss"] <= 1 else 0
    for s in out.values():
        s["hit"] = s["hits"] / s["legs"] if s["legs"] else None
    return out


# ---------------------------------------------------------------------------
# Stage 6b: substitutes for a capped unit
# ---------------------------------------------------------------------------

def swap_candidates_v11(rows, capped_unit, used_units=(), exposure=None):
    """Ordered substitutes for `capped_unit`: one row per OTHER unit of the
    same sport and class (its best safest rung), never a rung of rank 2+,
    never a unit in `used_units`. Order: distance in mid rounded to half a
    cent, then tickets the unit already sits on in this wave (`exposure`),
    then the ticker hash, then the ticker. Mirrors stage6b_swap_candidates.jq.

    Note: the capped unit's sport and class are taken from its best-mid
    eligible row. Pass rows of one class if the unit has several."""
    exposure = exposure or {}
    used = list(used_units)
    ok = [r for r in rows if r.get("ok")]
    me = max_by_last([r for r in ok if r["unit"] == capped_unit], lambda r: r["mid"])
    if me is None:
        return []
    pool = [
        r for r in ok
        if r["sport"] == me["sport"] and r["cls"] == me["cls"]
        and r["unit"] != capped_unit and r["unit"] not in used
    ]
    safest = [jq_sort_by(g, lambda r: [0 - r["mid"], r["tk"]])[0]
              for g in jq_group_by(pool, lambda r: r["ladder"])]
    best = [max_by_last(g, lambda r: r["mid"])
            for g in jq_group_by(safest, lambda r: r["unit"])]
    dec = [dict(r,
                _dist=jq_round(abs(r["mid"] - me["mid"]) * 200) / 200,
                _expo=exposure.get(r["unit"]) or 0,
                _h=hsh(r["tk"])) for r in best]
    dec = jq_sort_by(dec, lambda r: [r["_dist"], r["_expo"], r["_h"], r["tk"]])
    return [{
        "schema": "cla305_swap_candidate_v1",
        "capped_unit": capped_unit,
        "capped_best_mid": me["mid"],
        "rank": i + 1,
        "ticker": r["tk"],
        "side": r["sd"],
        "unit_key": r["unit"],
        "ladder_key": r["ladder"],
        "mid": r["mid"],
        "ask": r["a"],
        "mid_distance": r["_dist"],
        "unit_tickets_in_wave": r["_expo"],
        "rung_rank": 1,
    } for i, r in enumerate(dec)]


# ---------------------------------------------------------------------------
# Files, comparison, self-test
# ---------------------------------------------------------------------------

def read_jsonl(path):
    out = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def close(a, b, tol=1e-9):
    """Deep equality with a relative tolerance on numbers; 10 equals 10.0."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol * max(1.0, abs(a), abs(b))
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a.keys()) == set(b.keys()) and all(close(a[k], b[k], tol) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    return a == b


def diff_keys(a, b, tol=1e-9):
    """Keys on which two rows differ (for error messages)."""
    keys = sorted(set(a.keys()) | set(b.keys()))
    return [k for k in keys if not close(a.get(k, "<missing>"), b.get(k, "<missing>"), tol)]


def selftest():
    """Compare the port with the executed jq outputs saved under tests/."""
    fails = []

    def check(name, got, exp):
        if len(got) != len(exp):
            fails.append("%s: %d rows, expected %d" % (name, len(got), len(exp)))
            return
        for i, (g, e) in enumerate(zip(got, exp)):
            if not close(g, e):
                fails.append("%s row %d differs on %s" % (name, i, diff_keys(g, e)))

    quotes = read_jsonl(os.path.join(TESTS, "fixture_quotes_v11.jsonl"))
    exp_vet = read_jsonl(os.path.join(TESTS, "fixture_expected_vet_v11.jsonl"))
    check("stage1", [vet_v11(q) for q in quotes], exp_vet)

    tl = read_jsonl(os.path.join(TESTS, "fixture_tickets_v11.jsonl"))
    exp_tk = read_jsonl(os.path.join(TESTS, "fixture_expected_tickets_v11.jsonl"))
    check("stage4", ticket_budget_rows(tl), exp_tk)

    exp_sw = read_jsonl(os.path.join(TESTS, "fixture_expected_swap_v11.jsonl"))
    check("stage6b", swap_candidates_v11(exp_vet, "26DEC26DETCHI|DETATHOMPSON9"), exp_sw)

    alloc_path = os.path.join(TESTS, "fixture_expected_alloc_v11.jsonl")
    if os.path.exists(alloc_path):
        exp_al = read_jsonl(alloc_path)
        check("stage6", forward_rows(exp_vet, asof=None, T=3, L=2, cap=2,
                                     slate_field="slate"), exp_al)

    if fails:
        print("SELFTEST FAILED")
        for f in fails:
            print("  " + f)
        return 1
    print("SELFTEST OK")
    return 0


def main(argv):
    if len(argv) >= 2 and argv[1] == "--selftest":
        return selftest()
    if len(argv) >= 3 and argv[1] == "--replay":
        summ = replay_summary(replay_rows(read_jsonl(argv[2])))
        for k in sorted(summ, key=lambda k: jq_key(list(k))):
            print(json.dumps({"key": list(k), **summ[k]}))
        return 0
    if len(argv) >= 3 and argv[1] == "--tickets":
        for row in ticket_budget_rows(read_jsonl(argv[2])):
            print(json.dumps(row))
        return 0
    if len(argv) >= 3 and argv[1] == "--forward":
        asof = argv[3] if len(argv) >= 4 else None
        for row in forward_rows(read_jsonl(argv[2]), asof=asof):
            print(json.dumps(row))
        return 0
    print("usage: cla305_booster_counts_v11.py --selftest | --replay PANEL.jsonl | "
          "--tickets TICKET_LEGS.jsonl | --forward LEGS.jsonl [ASOF]")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
