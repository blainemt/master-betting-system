#!/usr/bin/env python3
"""CLA-269 prototype: all-sport booster engine (GB-145 section 4) as shadow logic.

SHADOW / RESEARCH ONLY. Pure functions over quote dicts and JSONL extracts.
No network, no database, no orders, no RFQs. Nothing is written unless the caller
redirects stdout.

STATUS: NOT EXECUTED. In the CLA-269 session (2026-12-27) the runner refused every
python3 invocation (`python3 -c "print(1)"` was tried twice and refused both times).
Every number in the report came from the inline jq stages saved beside this file
(stage1_score.jq ... stage5_dabble16.jq). This file is a line-for-line port of those
stages; it and tests/test_cla269_booster_engine.py still need one run on a machine
where Python is allowed. Until then treat the jq stages as the reference.

Stages
  vet(q)                    CLA-262 stage 1 (ticker keys, class, mid); input to score()
  score(row)                stage 1: module, engine probability, tier, blocks, monitors
                            schema cla269.booster_engine.leg.v1
  prot_haircut_state(legs)  walk-forward haircut for protected YES floors under 96c
  pool(legs, cfg)           stage 2a: safest rung per ladder, one leg per unit, ranked
  assemble(pool, cfg)       stage 2b: least-loaded ticket assembly under a miss budget
  ticket_row(...)           stage 2c: one row per ticket
                            schema cla269.booster_engine.ticket.v1
  build_slate(legs, cfg)    stage 2 for one slate; build(legs, cfgs) for many slates
  audit_leg(tk, sd, ask)    stage 3: ask-only scoring of a leg on an existing ticket
  audit_ticket(legs)        stage 4: pre-bet audit verdict for one ticket
                            schema cla269.booster_engine.audit.v1
  dabble16_select(cands)    stage 5: exactly 16 legs or a block
                            schema cla269.booster_engine.dabble16.v1

Usage
  python3 cla269_booster_engine.py --selftest
  python3 cla269_booster_engine.py --score quotes.jsonl     # raw quotes or vetted rows
  python3 cla269_booster_engine.py --build scored.jsonl     # LIVE_K1 and LIVE_K5 tickets
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
from collections import defaultdict
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- constants (the 0.0001 tolerances are the jq literals; keep them identical) ----
# Evidence is in the CLA-269 report, section 7 (backtests), unless another brief is named.
PROT_HAIRCUT = 0.06        # protected YES floors asked under 96c: ask minus hit rate was 6.02c on
#                            575 unique pre-tip legs (Dec 21-26); walk-forward value 5.3c to 6.4c.
PROT_CORE_ASK = 0.9599     # protected YES at 96c or more fills a 90%+ slot: 77 of 77 hit (CLA-210: 88 of 88).
CORE_ASK_LO = 0.8999       # core band for team tails and NO ceilings: ask 90c..97c, where the mid
CORE_ASK_HI = 0.9701       #   was calibrated within one point (3,779 Kalshi-scope legs, +0.65 pp, SE 0.47).
WATCH_ASK_HI = 0.9801      # ask 98c is a watch tier: 94.3% against a 96.8% mid on 265 legs (-2.4 pp, SE 1.1).
BAND_LO = 0.7999           # below 80c a leg is not a booster.
MAX_WIDTH = 0.0501         # quote width cap, 5c (CLA-125 and CLA-210: wide quotes fake edges).
MAKER_DROPOUT_ASK = 0.9899  # GB-145 finding 3: a 99-100c leg can drive the best maker away.
MIN_SIZE = 5               # displayed contracts (checked by vet when size is given).
MISS_BUDGET_CLEAN = 0.69   # expected misses at which P(no miss) is about one half (exp(-0.69)).
MISS_BUDGET_SAFE = 0.357   # expected misses at which P(no miss) is about 0.70.
MISS_BUDGET_ONE_MISS = 1.68  # expected misses at which P(at most one miss) is about one half.
COPY_CAP = 1               # tickets per slate that may hold one leg: cap 1 gave 0 of 17 slates with
#                            no clean ticket, cap 4 gave 5 of 17 (dispersion 1.8 against 4.1).
RFQ_CREDIT_SLOPE = 0.97    # CLA-176: ln(quote) on ln(posted) below 20x posted.
STAKE_DOLLARS = 5          # shadow stake per ticket, dollars.
DABBLE_LEGS = 16           # standing rule: a Dabble slip is exactly 16 legs.
DABBLE_MAX_PER_EVENT = 4   # proposed, not fitted.

SPORT_PREFIX = (("KXNCAAMB", "ncaab"), ("KXNCAAWB", None), ("KXNCAAF", "ncaaf"), ("KXNBA", "nba"),
                ("KXNHL", "nhl"), ("KXNFL", "nfl"), ("KXMLB", "mlb"))
YES_ONLY = ("KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE")
PROPS = ("PTS", "REB", "AST", "3PT", "PRA", "STL", "BLK", "STOCK", "2D", "3D", "GOAL", "FIRSTGOAL", "SOG",
         "SAVES", "PASSYDS", "PASSTDS", "PASSINT", "PASSCOMP", "PASSATT", "REC", "RECYDS", "RSHYDS",
         "RSHATT", "RRYDS", "TD", "FIRSTTD", "KS", "HITS", "TB", "HR", "OUTS", "HRR", "RBI", "SB")
FAMILY = {"TOTAL": "game_total", "TOTALPRECISE": "game_total", "1HTOTAL": "game_total", "1QTOTAL": "game_total",
          "1PTOTAL": "game_total", "TEAMTOTAL": "team_total", "1HTEAMTOTAL": "team_total", "SPREAD": "spread",
          "1HSPREAD": "spread", "1QSPREAD": "spread", "1PSPREAD": "spread", "WINMARGIN": "spread",
          "GAME": "moneyline", "1H": "moneyline", "1Q": "moneyline", "1P": "moneyline", "RACE": "moneyline"}
MON = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06", "JUL": "07", "AUG": "08",
       "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}

_BASE = dict(T=8, L=16, minlegs=4)
CONFIGS: Dict[str, dict] = {
    "K1": dict(_BASE, id="K1", scope="kalshi", rank="kappa", B=0.69, C=1, graded=True),
    "K2": dict(_BASE, id="K2", scope="kalshi", rank="p", B=0.69, C=1, graded=True),
    "K3": dict(_BASE, id="K3", scope="kalshi", rank="kappa", B=0.69, C=4, graded=True),
    "K6": dict(_BASE, id="K6", scope="kalshi", rank="kappa", B=0.69, C=2, graded=True),
    "K4": dict(_BASE, id="K4", scope="kalshi", rank="kappa", B=1.68, C=1, graded=True),
    "K5": dict(_BASE, id="K5", scope="kalshi", rank="kappa", B=0.357, C=1, graded=True),
    "N1": dict(_BASE, id="N1", scope="ncaab", rank="kappa", B=0.69, C=1, graded=True),
    "N2": dict(_BASE, id="N2", scope="ncaab", rank="p", B=0.69, C=1, graded=True),
    "LIVE_K1": dict(_BASE, id="LIVE_K1", scope="kalshi", rank="kappa", B=0.69, C=1, graded=False),
    "LIVE_K5": dict(_BASE, id="LIVE_K5", scope="kalshi", rank="kappa", B=0.357, C=1, graded=False),
}
REPLAY_ORDER = ("K1", "K2", "K3", "K6", "K4", "K5", "N1", "N2")   # order of the jq config list
LIVE_ORDER = ("LIVE_K1", "LIVE_K5")


# ---- jq-compatible helpers ----
def jq_round(x: float) -> float:
    """jq round(): nearest integer, halves away from zero (C round)."""
    if x < 0:
        return -jq_round(-x)
    f = math.floor(x)
    return float(f + 1) if (x - f) >= 0.5 else float(f)


def r3(x: float) -> float:
    return jq_round(x * 1000) / 1000


def r4(x: float) -> float:
    return jq_round(x * 10000) / 10000


def alt(v: Any, default: Any = None) -> Any:
    """jq `v // default`: only null and false count as missing, so an outcome of 0 stays 0."""
    return default if (v is None or v is False) else v


def _sk(k: Any) -> Any:
    """Sort key with the jq type order null < false < true < number < string, through tuples."""
    if isinstance(k, tuple):
        return tuple(_sk(x) for x in k)
    if k is None:
        return (0, 0)
    if k is False:
        return (1, 0)
    if k is True:
        return (2, 0)
    if isinstance(k, (int, float)):
        return (3, k)
    return (4, str(k))


def group_by(rows: Iterable[Any], key: Callable[[Any], Any]) -> List[List[Any]]:
    """jq group_by: groups sorted by key, members in input order."""
    g = defaultdict(list)
    for r in rows:
        g[key(r)].append(r)
    return [g[k] for k in sorted(g, key=_sk)]


def sort_by(rows: Iterable[Any], key: Callable[[Any], Any]) -> List[Any]:
    """jq sort_by: stable, keys compared element-wise."""
    return sorted(rows, key=lambda r: _sk(key(r)))


def clampp(p: float) -> float:
    return 0.01 if p < 0.01 else 0.995 if p > 0.995 else p


def band_of(a: float) -> str:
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


# ---- stage 0: CLA-262 vet (copied from CLA-262_scripts/cla262_booster_counts.py) ----
def parse_keys(ticker: str, side: str) -> dict:
    s = str(ticker).upper().split("-")
    ser = s[0]
    sport, prefix = None, ""
    for pfx, sp in SPORT_PREFIX:
        if ser.startswith(pfx):
            sport, prefix = sp, pfx
            break
    fam = ser[len(prefix):]
    prot = fam.endswith("PROT")
    base = fam[:-4] if prot else fam
    is_prop = base in PROPS
    lf = FAMILY.get(base, "other")
    game = s[1] if len(s) > 1 else ""
    tok = s[2] if len(s) > 2 else ""
    sd = str(side).lower()
    unit = f"{game}|{tok}" if is_prop else f"{game}|{lf}"
    if is_prop:
        ladder = f"{unit}|{base}|{sd}"
    else:
        ladder = f"{unit}|{base}|{re.match(r'[A-Z]*', tok).group(0)}|{sd}"
    if is_prop:
        cls = (("PROT_FLOOR_YES" if prot else "STD_PROP_YES") if sd == "yes"
               else ("PROT_NO_TWIN" if prot else "PROP_CEILING_NO"))
    elif lf in ("game_total", "team_total"):
        cls = "TAIL_TOTAL_NO" if sd == "no" else "TOTAL_FLOOR_YES"
    elif lf == "spread":
        cls = "ALT_SPREAD_NO" if sd == "no" else "SPREAD_YES"
    elif lf == "moneyline":
        cls = "MONEYLINE_YES" if sd == "yes" else "MONEYLINE_NO"
    else:
        cls = "OTHER"
    slate = None
    if len(game) >= 7:
        slate = "20" + game[0:2] + "-" + MON.get(game[2:5], "00") + "-" + game[5:7]
    return dict(tk=str(ticker).upper(), sd=sd, sport=sport, series=ser, base=base, prot=prot, is_prop=is_prop,
                line_family=None if is_prop else lf, game=game, slate=slate, unit=unit, ladder=ladder, cls=cls)


def vet(q: Mapping[str, Any]) -> dict:
    """q: {tk|ticker, sd|side, a|ask, b|bid, size?, state?}. Returns the CLA-262 stage-1 row."""
    tk = q["tk"] if "tk" in q else q["ticker"]
    sd = q["sd"] if "sd" in q else q["side"]
    a = q["a"] if "a" in q else q.get("ask")
    b = q["b"] if "b" in q else q.get("bid")
    size = q.get("size")
    k = parse_keys(tk, sd)
    two = b is not None and b > 0 and a is not None
    rs = []
    if k["sport"] is None:
        rs.append("non_core_sport")
    if not two:
        rs.append("no_two_sided_quote")
    else:
        if a < 0.7999 or a > 0.9801:
            rs.append("ask_outside_80_98")
        if (a - b) > 0.0401:
            rs.append("width_over_4c")
    if size is not None and size < MIN_SIZE:
        rs.append("size_under_5")
    if k["sd"] == "no" and k["series"] in YES_ONLY:
        rs.append("no_side_on_yes_only_event")
    if k["cls"] == "STD_PROP_YES":
        rs.append("yes_prop_without_prot")
    if k["cls"] == "PROT_NO_TWIN":
        rs.append("prot_no_twin")
    if k["cls"] == "OTHER":
        rs.append("unknown_family")
    fl = []
    if size is None:
        fl.append("size_not_checked")
    if k["sport"] == "ncaab":
        fl.append("ncaab_gate_refuses")
    if k["cls"] == "PROT_FLOOR_YES" and a is not None and a < 0.9599:
        fl.append("prot_floor_below_96c")
    if k["cls"] == "PROP_CEILING_NO" and a is not None and a > 0.9701:
        fl.append("no_ceiling_98c_plus")
    row = dict(k)
    row.update(
        state=q.get("state") or "pre", a=a, b=b,
        mid=((a + b) / 2) if two else None,
        w=(jq_round((a - b) * 100) / 100) if two else None,
        p=None if a is None else (clampp((a + b) / 2) if two else clampp(a - 0.01)),
        band=None if a is None else band_of(a),
        ok=(len(rs) == 0), reasons=rs, flags=fl)
    return row


# ---- stage 1: score ----
def modof(cls: Optional[str]) -> str:
    if cls == "PROP_CEILING_NO":
        return "M2_no_ceiling"
    if cls in ("TAIL_TOTAL_NO", "TOTAL_FLOOR_YES", "ALT_SPREAD_NO"):
        return "M1_team_tail"
    if cls == "PROT_FLOOR_YES":
        return "M6_prot_floor"
    return "none"


def ukey(r: Mapping[str, Any]) -> Optional[str]:
    """Independence unit. Spread, win margin and moneyline on one game share the unit `margin`."""
    if r.get("is_prop"):
        return r.get("unit")
    lf = r.get("line_family")
    game = r.get("game") or ""
    if lf in ("spread", "moneyline"):
        return game + "|margin"
    if lf == "team_total":
        parts = str(r.get("ladder") or "").split("|")
        return game + "|team_total|" + (parts[3] if len(parts) > 3 else "")
    return game + "|" + (lf if lf else "other")


def score(r: Mapping[str, Any], prot_haircut: float = PROT_HAIRCUT) -> dict:
    """r: a vet() row (optionally with d, y, pl, th, source, ask_only). Returns the leg shadow row."""
    m = modof(r.get("cls"))
    a, b = r.get("a"), r.get("b")
    ao = (r.get("ask_only") is True) and b is None and a is not None
    w = (a - b) if (a is not None and b is not None and b > 0) else None
    if a is None:
        p = None
    elif m == "M6_prot_floor" and a < PROT_CORE_ASK:
        p = max(a - prot_haircut, 0.01)
    elif w is not None:
        p = (a + b) / 2
    elif m == "M6_prot_floor" or ao:
        p = a - 0.01
    else:
        p = None
    reasons = alt(r.get("reasons"), [])
    flags = alt(r.get("flags"), [])

    blk: List[str] = []
    if r.get("sport") is None:
        blk.append("non_core_sport")
    if r.get("cls") == "STD_PROP_YES":
        blk.append("yes_prop_needs_prot")
    elif m == "none":
        blk.append("class_not_listed")
    if a is None:
        blk.append("no_ask")
    elif w is None and m != "M6_prot_floor" and not ao:
        blk.append("no_two_sided_quote")
    elif w is not None and w > MAX_WIDTH:
        blk.append("wide_quote")
    if a is not None:
        if a < BAND_LO:
            blk.append("ask_below_80c")
        elif m != "M6_prot_floor" and a > WATCH_ASK_HI:
            blk.append("ask_above_98c")
    if "no_side_on_yes_only_event" in reasons:
        blk.append("no_side_on_yes_only_event")
    if "size_under_5" in reasons:
        blk.append("size_under_5")

    if blk:
        tier = "out"
    elif m == "M6_prot_floor":
        tier = "core" if a >= PROT_CORE_ASK else "filler"
    elif a > CORE_ASK_HI:
        tier = "watch"
    elif a >= CORE_ASK_LO:
        tier = "core"
    else:
        tier = "filler"

    kblk = ["ncaab_on_kalshi"] if r.get("sport") == "ncaab" else []

    mon: List[str] = []
    if m in ("M2_no_ceiling", "M1_team_tail") and a is not None and CORE_ASK_HI < a <= WATCH_ASK_HI:
        mon.append("tail_98c_watch")
    if m == "M6_prot_floor" and a is not None and a < PROT_CORE_ASK:
        mon.append("prot_below_96")
    if w is None and a is not None and (m == "M6_prot_floor" or ao):
        mon.append("width_not_checked")
    if a is not None and a >= MAKER_DROPOUT_ASK:
        mon.append("maker_dropout_99c")
    if "size_not_checked" in flags:
        mon.append("size_not_checked")

    if a is None:
        p_rule = None
    elif m == "M6_prot_floor" and a < PROT_CORE_ASK:
        p_rule = "ask_minus_prot_haircut"
    elif w is not None:
        p_rule = "mid"
    elif m == "M6_prot_floor" or ao:
        p_rule = "ask_minus_1c"
    else:
        p_rule = None

    kappa = None
    if p is not None and 0 < p < 1 and a < 1:
        kappa = r4(math.log(a) / math.log(p))
    eff = None
    if p is not None and p < 1:
        eff = r4((1 / a - 1) / (1 - p))

    return {
        "schema": "cla269.booster_engine.leg.v1",
        "d": alt(r.get("d"), r.get("slate")),
        "tk": r.get("tk"), "sd": r.get("sd"), "sport": r.get("sport"), "series": r.get("series"),
        "cls": r.get("cls"), "mod": m, "game": r.get("game"), "ukey": ukey(r), "ladder": r.get("ladder"),
        "pl": alt(r.get("pl")), "th": alt(r.get("th")),
        "a": a, "b": b,
        "w": r4(w) if w is not None else None,
        "p_engine": r4(p) if p is not None else None,
        "p_rule": p_rule, "kappa": kappa, "eff": eff,
        "tier": tier,
        "kalshi_ok": (tier in ("core", "filler")) and len(kblk) == 0,
        "block": blk, "kalshi_block": kblk, "monitors": mon,
        "y": alt(r.get("y")), "source": alt(r.get("source")),
    }


def prot_haircut_state(earlier_legs: Iterable[Mapping[str, Any]], min_n: int = 30, default: float = 0.03,
                       lo: float = 0.03, hi: float = 0.08) -> float:
    """Expanding mean of (ask - outcome) over EARLIER graded protected YES legs asked below 96c.

    earlier_legs: rows with ask (`a` or `ask`) and outcome `y`, all dated before the slate being
    priced. Fewer than min_n such legs returns `default`. The result is clamped to [lo, hi].
    The jq walk-forward (bt_prot_walkforward.jq) used the same mean without the clamp; its values
    (0.0533 to 0.0642) sit inside the clamp, so the two agree on the replay.
    """
    gaps = []
    for l in earlier_legs:
        a = l["a"] if "a" in l else l.get("ask")
        y = l.get("y")
        if a is None or y is None or a >= PROT_CORE_ASK:
            continue
        gaps.append(a - y)
    if len(gaps) < min_n:
        return default
    h = sum(gaps) / len(gaps)
    return lo if h < lo else hi if h > hi else h


# ---- stage 2: pool, assembly, ticket rows ----
def fold_of(d: str) -> str:
    if d < "2026-12-11":
        return "F1"
    if d < "2026-12-19":
        return "F2"
    if d < "2026-12-26":
        return "F3"
    return "F4"


def _safest(group: Sequence[Mapping[str, Any]]) -> Mapping[str, Any]:
    """Safest rung: highest engine probability, then tightest quote (kappa), then ticker."""
    return sort_by(group, lambda r: (0 - r["p_engine"], 0 - r["kappa"], r["tk"]))[0]


def pool(legs: Iterable[Mapping[str, Any]], cfg: Mapping[str, Any]) -> List[Mapping[str, Any]]:
    """Core-tier legs of ONE slate: safest rung per ladder, then one leg per unit, then ranked.

    A tighter rung of a player never enters the pool, so when a leg reaches its copy cap the
    assembly can only move on to a different unit (a different player or game family).
    """
    graded = bool(cfg.get("graded"))
    sel = []
    for r in legs:
        if r.get("tier") != "core":
            continue
        if graded and r.get("y") is None:
            continue
        if cfg["scope"] == "kalshi":
            if not r.get("kalshi_ok"):
                continue
        elif r.get("sport") != "ncaab":
            continue
        sel.append(r)
    per_ladder = [_safest(g) for g in group_by(sel, lambda r: r["ladder"])]
    per_unit = [_safest(g) for g in group_by(per_ladder, lambda r: r["ukey"])]
    if cfg["rank"] == "kappa":
        return sort_by(per_unit, lambda r: (0 - r["kappa"], 0 - r["p_engine"], r["tk"]))
    return sort_by(per_unit, lambda r: (0 - r["p_engine"], 0 - r["kappa"], r["tk"]))


def assemble(pool_legs: Sequence[Mapping[str, Any]], cfg: Mapping[str, Any]) -> List[dict]:
    """Each ranked leg goes to the C least-loaded tickets that have no leg from its game,
    stay within the miss budget B and hold fewer than L legs. Ties go to the lower slot."""
    T, B, C, L = cfg["T"], cfg["B"], cfg["C"], cfg["L"]
    tk = [{"legs": [], "q": 0, "games": {}} for _ in range(T)]
    for l in pool_legs:
        q1 = 1 - l["p_engine"]
        cand = [i for i in range(T)
                if not alt(tk[i]["games"].get(l["game"]), False)
                and (tk[i]["q"] + q1) <= (B + 0.000001)
                and len(tk[i]["legs"]) < L]
        cand.sort(key=lambda i: (tk[i]["q"], i))
        for i in cand[:C]:
            tk[i]["legs"].append(l)
            tk[i]["q"] = tk[i]["q"] + q1
            tk[i]["games"][l["game"]] = True
    return tk


def ticket_row(slot: Mapping[str, Any], d: str, cfg: Mapping[str, Any], i: int) -> Optional[dict]:
    L = slot["legs"]
    n = len(L)
    if n < cfg.get("minlegs", 4):
        return None
    pc = 1
    for l in L:
        pc = pc * l["p_engine"]
    s = None
    for l in L:
        v = (1 - l["p_engine"]) / l["p_engine"]
        s = v if s is None else s + v
    mult = 1
    for l in L:
        mult = mult / l["a"]
    if all(l.get("y") is not None for l in L):
        miss = None
        for l in L:
            v = 1 - l["y"]
            miss = v if miss is None else miss + v
    else:
        miss = None
    return {
        "schema": "cla269.booster_engine.ticket.v1",
        "ticket_id": d + "-" + cfg["id"] + "-" + str(i),
        "cfg": cfg["id"], "d": d, "fold": fold_of(d), "n": n,
        "exp_miss": r4(slot["q"]),
        "p_clean": r4(pc),
        "p_le1": r4(pc * (1 + s)),
        "mult_posted": r4(mult),
        "mult_est": r4(math.exp(math.log(mult) * RFQ_CREDIT_SLOPE)),
        "stake": STAKE_DOLLARS,
        "payout_if_clean": jq_round(STAKE_DOLLARS * mult * 100) / 100,
        "checks": {
            "protected_picks": True,
            "prot_on_every_yes_prop": all(l.get("cls") != "STD_PROP_YES" for l in L),
            "no_ncaab": all(l.get("sport") != "ncaab" for l in L),
            "one_leg_per_game": len(set(l.get("game") for l in L)) == n,
            "copy_cap": cfg["C"], "miss_budget": cfg["B"],
        },
        "miss": miss,
        "clean": None if miss is None else (1 if miss == 0 else 0),
        "le1": None if miss is None else (1 if miss <= 1 else 0),
        "legs": [{"tk": l.get("tk"), "sd": l.get("sd"), "mod": l.get("mod"), "sport": l.get("sport"),
                  "pl": l.get("pl"), "th": l.get("th"), "a": l.get("a"), "b": l.get("b"),
                  "p": l.get("p_engine"), "kappa": l.get("kappa"), "y": l.get("y")} for l in L],
    }


def build_slate(legs: Sequence[Mapping[str, Any]], cfg: Mapping[str, Any]) -> List[dict]:
    """legs: scored rows of ONE slate (all carrying the same `d`). Returns ticket rows."""
    if not legs:
        return []
    d = legs[0]["d"]
    out = []
    for i, slot in enumerate(assemble(pool(legs, cfg), cfg)):
        row = ticket_row(slot, d, cfg, i)
        if row is not None:
            out.append(row)
    return out


def build(legs: Iterable[Mapping[str, Any]], cfgs: Sequence[Mapping[str, Any]]) -> List[dict]:
    """Every slate, every config, in the jq output order (slate, then config, then slot)."""
    out = []
    for day in group_by(legs, lambda r: r.get("d")):
        for cfg in cfgs:
            out.extend(build_slate(day, cfg))
    return out


# ---- stages 3 and 4: pre-bet audit ----
def audit_leg(ticker: str, side: str, ask: Optional[float], prot_haircut: float = PROT_HAIRCUT) -> dict:
    """Ask-only scoring of a leg already on a ticket (no bid in the ledger): p = ask - 1c,
    or ask - haircut for a protected YES floor under 96c. Port of vet0 | score0."""
    k = parse_keys(ticker, side)
    m = modof(k["cls"])
    a = ask
    if a is None:
        p = None
    elif m == "M6_prot_floor" and a < PROT_CORE_ASK:
        p = max(a - prot_haircut, 0.01)
    else:
        p = a - 0.01
    blk: List[str] = []
    if k["sport"] is None:
        blk.append("non_core_sport")
    if k["cls"] == "STD_PROP_YES":
        blk.append("yes_prop_needs_prot")
    elif m == "none":
        blk.append("class_not_listed")
    if a is None:
        blk.append("no_ask")
    elif a < BAND_LO:
        blk.append("ask_below_80c")
    elif m != "M6_prot_floor" and a > WATCH_ASK_HI:
        blk.append("ask_above_98c")
    if k["sd"] == "no" and k["series"] in YES_ONLY:
        blk.append("no_side_on_yes_only_event")
    if blk:
        tier = "out"
    elif m == "M6_prot_floor":
        tier = "core" if a >= PROT_CORE_ASK else "filler"
    elif a > CORE_ASK_HI:
        tier = "watch"
    elif a >= CORE_ASK_LO:
        tier = "core"
    else:
        tier = "filler"
    return {"tk": k["tk"], "sd": k["sd"], "sport": k["sport"], "cls": k["cls"], "mod": m, "game": k["game"],
            "ladder": k["ladder"], "unit": k["unit"], "a": a,
            "p_engine": r4(p) if p is not None else None, "tier": tier, "block": blk,
            "prot_below_96": (m == "M6_prot_floor" and a is not None and a < PROT_CORE_ASK)}


def _prot_flag(l: Mapping[str, Any]) -> bool:
    # audit_leg rows carry prot_below_96; score() rows carry it as a monitor. Accept both.
    return bool(l.get("prot_below_96")) or ("prot_below_96" in (l.get("monitors") or []))


def audit_ticket(L: Sequence[Mapping[str, Any]], miss_budget: float = MISS_BUDGET_CLEAN) -> dict:
    """L: the legs of ONE ticket (audit_leg or score rows plus ticket, d, y, stake, contracts).

    BLOCK: a YES player prop without the protected series, an NCAAB leg, a non-core sport.
    WARN:  unpriced legs, expected misses above the budget, legs outside the engine tiers,
           98c tail legs, more than one leg from a game, two rungs of one ladder,
           protected floors under 96c. PASS otherwise.
    """
    n = len(L)
    np_ = sum(1 for l in L if l.get("p_engine") is not None)
    nyes = sum(1 for l in L if "yes_prop_needs_prot" in (l.get("block") or []))
    nnc = sum(1 for l in L if l.get("sport") == "ncaab")
    nnon = sum(1 for l in L if l.get("sport") is None)
    nout = sum(1 for l in L if l.get("tier") == "out" and l.get("a") is not None and l.get("sport") is not None
               and "yes_prop_needs_prot" not in (l.get("block") or []))
    nwatch = sum(1 for l in L if l.get("tier") == "watch")
    np96 = sum(1 for l in L if _prot_flag(l))
    sg = n - len(set(l.get("game") for l in L))
    ld = sum(1 for g in group_by(L, lambda l: l.get("ladder")) if len(g) > 1)
    em = pc = None
    if np_ == n:
        for l in L:
            v = 1 - l["p_engine"]
            em = v if em is None else em + v
        pc = 1
        for l in L:
            pc = pc * l["p_engine"]
    hard: List[str] = []
    if nyes > 0:
        hard.append("yes_prop_without_prot")
    if nnc > 0:
        hard.append("ncaab_on_kalshi")
    if nnon > 0:
        hard.append("non_core_sport")
    warn: List[str] = []
    if np_ < n:
        warn.append("unpriced_legs")
    if em is not None and em > miss_budget:
        warn.append("miss_budget_exceeded")
    if nout > 0:
        warn.append("legs_outside_engine_tiers")
    if nwatch > 0:
        warn.append("tail_98c_legs")
    if sg > 0:
        warn.append("same_game_legs")
    if ld > 0:
        warn.append("two_rungs_one_ladder")
    if np96 > 0:
        warn.append("prot_floor_below_96c")
    miss = None
    if all(l.get("y") is not None for l in L):
        for l in L:
            v = 1 - l["y"]
            miss = v if miss is None else miss + v
    ds = [l.get("d") for l in L if l.get("d") is not None]
    return {
        "schema": "cla269.booster_engine.audit.v1",
        "ticket": L[0].get("ticket"),
        "d": min(ds) if ds else None,
        "n": n, "stake": L[0].get("stake"), "contracts": L[0].get("contracts"),
        "exp_miss": r3(em) if em is not None else None,
        "p_clean": (jq_round(pc * 1000000) / 1000000) if pc is not None else None,
        "verdict": "BLOCK" if hard else ("WARN" if warn else "PASS"),
        "hard": hard, "warn": warn,
        "counts": {"yes_std": nyes, "ncaab": nnc, "non_core": nnon, "out": nout, "watch": nwatch,
                   "prot_lt96": np96, "same_game_extra": sg, "ladder_dups": ld, "unpriced": n - np_},
        "miss": miss,
        "clean": None if miss is None else (1 if miss == 0 else 0),
        "returned": None if miss is None else (L[0].get("contracts") if miss == 0 else 0),
    }


def audit_tickets(legs: Iterable[Mapping[str, Any]], miss_budget: float = MISS_BUDGET_CLEAN) -> List[dict]:
    return [audit_ticket(g, miss_budget) for g in group_by(legs, lambda l: l.get("ticket"))]


# ---- stage 5: Dabble 16-leg selector ----
def structural_under(c: Mapping[str, Any]) -> int:
    """NHL goals or assists `less`, NBA double-double or triple-double `less`."""
    lg, side, stat = c.get("lg"), c.get("side"), str(c.get("stat") or "")
    if lg == "nhl" and side == "less" and stat in ("goals", "assists"):
        return 1
    if lg == "nba" and side == "less" and "double" in stat:
        return 1
    return 0


def _player_of(c: Mapping[str, Any]) -> Any:
    k = c.get("k")
    if isinstance(k, str) and k.count("|") >= 1:
        return k.split("|")[1]
    return c.get("player")


def hit_pmf(ps: Sequence[float]) -> List[float]:
    """Exact distribution of the number of hits for independent legs (the jq `pb` recursion).
    Returns len(ps) + 1 probabilities, index = number of hits."""
    f: List[float] = [1]
    for p in ps:
        n = len(f)
        f = [(f[k] * (1 - p) if k < n else 0) + (f[k - 1] * p if k > 0 else 0) for k in range(n + 1)]
    return f


def _event_unknown(ev: Any) -> bool:
    # jq: (.ev // "") == "". An empty string is NOT replaced by `//`, so it is tested explicitly.
    return alt(ev, "") == ""


def _event_key(ev: Any, player: Any) -> Any:
    """Legs with a missing or empty event id are keyed by player, so they never share one cap."""
    return ("noev:" + str(player)) if _event_unknown(ev) else ev


def _add_skip_none(xs: Iterable[Any]) -> Any:
    """jq `add`: left-to-right sum in which null is the identity; null when nothing was added."""
    out = None
    for x in xs:
        if x is None:
            continue
        out = x if out is None else out + x
    return out


def dabble16_select(cands: Iterable[Mapping[str, Any]], max_per_event: int = DABBLE_MAX_PER_EVENT,
                    graded_only: bool = False) -> dict:
    """cands: ONE slate of Dabble legs {k: "date|player|stat|line|side", date, p, ev, lg, stat, side, y?}.

    Rank by engine p (descending), then structural unders, then key. One leg per player, at most
    max_per_event legs per event; a leg with no event id is keyed by its player. Returns a row
    with exactly 16 legs, or a block with no legs: never 15, never 17.
    graded_only=True reproduces the jq replay filter (p and y both present).
    """
    day = []
    for c in cands:
        if c.get("p") is None:
            continue
        if graded_only and c.get("y") is None:
            continue
        r = dict(c)
        r["player"] = _player_of(c)
        r["su"] = structural_under(c)
        r["ek"] = _event_key(c.get("ev"), r["player"])
        day.append(r)
    order = sort_by(day, lambda r: (0 - r["p"], 0 - r["su"], r.get("k")))
    sel: List[dict] = []
    pl: Dict[Any, int] = {}
    ev: Dict[Any, int] = {}
    for l in order:
        if len(sel) < DABBLE_LEGS and pl.get(l["player"], 0) < 1 and ev.get(l["ek"], 0) < max_per_event:
            sel.append(l)
            pl[l["player"]] = 1
            ev[l["ek"]] = ev.get(l["ek"], 0) + 1
    ok = len(sel) == DABBLE_LEGS
    row = {
        "schema": "cla269.booster_engine.dabble16.v1",
        "date": day[0].get("date") if day else None,
        "n_candidates": len(day),
        "n_event_unknown": sum(1 for r in day if _event_unknown(r.get("ev"))),
        "built": ok,
        "blocked_reason": None if ok else "fewer_than_16_candidates",
    }
    if not ok:
        row.update(n_legs=0, exp_hits=None, p_min=None, p_13plus=None, structural_unders=None, hits=None,
                   legs=[], rest_n=None, rest_hits=None, rest_exp=None)
        return row
    f = hit_pmf([l["p"] for l in sel])
    keys = set(l.get("k") for l in sel)
    rest = [r for r in day if r.get("k") not in keys]
    row.update(
        n_legs=DABBLE_LEGS,
        exp_hits=r4(_add_skip_none(l["p"] for l in sel)),
        p_min=r4(min(l["p"] for l in sel)),
        p_13plus=r4(f[13] + f[14] + f[15] + f[16]),
        structural_unders=_add_skip_none(l["su"] for l in sel),
        hits=_add_skip_none(l.get("y") for l in sel),
        legs=[{"k": l.get("k"), "lg": l.get("lg"), "stat": l.get("stat"), "side": l.get("side"),
               "ev": l.get("ev"), "player": l["player"], "p": r4(l["p"]), "su": l["su"], "y": l.get("y")}
              for l in sel],
        rest_n=len(day) - DABBLE_LEGS,
        rest_hits=alt(_add_skip_none(r.get("y") for r in rest), 0),
        rest_exp=r4(alt(_add_skip_none(r["p"] for r in rest), 0)),
    )
    return row


def dabble16_replay(legs: Iterable[Mapping[str, Any]], max_per_event: int = DABBLE_MAX_PER_EVENT) -> List[dict]:
    """Stage 5 as run on CLA-111_scripts/wf_legs.jsonl: graded legs, one row per date."""
    graded = [c for c in legs if c.get("p") is not None and c.get("y") is not None]
    return [dabble16_select(g, max_per_event, graded_only=True) for g in group_by(graded, lambda c: c.get("date"))]


# ---- io and cli ----
def read_jsonl(path: str) -> List[dict]:
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def _near(x: Any, y: Any, tol: float = 1e-9) -> bool:
    if isinstance(x, bool) or isinstance(y, bool) or x is None or y is None:
        return x == y
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return abs(x - y) <= tol
    if isinstance(x, dict) and isinstance(y, dict):
        return set(x) == set(y) and all(_near(x[k], y[k], tol) for k in x)
    if isinstance(x, (list, tuple)) and isinstance(y, (list, tuple)):
        return len(x) == len(y) and all(_near(a, b, tol) for a, b in zip(x, y))
    return x == y


def selftest() -> int:
    fails = []

    def check(name: str, ok: bool) -> None:
        if not ok:
            fails.append(name)

    s = score(vet({"tk": "KXNBAPTS-26DEC27AAABBB-AAAPLAYER1-25", "sd": "no", "a": 0.92, "b": 0.91, "size": 10}))
    check("no_ceiling_p", s["p_engine"] == 0.915 and s["tier"] == "core" and s["kalshi_ok"] is True)
    check("no_ceiling_kappa", abs(s["kappa"] - r4(math.log(0.92) / math.log(0.915))) < 1e-12)
    s = score(vet({"tk": "KXNBAPTSPROT-26DEC27AAABBB-AAAPLAYER1-10", "sd": "yes", "a": 0.94, "b": 0.93, "size": 10}))
    check("prot_94", s["p_engine"] == 0.88 and s["tier"] == "filler" and "prot_below_96" in s["monitors"])
    s = score(vet({"tk": "KXNBAPTSPROT-26DEC27AAABBB-AAAPLAYER1-10", "sd": "yes", "a": 0.97, "b": 0.96, "size": 10}))
    check("prot_97", s["p_engine"] == 0.965 and s["tier"] == "core" and s["p_rule"] == "mid")
    s = score(vet({"tk": "KXNBAREB-26DEC27AAABBB-AAAPLAYER1-12", "sd": "no", "a": 0.98, "b": 0.97, "size": 10}))
    check("watch_98", s["tier"] == "watch" and s["kalshi_ok"] is False and "tail_98c_watch" in s["monitors"])
    s = score(vet({"tk": "KXNCAAMBSPREAD-26DEC27DUKEUNC-UNC12", "sd": "no", "a": 0.93, "b": 0.92, "size": 10}))
    check("ncaab", s["tier"] == "core" and s["kalshi_ok"] is False and s["kalshi_block"] == ["ncaab_on_kalshi"])
    check("round_half_away", jq_round(2.5) == 3 and jq_round(-2.5) == -3 and jq_round(0.49999999999999994) == 0)
    check("haircut_default", prot_haircut_state([]) == 0.03)
    noev = [{"k": "2026-12-27|Player %02d|points|10.5|less" % i, "date": "2026-12-27", "p": 0.6 + i * 0.001,
             "ev": "", "lg": "nba", "stat": "points", "side": "less"} for i in range(20)]
    d16 = dabble16_select(noev)
    check("dabble_noev_built", d16["built"] is True and d16["n_legs"] == 16 and d16["n_event_unknown"] == 20)
    d15 = dabble16_select(noev[:15])
    check("dabble_short_blocked", d15["built"] is False and d15["legs"] == []
          and d15["blocked_reason"] == "fewer_than_16_candidates")
    check("hit_pmf", _near(hit_pmf([0.5, 0.5]), [0.25, 0.5, 0.25]))

    tests = os.path.join(HERE, "tests")
    fin, fex = os.path.join(tests, "fixture_vetted_in.jsonl"), os.path.join(tests, "fixture_expected_score.jsonl")
    if os.path.exists(fin) and os.path.exists(fex):
        for i, (q, e) in enumerate(zip(read_jsonl(fin), read_jsonl(fex))):
            check("score_fixture_row_%d" % i, _near(score(q), e))
    pin, pex = os.path.join(tests, "fixture_pool_in.jsonl"), os.path.join(tests, "fixture_expected_tickets.jsonl")
    if os.path.exists(pin) and os.path.exists(pex):
        got = build(read_jsonl(pin), [CONFIGS["K1"], CONFIGS["K3"]])
        exp = read_jsonl(pex)
        check("ticket_fixture_count", len(got) == len(exp))
        for i, (g, e) in enumerate(zip(got, exp)):
            check("ticket_fixture_row_%d" % i, _near(g, e))
    ain, aex = os.path.join(tests, "fixture_audit_legs.jsonl"), os.path.join(tests, "fixture_expected_audit.jsonl")
    if os.path.exists(ain) and os.path.exists(aex):
        got = audit_tickets(read_jsonl(ain))
        exp = read_jsonl(aex)
        check("audit_fixture_count", len(got) == len(exp))
        for i, (g, e) in enumerate(zip(got, exp)):
            check("audit_fixture_row_%d" % i, _near(g, e))
    din, dex = os.path.join(tests, "fixture_dabble_in.jsonl"), os.path.join(tests, "fixture_expected_dabble.jsonl")
    if os.path.exists(din) and os.path.exists(dex):
        check("dabble_fixture", _near(dabble16_replay(read_jsonl(din)), read_jsonl(dex)))

    if fails:
        print("FAIL: " + ", ".join(fails))
        return 1
    print("PASS")
    return 0


def main(argv: Sequence[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        return selftest()
    if len(argv) >= 3 and argv[1] == "--score":
        for q in read_jsonl(argv[2]):
            row = q if "cls" in q else dict(vet(q), **{k: q[k] for k in ("d", "y", "pl", "th", "source", "ask_only") if k in q})
            print(json.dumps(score(row), separators=(",", ":")))
        return 0
    if len(argv) >= 3 and argv[1] == "--build":
        for row in build(read_jsonl(argv[2]), [CONFIGS[c] for c in LIVE_ORDER]):
            print(json.dumps(row, separators=(",", ":")))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
