#!/usr/bin/env python3
"""CLA-262 prototype: booster-leg counts (GB-145 section 2) as shadow features.

SHADOW / RESEARCH ONLY. Pure functions over quote dicts and JSONL extracts.
No network, no database, no orders, no RFQs.

This file is a line-for-line port of the inline jq stages saved beside it
(stage1_vet.jq ... stage5_dabble16.jq). In the CLA-262 session the runner refused
every python3 invocation, so every number in the report came from the jq stages;
this port and its tests (tests/test_cla262_booster_counts.py) assert the same golden
values and still need one run on a machine where Python is allowed.

Stages
  vet(q)                  stage 1: class, unit and ladder keys, mid, counting probability, reasons, flags
  count_rows(legs)        stage 2: one row per (slate, sport, state, class)      cla262_booster_counts_v1
  leg_rows(legs)          stage 2b: rung rank, safest rung, swap depth per leg   cla262_booster_leg_v1
  swap_candidates(...)    exposure-cap rule: other players' safest rungs, never a tighter rung
  swap_replay(legs)       stage 3 (v2, pooled substitute) replay rows
  ticket_budget(legs)     stage 4: ticket count budget                           cla262_ticket_budget_v1
  dabble16_budget(slip)   stage 5: exactly-16 slip budget                        cla262_dabble16_budget_v1
  unit_z(rows)            unit-level miss test per sport and class

Usage
  python3 cla262_booster_counts.py --selftest
  python3 cla262_booster_counts.py --replay     # legs_panel.jsonl -> py_shadow_counts_replay.jsonl
  python3 cla262_booster_counts.py --tickets    # CLA-206_scripts/tl2.jsonl parity values
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from typing import Any, Callable, Iterable, List, Mapping, Optional, Sequence

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.dirname(HERE)

# ---- constants (cut points carry the same 0.0001 tolerances as the jq literals) ----
BAND_LO, BAND_HI = 0.80, 0.98          # GB-145 count band on the ask
MAX_WIDTH = 0.04                       # counting width cap (gate OOS_MAX_SPREAD)
GB145_WIDTH = 0.05                     # width used by the GB-145 count table
MIN_SIZE = 5                           # displayed contracts; None = not checked (flag)
WAVE_CAP_PER_LEG = 2                   # gate DEFAULT_MAX_WAVE_EXPOSURE_PER_LEG
SWAP_TOL = 0.02                        # a substitute is "as safe" within 2c of mid
POOL_TOL = 0.0051                      # pooled substitute in the replay: within half a cent
PROT_FLOOR_FLAG_BELOW = 0.96           # *PROT YES floors under 96c are flagged
NO_CEILING_FLAG_ABOVE = 0.97           # NO ceilings asked above 97c (98c) are flagged
RHO = {"same_side": 0.12, "opp_side": -0.06}
ADV_ONE_MISS, ADV_LONG = 1.68, 3.0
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
CORE_DABBLE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb", "cbb", "cfb")


# ---- jq-compatible helpers ----
def jq_round(x: float) -> float:
    """jq round(): half away from zero."""
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def r4(x: float) -> float:
    return jq_round(x * 10000) / 10000


def clampp(p: float) -> float:
    return 0.01 if p < 0.01 else 0.995 if p > 0.995 else p


def _sk(k: Any) -> Any:
    """Sort key with the jq type order null < number < string, applied through tuples."""
    if isinstance(k, tuple):
        return tuple(_sk(x) for x in k)
    if k is None:
        return (0, 0)
    if isinstance(k, (int, float)):
        return (1, k)
    return (2, str(k))


def group_by(rows: Iterable[Any], key: Callable[[Any], Any]) -> List[List[Any]]:
    """jq group_by: groups sorted by key, members in input order."""
    g = defaultdict(list)
    for r in rows:
        g[key(r)].append(r)
    return [g[k] for k in sorted(g, key=_sk)]


def max_by_last(rows: Sequence[Any], key: Callable[[Any], Any]) -> Any:
    """jq max_by: on ties the LAST maximal element wins."""
    best = rows[0]
    for r in rows[1:]:
        if key(r) >= key(best):
            best = r
    return best


def min_by_first(rows: Sequence[Any], key: Callable[[Any], Any]) -> Any:
    """jq min_by: on ties the FIRST minimal element wins."""
    best = rows[0]
    for r in rows[1:]:
        if key(r) < key(best):
            best = r
    return best


def prod(xs: Iterable[float]) -> float:
    out = 1.0
    for x in xs:
        out *= x
    return out


def band_of(a: float) -> str:
    if a < 0.7999: return "lt80"
    if a < 0.8499: return "80-84"
    if a < 0.8999: return "85-89"
    if a < 0.9499: return "90-94"
    if a < 0.9801: return "95-98"
    return "gt98"


# ---- stage 1 ----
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
    """q: {tk|ticker, sd|side, a|ask, b|bid, size?, state?}. Returns the stage-1 row."""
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


# ---- stage 2 ----
def count_rows(legs: Iterable[Mapping[str, Any]], slate_field: str = "d") -> List[dict]:
    """legs: stage-1 rows (optionally with outcome y). One row per (slate, sport, state, class)."""
    rows = [r for r in legs if r.get("sport") is not None]
    out = []
    for g in group_by(rows, lambda r: (r.get(slate_field), r["sport"], r["state"], r["cls"])):
        band = [r for r in g if r["mid"] is not None and 0.7999 <= r["a"] <= 0.9801 and r["w"] <= GB145_WIDTH]
        ok = [r for r in g if r["ok"]]
        ub = [max_by_last(u, lambda r: r["mid"]) for u in group_by(ok, lambda r: r["unit"])]
        lb = [max_by_last(u, lambda r: r["mid"]) for u in group_by(ok, lambda r: r["ladder"])]
        ug = [r for r in ub if r.get("y") is not None]
        u90 = sum(1 for r in ub if r["mid"] >= 0.8999)
        out.append(dict(
            schema="cla262_booster_counts_v1", slate=g[0].get(slate_field), sport=g[0]["sport"],
            state=g[0]["state"], cls=g[0]["cls"], sides_quoted=len(g),
            gb145_sides_80=len(band),
            gb145_sides_85=sum(1 for r in band if r["a"] >= 0.8499),
            gb145_sides_90=sum(1 for r in band if r["a"] >= 0.8999),
            gb145_sides_95=sum(1 for r in band if r["a"] >= 0.9499),
            eligible_sides=len(ok), ladders=len(lb), units=len(ub), games=len({r["game"] for r in ok}),
            units_90=u90, units_93=sum(1 for r in ub if r["mid"] >= 0.9299),
            units_95=sum(1 for r in ub if r["mid"] >= 0.9499),
            safe_rungs_90=sum(1 for r in lb if r["mid"] >= 0.8999),
            unit_exp_miss=r4(sum(1 - r["p"] for r in ub)),
            unit_var=r4(sum(r["p"] * (1 - r["p"]) for r in ub)),
            log_capacity_units=r4(sum(math.log(1 / r["a"]) for r in ub)),
            wave_slots_cap2_units_90=WAVE_CAP_PER_LEG * u90,
            kalshi_parlay_eligible=(g[0]["sport"] != "ncaab"), size_checked=False,
            rejected=dict(sorted(Counter(x for r in g for x in r["reasons"]).items())),
            graded_units=len(ug), unit_misses=sum(1 - r["y"] for r in ug),
            unit_exp_miss_graded=r4(sum(1 - r["p"] for r in ug)),
            unit_var_graded=r4(sum(r["p"] * (1 - r["p"]) for r in ug))))
    return out


def unit_z(rows: Iterable[Mapping[str, Any]]) -> List[dict]:
    """Unit-level miss test per (sport, class) over count rows with eligible sides."""
    out = []
    rows = [r for r in rows if r["eligible_sides"] > 0]
    for g in group_by(rows, lambda r: (r["sport"], r["cls"])):
        e = sum(r["unit_exp_miss_graded"] for r in g)
        x = sum(r["unit_misses"] for r in g)
        v = sum(r["unit_var_graded"] for r in g)
        ss = sum((r["unit_misses"] - r["unit_exp_miss_graded"]) ** 2 for r in g)
        u90 = sorted(r["units_90"] for r in g)
        out.append(dict(sport=g[0]["sport"], cls=g[0]["cls"], slates=len(g),
                        gb145_80=sum(r["gb145_sides_80"] for r in g), eligible=sum(r["eligible_sides"] for r in g),
                        ladders=sum(r["ladders"] for r in g), units=sum(r["units"] for r in g),
                        graded_units=sum(r["graded_units"] for r in g), miss=x, exp=jq_round(e * 1000) / 1000,
                        z=jq_round((x - e) / math.sqrt(v) * 1000) / 1000 if v > 0 else None,
                        disp=jq_round(ss / v * 1000) / 1000 if v > 0 else None,
                        med_units_90=u90[len(u90) // 2], min_units_90=u90[0]))
    return out


# ---- stage 2b ----
def leg_rows(legs: Iterable[Mapping[str, Any]]) -> List[dict]:
    """Leg-level shadow rows for eligible legs: rung rank within the ladder and swap depth."""
    ok = [r for r in legs if r["ok"]]
    out = []
    for g in group_by(ok, lambda r: (r["sport"], r["cls"])):
        best = {u[0]["unit"]: max(r["mid"] for r in u) for u in group_by(g, lambda r: r["unit"])}
        for lad in group_by(g, lambda r: r["ladder"]):
            srt = sorted(lad, key=lambda r: (0 - r["mid"], r["tk"]))
            for i, r in enumerate(srt):
                ub = best[r["unit"]]
                out.append(dict(
                    schema="cla262_booster_leg_v1", asof=r.get("t"), slate=r.get("d", r.get("slate")),
                    tip=r.get("tip"), ticker=r["tk"], side=r["sd"], sport=r["sport"], cls=r["cls"],
                    state=r["state"], unit_key=r["unit"], ladder_key=r["ladder"], base_stat=r["base"],
                    player=r.get("pl"), threshold=r.get("th"), ask=r["a"], bid=r["b"], mid=r["mid"],
                    width=r["w"], p_count=r["p"], band=r["band"], rung_rank=i + 1, ladder_rungs=len(srt),
                    is_safest_rung=(i == 0), unit_best_mid=ub,
                    swap_depth=sum(1 for u, m in best.items() if u != r["unit"] and m >= ub - 0.0201),
                    flags=r["flags"], kalshi_parlay_eligible=(r["sport"] != "ncaab"),
                    prod_cal_p=r.get("cp"), outcome=None))
    return out


def swap_candidates(rows: Iterable[Mapping[str, Any]], capped_unit_keys: Iterable[str],
                    used_unit_keys: Iterable[str] = ()) -> dict:
    """Standing rule: a safer ceiling rung at its exposure cap is replaced by a DIFFERENT player.

    rows: leg_rows() output. Returns {"<unit_key>|<cls>": [candidate leg rows]} for every class a
    capped unit appears in. A candidate is the safest rung (rung_rank 1) of another unit of the same
    sport and class, one per unit, ordered by (abs(unit_best_mid - capped unit_best_mid), ticker).
    Capped and already-used units are never returned, and neither is any rung with rung_rank > 1.
    """
    rows = list(rows)
    capped = set(capped_unit_keys)
    blocked = capped | set(used_unit_keys)
    out = {}
    for g in group_by(rows, lambda r: (r["sport"], r["cls"])):
        safest = {}
        for r in g:                                   # one row per unit: rank-1 rung with the highest mid
            if r["rung_rank"] != 1:
                continue
            cur = safest.get(r["unit_key"])
            if cur is None or (0 - r["mid"], r["ticker"]) < (0 - cur["mid"], cur["ticker"]):
                safest[r["unit_key"]] = r
        for u in sorted(capped):
            if u not in safest:
                continue
            ref = safest[u]["unit_best_mid"]
            cands = [r for k, r in safest.items() if k not in blocked]
            cands.sort(key=lambda r: (abs(r["unit_best_mid"] - ref), r["ticker"]))
            out[f"{u}|{g[0]['cls']}"] = cands
    return out


# ---- stage 3 (v2, pooled substitute) ----
def swap_replay(legs: Iterable[Mapping[str, Any]]) -> List[dict]:
    rows = [r for r in legs if r["ok"] and r["cls"] == "PROP_CEILING_NO" and r.get("y") is not None]
    out = []
    for g in group_by(rows, lambda r: (r["d"], r["sport"])):
        ladders = [sorted(lad, key=lambda r: (0 - r["mid"], r["tk"])) for lad in group_by(g, lambda r: r["ladder"])]
        safe = [lad[0] for lad in ladders]
        for lad in ladders:
            if not (lad[0]["mid"] >= 0.8999 and len(lad) >= 2):
                continue
            s, t = lad[0], lad[1]
            others = [r for r in safe if r["unit"] != s["unit"]]
            depth = len({r["unit"] for r in others if r["mid"] >= s["mid"] - 0.0201})
            pool = [r for r in others if abs(r["mid"] - s["mid"]) <= POOL_TOL]
            n = len(pool)
            out.append(dict(d=s["d"], sport=s["sport"], unit=s["unit"], ladder=s["ladder"], base=s["base"],
                            s_tk=s["tk"], s_mid=s["mid"], s_a=s["a"], s_y=s["y"],
                            t_tk=t["tk"], t_mid=t["mid"], t_a=t["a"], t_y=t["y"],
                            pool_n=n, pool_units=len({r["unit"] for r in pool}),
                            r_mid=(sum(r["mid"] for r in pool) / n) if n else None,
                            r_a=(sum(r["a"] for r in pool) / n) if n else None,
                            r_y=(sum(r["y"] for r in pool) / n) if n else None, depth=depth))
    return out


def swap_summary(rows: Sequence[Mapping[str, Any]]) -> dict:
    p = [r for r in rows if r["r_y"] is not None]
    n = len(p)
    if n == 0:
        return dict(n_ladders=len(rows), n_with_pool=0)
    return dict(n_ladders=len(rows), n_with_pool=n,
                safe_hit=r4(sum(r["s_y"] for r in p) / n), safe_mid=r4(sum(r["s_mid"] for r in p) / n),
                tighter_hit=r4(sum(r["t_y"] for r in p) / n), tighter_mid=r4(sum(r["t_mid"] for r in p) / n),
                swap_hit=r4(sum(r["r_y"] for r in p) / n), swap_mid=r4(sum(r["r_mid"] for r in p) / n),
                depth0=sum(1 for r in rows if r["depth"] == 0))


# ---- stage 4 ----
def _ticket_leg(leg: Mapping[str, Any]) -> dict:
    tk = leg["ticker"] if "ticker" in leg else leg["m"]
    sd = leg["side"] if "side" in leg else leg["s"]
    a = leg["ask"] if "ask" in leg else leg["a"]
    b = leg.get("bid")
    k = parse_keys(tk, sd)
    blocks = []
    if k["sport"] is None:
        blocks.append("non_core_sport")
    if k["is_prop"] and not k["prot"] and k["sd"] == "yes":
        blocks.append("yes_prop_without_prot")
    if k["is_prop"] and k["prot"] and k["sd"] == "no":
        blocks.append("prot_no_twin")
    has_bid = b is not None and b > 0
    return dict(sport=k["sport"], base=k["base"], sd=k["sd"], game=k["game"], unit=k["unit"], ladder=k["ladder"],
                a=a, y=leg.get("y"), p=clampp((a + b) / 2) if has_bid else clampp(a - 0.01),
                has_bid=has_bid, prot_yes=(k["is_prop"] and k["prot"] and k["sd"] == "yes"), blocks=blocks)


def pair_type(x: Mapping[str, Any], y: Mapping[str, Any]) -> str:
    if x["ladder"] == y["ladder"]:
        return "same_ladder"
    if x["base"] == y["base"]:
        return "range"
    return "same_side" if x["sd"] == y["sd"] else "opp_side"


def ticket_budget(legs: Iterable[Mapping[str, Any]]) -> dict:
    """legs: dicts with ticker|m, side|s, ask|a, optional bid, optional y (0/1 once graded)."""
    L = [_ticket_leg(x) for x in legs]
    p = [r["p"] for r in L]
    c = prod(p)
    reps = [min_by_first(g, lambda r: r["p"]) for g in group_by(L, lambda r: r["ladder"])]
    pairs = []
    stack = 0
    for g in group_by(reps, lambda r: r["unit"]):
        stack = max(stack, max(len(s) for s in group_by(g, lambda r: r["sd"])))
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                pairs.append(dict(t=pair_type(g[i], g[j]), pi=g[i]["p"], pj=g[j]["p"]))
    adj = 1.0
    for q in pairs:
        if q["t"] == "range":
            adj *= 1 - ((1 - q["pi"]) * (1 - q["pj"])) / (q["pi"] * q["pj"])
        else:
            adj *= 1 + (RHO[q["t"]] * math.sqrt(q["pi"] * (1 - q["pi"]) * q["pj"] * (1 - q["pj"]))) / (q["pi"] * q["pj"])
    em = sum(1 - x for x in p)
    adv = []
    if em > ADV_LONG:
        adv.append("exp_miss_gt_3")
    elif em > ADV_ONE_MISS:
        adv.append("exp_miss_gt_1.68")
    if any(q["t"] == "range" for q in pairs):
        adv.append("range_pair")
    if any(q["t"] == "opp_side" for q in pairs):
        adv.append("yes_floor_with_no_ceiling_same_player")
    if stack >= 3:
        adv.append("same_side_stack_ge_3")
    if any(r["prot_yes"] and r["a"] < 0.9599 for r in L):
        adv.append("prot_floor_below_96c")
    graded = bool(L) and all(r["y"] is not None for r in L)
    return dict(
        schema="cla262_ticket_budget_v1", n_legs=len(L), n_units=len({r["unit"] for r in L}),
        n_games=len({r["game"] for r in L}),
        n_band_80_98=sum(1 for r in L if 0.7999 <= r["a"] <= 0.9801),
        n_95_plus=sum(1 for r in L if r["a"] >= 0.9499),
        n_prot_yes=sum(1 for r in L if r["prot_yes"]),
        n_prot_floor_below_96c=sum(1 for r in L if r["prot_yes"] and r["a"] < 0.9599),
        p_source="mid" if (L and all(r["has_bid"] for r in L)) else "ask_minus_1c",
        exp_miss=em, exp_miss_ask=sum(1 - r["a"] for r in L),
        p_clean_indep=c, p_le1_indep=c * (1 + sum((1 - x) / x for x in p)),
        p_clean_pair=prod(r["p"] for r in reps) * adj, p_clean_ask=prod(clampp(r["a"]) for r in L),
        pairs_same_ladder=len(L) - len(reps),
        pairs_same_side=sum(1 for q in pairs if q["t"] == "same_side"),
        pairs_range=sum(1 for q in pairs if q["t"] == "range"),
        pairs_opp_side=sum(1 for q in pairs if q["t"] == "opp_side"),
        max_same_side_legs_on_unit=stack, posted_mult_at_ask=1 / prod(r["a"] for r in L),
        advisories=adv, rule_blocks=sorted({b for r in L for b in r["blocks"]}),
        misses=sum(1 - r["y"] for r in L) if graded else None,
        unit_misses=(sum(1 for g in group_by(L, lambda r: r["unit"]) if any(r["y"] == 0 for r in g))
                     if graded else None))


def ticket_replay(rows: Iterable[Mapping[str, Any]]) -> List[dict]:
    """rows: CLA-206 tl2.jsonl ticket-leg rows. Keeps tickets with every leg priced, no cwbb leg."""
    out = []
    for g in group_by(rows, lambda r: r["tk"]):
        if not all(r.get("a") is not None and r.get("sp") != "cwbb" for r in g):
            continue
        b = ticket_budget(dict(m=r["m"], s=r["s"], a=r["a"], y=r.get("y")) for r in g)
        b.update(ticket=g[0]["tk"], ticket_tag=g[0].get("tag"), slate_date=g[0].get("ld"), stake_usd=g[0].get("stake"))
        out.append(b)
    return out


# ---- stage 5 ----
def poisson_binomial(ps: Sequence[float]) -> List[float]:
    """f[i] = chance of exactly i misses for independent legs with hit probabilities ps."""
    f = [1.0]
    for x in ps:
        g = [0.0] * (len(f) + 1)
        for i, v in enumerate(f):
            g[i] += v * x
            g[i + 1] += v * (1 - x)
        f = g
    return f


def dabble16_budget(slip: Mapping[str, Any]) -> dict:
    """slip: {slip, date, cohort, legs:[{p, y, player, ev, lg}]}. Dabble slips are always exactly 16 legs."""
    legs = list(slip["legs"])
    L = [x for x in legs if x.get("p") is not None]
    p = [x["p"] for x in L]
    blk = []
    if len(legs) != 16:
        blk.append("not_exactly_16_legs")
    if len(L) < len(legs):
        blk.append("unpriced_legs")
    if any(x.get("lg") not in CORE_DABBLE for x in legs):
        blk.append("non_core_sport")
    players = {x.get("player") for x in legs}
    row = dict(schema="cla262_dabble16_budget_v1", slip=slip.get("slip"), slate_date=slip.get("date"),
               cohort=slip.get("cohort"), n_legs=len(legs), n_priced=len(L), rule_blocks=blk,
               n_units=len(players), n_games=len({x.get("ev") for x in legs}),
               same_player_extra_legs=len(legs) - len(players),
               max_legs_per_game=max(Counter(x.get("ev") for x in legs).values()) if legs else None,
               leagues=sorted({x.get("lg") for x in legs}, key=_sk))
    if len(L) == 16:
        f = poisson_binomial(p)
        graded = all(x.get("y") is not None for x in legs)
        row.update(n_p90=sum(1 for x in p if x >= 0.8999), n_p80=sum(1 for x in p if x >= 0.7999),
                   n_p70=sum(1 for x in p if x >= 0.6999), n_below_60=sum(1 for x in p if x < 0.5999),
                   min_p=r4(min(p)), exp_miss=r4(sum(1 - x for x in p)), p_16_of_16=r4(f[0]),
                   p_ge_15=r4(f[0] + f[1]), p_ge_14=r4(f[0] + f[1] + f[2]),
                   p_ge_13=r4(f[0] + f[1] + f[2] + f[3]), graded=graded,
                   misses=sum(1 - x["y"] for x in legs) if graded else None)
    else:
        row.update(graded=False, misses=None)
    return row


# ---- I/O and CLI ----
def read_jsonl(path: str) -> List[dict]:
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _replay() -> None:
    legs = read_jsonl(os.path.join(HERE, "legs_panel.jsonl"))
    rows = count_rows(legs, slate_field="d")
    with open(os.path.join(HERE, "py_shadow_counts_replay.jsonl"), "w") as out:
        for r in rows:
            out.write(json.dumps(r) + "\n")
    print("wrote", len(rows), "rows to py_shadow_counts_replay.jsonl")
    for z in unit_z(rows):
        print(json.dumps(z))


def _tickets() -> None:
    rows = ticket_replay(read_jsonl(os.path.join(REPORTS, "CLA-206_scripts", "tl2.jsonl")))
    lo = [r for r in rows if r["exp_miss"] <= ADV_ONE_MISS]
    hi = [r for r in rows if r["exp_miss"] > ADV_LONG]
    print(json.dumps(dict(
        tickets=len(rows), slates=len({r["slate_date"] for r in rows}), legs=sum(r["n_legs"] for r in rows),
        misses=sum(r["misses"] for r in rows), exp_miss=round(sum(r["exp_miss"] for r in rows), 2),
        exp_miss_ask=round(sum(r["exp_miss_ask"] for r in rows), 2),
        stake_usd=round(sum(r["stake_usd"] for r in rows), 2),
        clean=sum(1 for r in rows if r["misses"] == 0), le1=sum(1 for r in rows if r["misses"] <= 1),
        le_1_68=dict(n=len(lo), clean=sum(1 for r in lo if r["misses"] == 0), le1=sum(1 for r in lo if r["misses"] <= 1)),
        gt_3=dict(n=len(hi), clean=sum(1 for r in hi if r["misses"] == 0), le1=sum(1 for r in hi if r["misses"] <= 1)))))


def _selftest() -> int:
    import unittest
    sys.path.insert(0, HERE)
    suite = unittest.defaultTestLoader.discover(os.path.join(HERE, "tests"), pattern="test_cla262*.py")
    res = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if res.wasSuccessful() else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    elif "--replay" in sys.argv:
        _replay()
    elif "--tickets" in sys.argv:
        _tickets()
    else:
        print(__doc__)
