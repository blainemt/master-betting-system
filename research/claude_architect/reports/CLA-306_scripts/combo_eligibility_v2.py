#!/usr/bin/env python3
"""CLA-306 prototype (v2): Kalshi combo eligibility registry, leg lint, ticket lint, pick lists.

NOT EXECUTED. The runner that wrote this file refuses python3. What ran is the jq in
stage_b_leg_lint_v2.jq, stage_c_ticket_lint_v2.jq and stage_d_picklists.jq (stage A is the
CLA-261 program, unchanged). This file is a port of those programs written by reading them;
test_combo_eligibility_v2.py asserts equality with the jq outputs saved in this folder.
First step for whoever picks this up, from this folder:
    python3 -m unittest test_combo_eligibility_v2 -v
Until that passes, the jq programs are the reference implementation.

Research prototype. It reads only the JSON / JSONL files named on the command line. It opens
no database, places nothing and sends no RFQ.

CLI (JSONL to stdout):
    python3 combo_eligibility_v2.py registry <series_table.json>
    python3 combo_eligibility_v2.py lint <registry.jsonl> <legs.jsonl>
    python3 combo_eligibility_v2.py tickets <shadow_ticket_legs_v2.jsonl> [outcomes.jsonl]
    python3 combo_eligibility_v2.py picks <leg_rows_v2.jsonl> [cfg.json]

Candidate leg (input to lint): {"ticker", "side", "ask", "bid"?, "cal_p"?, "tip"?,
"logged_at"?, "twin_ask"?, "twin_bid"?, "twin_age_min"?, "route_ask"?, "route_bid"?, "y"?}
plus pass-through keys (PASS_THROUGH).

Changes from the CLA-261 port (combo_eligibility.py):
  * the 90% tier compares the four-decimal rounded anchor with 0.90, not the raw double;
  * game-event classes (J_OTHER_YES, K_OTHER_NO) get WARN class_unvalidated_for_tier and can
    not carry secure90;
  * a twin quote older than 180 minutes is ignored for the protected-leg anchor;
  * new leg fields: registry_snapshot, threshold_tk, ladder_key, route_ask, route_bid,
    route_status, route_secure_px, twin_age_min, tier_class_ok, fair_mult, half_spread_cost;
  * new ticket fields: n_secure90, exp_miss, exp_miss_graded, half_spread_cost_sum,
    ask_over_fair, ret_per_dollar_clean, registry_snapshot, registry_stale, and three new
    ticket warnings (class_unvalidated_leg, registry_stale, exp_miss_ge_2);
  * stage D: rung ranks, exposure-cap states (switch player, never a tighter rung) and two
    pick lists per slate (Kalshi secure list, Dabble list of exactly 16).
Robustness fixes against the v1 port: registry rows missing `sport` or `yes_only` no longer
raise KeyError (jq reads a missing key as null).
"""
from __future__ import annotations

import json
import math
import re
import sys
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

# ---- constants (one-line evidence note each) -------------------------------------------
CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")  # brief scope: six core sports
SPORT_PREFIXES = (("NCAAMB", "ncaab"), ("NCAAWB", "wcbb"), ("NCAAF", "ncaaf"), ("NBA", "nba"),
                  ("NFL", "nfl"), ("NHL", "nhl"), ("MLB", "mlb"))  # order matters
SNAPSHOT = "2026-12-26T17:00:00-08:00"  # GB-145 series_table.json pull time
TIGHT_WIDTH = 0.0501      # CLA-125: asks on books wider than 5c overstate hits
EMPTY_BOOK_BID = 0.30     # CLA-213: the wide-quote cliff is a bid under 30c
ASK_BLOCK = 1             # an ask of 1.00 adds no payout
ASK_MAKER_RISK = 0.99     # GB-145 finding 3: 99c+ legs can drive the best maker away
NO_BID_HAIRCUT_STD = 0.01  # CLA-103: standard ask sits about 1 point above the mid
FALLBACK_HAIRCUT = 0.03   # CLA-215: protected ask sits about 3c above the twin mid; wide books
SECURE_P = 0.90           # the 90% leg floor
PROT_SECURE_ASK = 0.96    # CLA-215 / CLA-261: protected YES at 96c+ hit 35 of 35, 90-96c 87%
BOOSTER_LO, BOOSTER_HI = 0.80, 0.98  # GB-145 booster definition (tight 80-98c sides)
TWIN_MAX_AGE_MIN = 180    # CLA-306: tracker twin quotes run a median 97 minutes old on Dec 27
DABBLE_N = 16             # standing rule: a Dabble slip is always exactly 16 legs
PASS_THROUGH = ("player", "market", "threshold", "team", "game_id", "d", "hold", "tag",
                "ticket", "tb")
LEG_SCHEMA = "cla306.combo_elig.leg.v2"
TICKET_SCHEMA = "cla306.combo_elig.ticket.v2"
PICK_SCHEMA = "cla306.combo_elig.picklist.v1"
CAP_SCHEMA = "cla306.combo_elig.cap.v1"

R_NON_CORE = "non_core_sport"
R_NCAAB = "ncaab_excluded_on_kalshi"
R_NOT_LISTED = "series_not_in_collection_snapshot"
R_FUTURES = "futures_series"
R_YES_ONLY = "no_side_on_yes_only_event"
R_ROUTE = "yes_prop_needs_prot:route_to_twin"
R_SWITCH = "yes_prop_no_prot_series:switch_leg"
W_NO_ON_PROT = "no_side_on_prot_series:use_standard_twin"
W_PRECISE = "precise_ladder"
W_CLASS = "class_unvalidated_for_tier"
R_ASK_100 = "ask_at_100"
W_ASK_99 = "ask_99_plus_maker_risk"
R_EMPTY = "empty_book"
W_WIDE = "wide_quote"
W_NO_BID = "no_bid"
W_NO_ASK = "no_ask"
W_LATE = "quote_at_or_after_tip"

_NUM_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")


# ---- jq-compatible helpers --------------------------------------------------------------
def jq_round(x: float) -> int:
    """C round(): half away from zero, which is what jq `round` does (Python round is banker's)."""
    a = abs(x)
    f = math.floor(a)
    r = f + 1 if (a - f) >= 0.5 else f
    return int(-r if x < 0 else r)


def r4(x: Optional[float]) -> Optional[float]:
    return None if x is None else jq_round(x * 10000) / 10000


def r2(x: Optional[float]) -> Optional[float]:
    return None if x is None else jq_round(x * 100) / 100


def _alt(x: Any, fallback: Any = None) -> Any:
    """jq `x // fallback`: null and false both give the fallback; 0 and "" are kept."""
    return fallback if (x is None or x is False) else x


def jq_tonumber(s: Any) -> Optional[float]:
    """jq `try tonumber catch null` for a ticker part. Integral values come back as int so the
    JSON text matches jq (40, not 40.0). Plain decimal and exponent forms only."""
    if isinstance(s, bool):
        return None
    if isinstance(s, (int, float)):
        return s
    if not isinstance(s, str) or not _NUM_RE.match(s):
        return None
    v = float(s)
    if v == int(v) and abs(v) < 1e15:
        return int(v)
    return v


def _strip_kx(series: str) -> str:
    return series[2:] if series.startswith("KX") else series


def sp_of(series: str) -> Tuple[str, str]:
    u = _strip_kx(series)
    for prefix, sport in SPORT_PREFIXES:
        if u.startswith(prefix):
            return sport, prefix
    return "other", ""


def parse_series(series: str) -> Tuple[str, str, bool]:
    """(sport, family, is_prot). Family is the series minus KX, sport prefix and a trailing PROT."""
    sport, prefix = sp_of(series)
    rest = _strip_kx(series)[len(prefix):]
    prot = rest.endswith("PROT")
    fam = rest[:len(rest) - 4] if prot else rest
    return sport, fam, prot


def kind_of(fam: str) -> str:
    if "TOTAL" in fam:
        return "total"
    if "SPREAD" in fam or "WINMARGIN" in fam:
        return "spread"
    if fam in ("GAME", "1H", "1Q", "1P"):
        return "ml"
    if fam in ("", "FINALIST", "SF"):
        return "futures"
    if fam in ("RACE", "OT", "F10G", "FIRSTTDTEAM", "TEAMFIRSTTD"):
        return "game_event"
    return "prop"


def elig_class(kind: str, yes: bool, prot: bool) -> str:
    if kind == "prop":
        if yes:
            return "A_PROT_YES" if prot else "B_STD_YES"
        return "C_NO_CEIL"
    if kind == "total":
        return "D_TOT_YES" if yes else "E_TOT_NO"
    if kind == "spread":
        return "F_SPR_YES" if yes else "G_SPR_NO"
    if kind == "ml":
        return "H_ML_YES" if yes else "I_ML_NO"
    return "J_OTHER_YES" if yes else "K_OTHER_NO"


def tier_class_ok(cl: str) -> bool:
    """jq test("^[A-I]_"): classes A to I have placed-leg evidence at 90c+; J and K do not."""
    return len(cl) >= 2 and "A" <= cl[0] <= "I" and cl[1] == "_"


# ---- stage A: series registry (unchanged from CLA-261) ----------------------------------
def build_registry(table: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Port of CLA-261 stage_a_registry.jq. `table` is the parsed GB-145 series_table.json array."""
    known = set(r["series"] for r in table)
    out = []
    for r in table:
        s = r["series"]
        sport, fam, prot = parse_series(s)
        kind = kind_of(fam)
        core = sport in CORE_SPORTS
        base = s[:len(s) - 4]
        yes_only = r.get("yes_only") != ""      # jq: a missing key is null, and null != "" is true
        label = r.get("sport")
        out.append({
            "reg": True, "v": 1, "snapshot": SNAPSHOT, "series": s, "sport": sport,
            "sport_label": label, "label_blank": label == "", "core": core, "fam": fam,
            "kind": kind if core else "non_core", "precise": "PRECISE" in fam, "is_prot": prot,
            "yes_only": yes_only, "sides": ["yes"] if yes_only else ["yes", "no"],
            "prot_twin": (s + "PROT") if ((not prot) and (s + "PROT") in known) else None,
            "std_twin": base if (prot and base in known) else None,
            "markets": r.get("markets"), "dates": r.get("dates"), "d80": r.get("d80"),
            "d90": r.get("d90"), "dyes": r.get("dyes"), "dno": r.get("dno"),
            "dprotyes": r.get("dprotyes"), "a80": r.get("a80"), "a90": r.get("a90"),
        })
    return out


# ---- stage B v2: leg lint ---------------------------------------------------------------
def lint_leg(leg: Dict[str, Any], reg: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Port of `lint($reg)` in stage_b_leg_lint_v2.jq. `reg` maps series -> registry row."""
    ticker = leg["ticker"]
    tp = ticker.split("-")
    ser = tp[0]
    sport, fam, prot = parse_series(ser)
    kind = kind_of(fam)
    side = leg["side"].lower()
    yes = side == "yes"
    rg = reg.get(ser)
    iscore = sport in CORE_SPORTS
    cl = elig_class(kind, yes, prot)
    tierok = tier_class_ok(cl)
    ask = leg.get("ask")
    bid = leg.get("bid")
    tip = leg.get("tip")
    logged_at = leg.get("logged_at")
    twin_ask = leg.get("twin_ask")
    twin_bid = leg.get("twin_bid")
    twin_age = leg.get("twin_age_min")
    route_ask = leg.get("route_ask")
    route_bid = leg.get("route_bid")
    cal_p = leg.get("cal_p")

    thr = jq_tonumber(tp[3]) if (kind == "prop" and len(tp) >= 4) else None
    lk = (tp[1] + "|" + tp[2] + "|" + fam + "|" + side) if thr is not None else None

    w = (ask - bid) if (bid is not None and ask is not None) else None
    if ask is None:
        qs = "no_ask"
    elif bid is None:
        qs = "no_bid"
    elif bid < EMPTY_BOOK_BID:
        qs = "empty_book"
    elif w > TIGHT_WIDTH:
        qs = "wide"
    else:
        qs = "tight"

    sfx = ticker[len(ser):]
    std_tk = (ser[:len(ser) - 4] + sfx) if prot else None
    prot_tk = None
    if (not prot) and kind == "prop" and rg is not None and rg.get("prot_twin") is not None:
        prot_tk = rg["prot_twin"] + sfx

    bl: List[str] = []
    wn: List[str] = []
    if not iscore:
        bl.append(R_NON_CORE)
    if sport == "ncaab":
        bl.append(R_NCAAB)
    if iscore and rg is None:
        bl.append(R_NOT_LISTED)
    if iscore and kind == "futures":
        bl.append(R_FUTURES)
    if iscore and (not yes) and rg is not None and rg.get("yes_only"):
        bl.append(R_YES_ONLY)
    if iscore and cl == "B_STD_YES":
        bl.append(R_ROUTE if prot_tk is not None else R_SWITCH)
    if iscore and prot and (not yes):
        wn.append(W_NO_ON_PROT)
    if iscore and "PRECISE" in fam:
        wn.append(W_PRECISE)
    if iscore and (not tierok) and kind != "futures":
        wn.append(W_CLASS)
    if ask is not None and ask >= ASK_BLOCK:
        bl.append(R_ASK_100)
    elif ask is not None and ask >= ASK_MAKER_RISK:
        wn.append(W_ASK_99)
    if qs == "empty_book":
        bl.append(R_EMPTY)
    elif qs == "wide":
        wn.append(W_WIDE)
    elif qs == "no_bid":
        wn.append(W_NO_BID)
    elif qs == "no_ask":
        wn.append(W_NO_ASK)
    if tip is not None and logged_at is not None and logged_at[0:19] >= tip[0:19]:
        wn.append(W_LATE)

    st = "BLOCK" if bl else ("WARN" if wn else "PASS")
    if bl == [R_ROUTE]:
        act = "route_to_prot_twin"
    elif bl == [R_SWITCH]:
        act = "switch_leg"
    elif bl:
        act = "drop"
    elif W_NO_ON_PROT in wn:
        act = "route_to_std_twin"
    else:
        act = "use"

    tw = (twin_ask is not None and twin_bid is not None and (twin_ask - twin_bid) <= TIGHT_WIDTH
          and (twin_age is None or twin_age <= TWIN_MAX_AGE_MIN))
    if ask is None:
        an, an_src = None, "no_ask"
    elif cl == "A_PROT_YES" and tw:
        an, an_src = (twin_ask + twin_bid) / 2, "twin_mid"
    elif qs == "tight":
        an, an_src = (ask + bid) / 2, "own_mid"
    elif qs == "no_bid" and cl != "A_PROT_YES":
        an, an_src = ask - NO_BID_HAIRCUT_STD, "ask_minus_1c"
    else:
        an, an_src = ask - FALLBACK_HAIRCUT, "ask_minus_3c"
    pa = r4(an)                                  # v2: every tier test uses the rounded anchor

    cb = cal_p is not None and pa is not None and cal_p < pa
    spx = (pa is not None and pa >= SECURE_P
           and (cl != "A_PROT_YES" or (ask is not None and ask >= PROT_SECURE_ASK)))
    sec = spx and tierok and st != "BLOCK" and qs == "tight" and (W_LATE not in wn)

    if act == "route_to_prot_twin":
        route = prot_tk
        rst: Optional[str] = "route_quoted" if route_ask is not None else "route_not_quoted"
    elif act == "route_to_std_twin":
        route, rst = std_tk, None
    else:
        route, rst = None, None
    rsec = (act == "route_to_prot_twin" and route_ask is not None
            and route_ask >= PROT_SECURE_ASK and route_ask < 1 and qs == "tight"
            and pa is not None and pa >= SECURE_P)

    priced = ask is not None and ask > 0 and pa is not None and pa > 0
    out: Dict[str, Any] = {
        "v": 2, "schema": LEG_SCHEMA, "ticker": ticker, "side": side, "series": ser,
        "sport": sport, "fam": fam, "kind": kind, "elig_class": cl, "is_prot": prot,
        "in_snapshot": rg is not None,
        "registry_snapshot": _alt(rg.get("snapshot")) if rg is not None else None,
        "game": tp[1] if len(tp) > 1 else None, "subject": tp[2] if len(tp) > 2 else None,
        "threshold_tk": thr, "ladder_key": lk,
        "struct_status": st, "block_reasons": bl, "warn_reasons": wn,
        "kalshi_combo_ok": st != "BLOCK", "kalshi_action": act, "route_ticker": route,
        "route_ask": _alt(route_ask), "route_bid": _alt(route_bid), "route_status": rst,
        "route_secure_px": rsec,
        "ask": ask, "bid": _alt(bid), "width": r4(w), "quote_status": qs,
        "twin_ask": _alt(twin_ask), "twin_bid": _alt(twin_bid), "twin_age_min": _alt(twin_age),
        "cal_p": _alt(cal_p), "cal_below_anchor": cb, "p_anchor": pa, "p_anchor_source": an_src,
        "p_leg": pa, "secure90": sec, "secure90_px": spx, "tier_class_ok": tierok,
        "booster_band": (ask is not None and ask >= BOOSTER_LO and ask <= BOOSTER_HI
                         and qs == "tight" and st != "BLOCK"),
        "mult_naive": r4(1 / ask) if (ask is not None and ask > 0) else None,
        "fair_mult": r4(1 / pa) if (pa is not None and pa > 0) else None,
        "half_spread_cost": r4(math.log(ask / pa)) if priced else None,
        "dabble_ok": (iscore and kind != "futures" and qs != "empty_book"
                      and ask is not None and ask < 1),
        "quote_ts": _alt(logged_at), "tip": _alt(tip), "outcome": _alt(leg.get("y")),
        "graded_at": None,
    }
    for k in PASS_THROUGH:
        if leg.get(k) is not None:
            out[k] = leg[k]
    return out


def lint_stream(rows: Iterable[Dict[str, Any]]) -> Iterator[Dict[str, Any]]:
    """Port of the stage B main: registry rows (key `reg`) update the lookup, `tmeta` rows pass
    through unchanged, every other row is linted against the registry seen so far. Registry
    rows must therefore come first in the stream."""
    reg: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        if "reg" in r:
            reg[r["series"]] = r
        elif "tmeta" in r:
            yield r
        else:
            yield lint_leg(r, reg)


# ---- stage C v2: ticket lint ------------------------------------------------------------
def _has_warn(legs: List[Dict[str, Any]], w: str) -> bool:
    return any(w in (x.get("warn_reasons") or []) for x in legs)


def _jq_add(vals: List[float]) -> Optional[float]:
    """jq `add`: null on an empty list, else a left-to-right sum starting from the first item."""
    acc: Optional[float] = None
    for v in vals:
        acc = v if acc is None else acc + v
    return acc


def lint_tickets(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Port of stage_c_ticket_lint_v2.jq. Input rows: `tmeta` rows, leg-lint v2 rows carrying
    `ticket`, and outcome rows (no `ticket`, `outcome` not null) joined by ticker|side."""
    metas: List[Dict[str, Any]] = []
    by_ticket: Dict[Any, List[Dict[str, Any]]] = {}
    ymap: Dict[str, Any] = {}
    for r in rows:
        if "tmeta" in r:
            metas.append(r)
        elif "ticket" in r:
            by_ticket.setdefault(r["ticket"], []).append(r)
        elif r.get("outcome") is not None:
            ymap[r["ticker"] + "|" + r["side"]] = r["outcome"]

    out = []
    for m in metas:
        legs = []
        for x in by_ticket.get(m.get("ticket"), []):
            y = dict(x)
            y["outcome"] = _alt(ymap.get(x["ticker"] + "|" + x["side"]))
            legs.append(y)
        n = len(legs)
        blocked = [x for x in legs if x["struct_status"] == "BLOCK"]
        warned = [x for x in legs if x["struct_status"] == "WARN"]
        game_counts: Dict[Any, int] = {}
        for x in legs:
            game_counts[x.get("game")] = game_counts.get(x.get("game"), 0) + 1
        g = list(game_counts.values())
        subj: Dict[str, int] = {}
        for x in legs:
            if x["kind"] == "prop" and x.get("subject") is not None:
                key = (x.get("game") or "") + "|" + x["subject"]
                subj[key] = subj.get(key, 0) + 1
        spp = sum(k * (k - 1) // 2 for k in subj.values() if k > 1)
        priced = [x for x in legs if x.get("p_leg") is not None and x["p_leg"] > 0]
        pall: float = 1
        for x in priced:
            pall = pall * x["p_leg"]
        odds_sum = _jq_add([(1 - x["p_leg"]) / x["p_leg"] for x in priced])
        ple1 = pall * (1 + (odds_sum if odds_sum is not None else 0))
        em = _alt(_jq_add([1 - x["p_leg"] for x in priced]), 0)
        emg = _alt(_jq_add([1 - x["p_leg"] for x in priced if x["outcome"] is not None]), 0)
        hc = _alt(_jq_add([x["half_spread_cost"] for x in legs
                           if x.get("half_spread_cost") is not None]), 0)
        nm: float = 1
        for x in legs:
            if x.get("ask") is not None and x["ask"] > 0:
                nm = nm / x["ask"]
        nstd = sum(1 for x in legs if x["elig_class"] == "B_STD_YES")
        max_g = max(g) if g else 0
        snaps = [x["registry_snapshot"][0:10] for x in legs
                 if x.get("registry_snapshot") is not None]
        rsnap = min(snaps) if snaps else None
        slate = m.get("slate")
        stale = rsnap is not None and slate is not None and rsnap < slate
        fill = m.get("fill_multiple")
        fm = _alt(fill, m.get("posted_mult"))     # jq: $m.fill_multiple // $m.posted_mult

        tb: List[str] = []
        if m.get("protected_picks") is not True:
            tb.append("protected_picks_not_confirmed")
        if blocked:
            tb.append("blocked_legs")
        if nstd > 0:
            tb.append("unprotected_yes_prop")
        tw: List[str] = []
        if max_g > 1:
            tw.append("same_game_legs")
        if spp > 0:
            tw.append("same_player_pairs")
        if _has_warn(legs, W_ASK_99):
            tw.append("ask_99_plus_leg")
        if _has_warn(legs, W_LATE):
            tw.append("in_play_leg")
        if _has_warn(legs, W_WIDE):
            tw.append("wide_quote_leg")
        if _has_warn(legs, W_NO_ON_PROT):
            tw.append("no_on_prot_series")
        if _has_warn(legs, W_CLASS):
            tw.append("class_unvalidated_leg")
        if stale:
            tw.append("registry_stale")
        if em >= 2:
            tw.append("exp_miss_ge_2")

        reasons: Dict[str, int] = {}
        for x in blocked:
            for k in x["block_reasons"]:
                reasons[k] = reasons.get(k, 0) + 1
        weakest = None
        if priced:
            wk = min(priced, key=lambda x: x["p_leg"])  # first minimum, as jq min_by
            weakest = {"ticker": wk["ticker"], "side": wk["side"], "p_leg": wk["p_leg"]}
        out.append({
            "v": 2, "schema": TICKET_SCHEMA, "ticket": m.get("ticket"), "slate": slate,
            "ts_utc": m.get("ts_utc"), "protected_picks": m.get("protected_picks"), "n_legs": n,
            "n_block": len(blocked), "n_warn": len(warned),
            "block_reasons": [{"k": k, "n": reasons[k]} for k in sorted(reasons)],
            "n_std_yes_props": nstd,
            "n_prot_yes": sum(1 for x in legs if x["elig_class"] == "A_PROT_YES"),
            "n_secure90_px": sum(1 for x in legs if x.get("secure90_px")),
            "n_secure90": sum(1 for x in legs if x.get("secure90")),
            "n_games": len(g), "max_legs_one_game": max_g, "same_game_extra": n - len(g),
            "same_player_pairs": spp, "sports": sorted(set(x["sport"] for x in legs)),
            "p_all_hit": r4(pall), "p_at_most_one_miss": r4(ple1),
            "exp_miss": r4(em), "exp_miss_graded": r4(emg), "mult_naive": r2(nm),
            "posted_mult": m.get("posted_mult"), "fill_multiple": fill,
            "fill_credit": r4(fill / nm) if (fill is not None and nm > 0) else None,
            "half_spread_cost_sum": r4(hc), "ask_over_fair": r4(math.exp(0 - hc)),
            "ret_per_dollar_clean": r4(fm * pall) if fm is not None else None,
            "stake_usd": m.get("stake"), "weakest": weakest,
            "registry_snapshot": rsnap, "registry_stale": stale,
            "ticket_status": "BLOCK" if tb else ("WARN" if tw else "PASS"),
            "ticket_block_reasons": tb, "ticket_warn_reasons": tw,
            "prebet_audit_verdict": m.get("prebet_audit_verdict"),
            "n_graded": sum(1 for x in legs if x["outcome"] is not None),
            "n_miss": sum(1 for x in legs if x["outcome"] is not None and x["outcome"] == 0),
            "n_graded_block": sum(1 for x in blocked if x["outcome"] is not None),
            "n_miss_block": sum(1 for x in blocked if x["outcome"] is not None and x["outcome"] == 0),
        })
    return out


# ---- stage D: rung ranks, exposure caps, pick lists -------------------------------------
def _skey(x: Dict[str, Any]) -> str:
    g = _alt(x.get("game"), "na")
    tail = x["subject"] if (x.get("kind") == "prop" and x.get("subject") is not None) else x["series"]
    return g + "|" + tail


def _pick(cands: List[Dict[str, Any]], n: int, per_game: int) -> List[Dict[str, Any]]:
    """Greedy pass in sorted order: at most one leg per subject and `per_game` legs per game."""
    out: List[Dict[str, Any]] = []
    seen_subj: Dict[str, int] = {}
    per: Dict[str, int] = {}
    for x in cands:
        gk = _alt(x.get("game"), "na")
        sk = _skey(x)
        if len(out) >= n or sk in seen_subj or per.get(gk, 0) >= per_game:
            continue
        out.append(x)
        seen_subj[sk] = 1
        per[gk] = per.get(gk, 0) + 1
    return out


def _summ(picked: List[Dict[str, Any]], slate: Any, name: str, nreq: int, ncand: int,
          exact: bool) -> Dict[str, Any]:
    n = len(picked)
    if exact and n != nreq:
        status = "DABBLE_NOT_16"
    elif n < nreq:
        status = "SHORT"
    else:
        status = "OK"
    q = [] if status == "DABBLE_NOT_16" else picked
    pall: Optional[float] = None
    if q:
        pall = 1
        for x in q:
            pall = pall * x["p_leg"]
    return {
        "v": 1, "schema": PICK_SCHEMA, "slate": slate, "list": name, "n_requested": nreq,
        "n_candidates": ncand, "n": len(q), "status": status,
        "n_games": len(set(x.get("game") for x in q)),
        "p_all_hit": r4(pall) if q else None,
        "exp_miss": r4(_jq_add([1 - x["p_leg"] for x in q])) if q else None,
        "min_p_leg": min(x["p_leg"] for x in q) if q else None,
        "n_graded": sum(1 for x in q if x.get("outcome") is not None),
        "n_hit": sum(1 for x in q if x.get("outcome") == 1),
        "legs": [{"ticker": x["ticker"], "side": x["side"], "p_leg": x["p_leg"],
                  "ask": x.get("ask"), "game": x.get("game"), "subject": x.get("subject"),
                  "elig_class": x.get("elig_class"), "rung_rank": x.get("rung_rank"),
                  "outcome": x.get("outcome")} for x in q],
    }


def _tighter(side: str, thr: Any, capped_thr: Any) -> bool:
    """A NO ceiling is tighter at a lower threshold; a YES floor is tighter at a higher one."""
    return (thr < capped_thr) if side == "no" else (thr > capped_thr)


def annotate_caps(legs: List[Dict[str, Any]], capped: List[str]) -> List[Dict[str, Any]]:
    """Add rung_rank, cap_state and subject_capped to the leg rows of one slate.
    `capped` holds "ticker|side" strings with the side in lower case."""
    cap_set = set(capped)
    c_rows = [x for x in legs if (x["ticker"] + "|" + x["side"]) in cap_set]
    th: Dict[str, List[Any]] = {}
    for x in legs:
        if x.get("ladder_key") is not None:
            th.setdefault(x["ladder_key"], [])
            if x["threshold_tk"] not in th[x["ladder_key"]]:
                th[x["ladder_key"]].append(x["threshold_tk"])
    for k in th:
        th[k].sort()
    out = []
    for r in legs:
        key = r["ticker"] + "|" + r["side"]
        lk = r.get("ladder_key")
        rk = None
        if lk is not None:
            u = th[lk]
            i = u.index(r["threshold_tk"])
            rk = (len(u) - i) if r["side"] == "no" else (i + 1)
        if key in cap_set:
            cs: Optional[str] = "rung_at_exposure_cap"
        elif lk is not None and any(c.get("ladder_key") == lk
                                    and c.get("threshold_tk") == r["threshold_tk"] for c in c_rows):
            cs = "same_rung_as_capped"
        elif lk is not None and any(c.get("ladder_key") == lk
                                    and _tighter(r["side"], r["threshold_tk"], c["threshold_tk"])
                                    for c in c_rows):
            cs = "tighter_rung_than_capped"
        else:
            cs = None
        sc = any(c.get("game") == r.get("game") and c.get("subject") is not None
                 and c.get("subject") == r.get("subject") and c.get("kind") == "prop"
                 and r.get("kind") == "prop" for c in c_rows)
        row = dict(r)
        row["rung_rank"] = rk
        row["cap_state"] = cs
        row["subject_capped"] = sc
        out.append(row)
    return out


def _slate_sort_key(d: Any) -> Tuple[int, Any]:
    """jq group_by key order for a null or string slate: null first, then strings ascending."""
    return (0, "") if d is None else (1, d)


def build_picklists(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Port of stage_d_picklists.jq. `rows` are leg v2 rows plus an optional config row
    {"cfg": true, "capped": [...], "kalshi_n": 8, "kalshi_max_per_game": 1,
     "dabble_max_per_game": 2, "p_max": 1}. Per slate (`d`) the output is the Kalshi secure
    list, the Dabble list of exactly 16 (or status DABBLE_NOT_16 with no legs), then one cap
    row for every leg touched by an exposure cap."""
    rows = list(rows)
    cfgs = [r for r in rows if "cfg" in r]
    cfg = cfgs[0] if cfgs else {}
    cap = _alt(cfg.get("capped"), [])
    kn = _alt(cfg.get("kalshi_n"), 8)
    kg = _alt(cfg.get("kalshi_max_per_game"), 1)
    dg = _alt(cfg.get("dabble_max_per_game"), 2)
    pmax = _alt(cfg.get("p_max"), 1)
    legs = [r for r in rows if "cfg" not in r]
    slates: Dict[Any, List[Dict[str, Any]]] = {}
    for r in legs:
        slates.setdefault(r.get("d"), []).append(r)

    def sort_key(x: Dict[str, Any]) -> Tuple[float, str, str]:
        return (0 - x["p_leg"], x["ticker"], x["side"])

    out: List[Dict[str, Any]] = []
    for d in sorted(slates, key=_slate_sort_key):
        ann = annotate_caps(slates[d], cap)

        def free(x: Dict[str, Any]) -> bool:
            return (x["cap_state"] is None and (not x["subject_capped"])
                    and x.get("p_leg") is not None and x["p_leg"] <= pmax)

        k_c = sorted([x for x in ann if x.get("secure90") and free(x)], key=sort_key)
        d_c = sorted([x for x in ann if x.get("dabble_ok") and free(x)], key=sort_key)
        out.append(_summ(_pick(k_c, kn, kg), d, "kalshi_secure", kn, len(k_c), False))
        out.append(_summ(_pick(d_c, DABBLE_N, dg), d, "dabble16", DABBLE_N, len(d_c), True))
        for x in ann:
            if x["cap_state"] is not None or x["subject_capped"]:
                out.append({
                    "v": 1, "schema": CAP_SCHEMA, "slate": d, "ticker": x["ticker"],
                    "side": x["side"], "ladder_key": x.get("ladder_key"),
                    "threshold_tk": x.get("threshold_tk"), "rung_rank": x["rung_rank"],
                    "cap_state": x["cap_state"], "subject_capped": x["subject_capped"],
                    "cap_action": "switch_player", "p_leg": x.get("p_leg"), "ask": x.get("ask"),
                    "struct_status": x.get("struct_status"),
                    "quote_status": x.get("quote_status"), "secure90": x.get("secure90"),
                    "outcome": x.get("outcome"),
                })
    return out


# ---- post-mortem join -------------------------------------------------------------------
def apply_outcomes(shadow_rows: Iterable[Dict[str, Any]], outcome_rows: Iterable[Dict[str, Any]],
                   graded_at: Optional[str] = None) -> List[Dict[str, Any]]:
    """Fill `outcome` (1 hit, 0 miss) and `graded_at` on leg shadow rows, joined by ticker|side.
    Not part of the jq stages. Do not run it on games dated Dec 27, 2026 or later until the
    holdout lock is lifted."""
    ymap: Dict[str, Any] = {}
    for r in outcome_rows:
        y = r.get("outcome", r.get("y"))
        if y is not None:
            ymap[r["ticker"] + "|" + r["side"].lower()] = (y, r.get("graded_at", graded_at))
    out = []
    for row in shadow_rows:
        key = row["ticker"] + "|" + row["side"]
        if key in ymap:
            row = dict(row)
            row["outcome"], row["graded_at"] = ymap[key]
        out.append(row)
    return out


# ---- IO ---------------------------------------------------------------------------------
def read_jsonl(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def dumps(row: Dict[str, Any]) -> str:
    return json.dumps(row, separators=(",", ":"), ensure_ascii=False)


def main(argv: List[str]) -> int:
    if len(argv) >= 3 and argv[1] == "registry":
        with open(argv[2], "r", encoding="utf-8") as fh:
            rows = build_registry(json.load(fh))
    elif len(argv) >= 4 and argv[1] == "lint":
        rows = list(lint_stream(read_jsonl(argv[2]) + read_jsonl(argv[3])))
    elif len(argv) >= 3 and argv[1] == "tickets":
        extra = read_jsonl(argv[3]) if len(argv) >= 4 else []
        rows = lint_tickets(read_jsonl(argv[2]) + extra)
    elif len(argv) >= 3 and argv[1] == "picks":
        cfg = read_jsonl(argv[3]) if len(argv) >= 4 else []
        rows = build_picklists(cfg + read_jsonl(argv[2]))
    else:
        sys.stdout.write(__doc__ or "")
        return 2
    for row in rows:
        sys.stdout.write(dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
