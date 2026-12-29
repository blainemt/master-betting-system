#!/usr/bin/env python3
"""CLA-261 prototype: Kalshi combo eligibility registry, leg lint and ticket lint (shadow only).

NOT EXECUTED in the authoring run: the runner refuses python3. What ran is the jq in
stage_a_registry.jq, stage_b_leg_lint.jq and stage_c_ticket_lint.jq. This file is a port
of those three programs, and test_combo_eligibility.py asserts equality with their outputs.
First test (from this folder):  python3 -m unittest test_combo_eligibility -v

Research prototype. It reads only the JSON / JSONL files named on the command line. It
opens no database, places nothing and sends no RFQ.

CLI (JSONL to stdout):
    python3 combo_eligibility.py registry <series_table.json>
    python3 combo_eligibility.py lint <registry.jsonl> <legs.jsonl>
    python3 combo_eligibility.py tickets <shadow_ticket_legs.jsonl> [outcomes.jsonl]

Candidate leg (input to lint): {"ticker", "side", "ask", "bid"?, "cal_p"?, "tip"?,
"logged_at"?, "twin_ask"?, "twin_bid"?, "y"?} plus pass-through keys (PASS_THROUGH).
"""
from __future__ import annotations

import json
import math
import sys
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

# ---- constants (one-line evidence note each) -------------------------------------------
CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")  # brief scope: six core sports
SPORT_PREFIXES = (("NCAAMB", "ncaab"), ("NCAAWB", "wcbb"), ("NCAAF", "ncaaf"), ("NBA", "nba"),
                  ("NFL", "nfl"), ("NHL", "nhl"), ("MLB", "mlb"))  # order matters (NCAAF before NBA/NFL)
SNAPSHOT = "2026-12-26T17:00:00-08:00"  # GB-145 series_table.json pull time
TIGHT_WIDTH = 0.0501      # CLA-125: asks on books wider than 5c overstate hits
EMPTY_BOOK_BID = 0.30     # CLA-213: the wide-quote cliff is a bid under 30c
ASK_BLOCK = 1             # an ask of 1.00 adds no payout (three Dec 26 legs were logged there)
ASK_MAKER_RISK = 0.99     # GB-145 finding 3: 99c+ legs can drive the best maker away
NO_BID_HAIRCUT_STD = 0.01  # CLA-103 / tracked panel: standard ask sits about 1 point above the mid
FALLBACK_HAIRCUT = 0.03   # CLA-215: protected ask sits about 3c above the twin mid; also wide books
SECURE_P = 0.90           # the 90% leg floor
PROT_SECURE_ASK = 0.96    # CLA-215 and CLA-261 replay: protected YES at 96c+ hit 35 of 35, 90-96c 87%
BOOSTER_LO, BOOSTER_HI = 0.80, 0.98  # GB-145 booster definition (tight 80-98c sides)
PASS_THROUGH = ("player", "market", "threshold", "team", "game_id", "d", "hold", "tag", "ticket")
LEG_SCHEMA = "cla261.combo_elig.leg.v1"
TICKET_SCHEMA = "cla261.combo_elig.ticket.v1"

R_NON_CORE = "non_core_sport"
R_NCAAB = "ncaab_excluded_on_kalshi"
R_NOT_LISTED = "series_not_in_collection_snapshot"
R_FUTURES = "futures_series"
R_YES_ONLY = "no_side_on_yes_only_event"
R_ROUTE = "yes_prop_needs_prot:route_to_twin"
R_SWITCH = "yes_prop_no_prot_series:switch_leg"
W_NO_ON_PROT = "no_side_on_prot_series:use_standard_twin"
W_PRECISE = "precise_ladder"
R_ASK_100 = "ask_at_100"
W_ASK_99 = "ask_99_plus_maker_risk"
R_EMPTY = "empty_book"
W_WIDE = "wide_quote"
W_NO_BID = "no_bid"
W_NO_ASK = "no_ask"
W_LATE = "quote_at_or_after_tip"


# ---- jq-compatible helpers --------------------------------------------------------------
def jq_round(x: float) -> int:
    """C round(): half away from zero, which is what jq `round` does (Python round is banker's)."""
    a = abs(x)
    f = math.floor(a)
    r = f + 1 if (a - f) >= 0.5 else f
    return -r if x < 0 else r


def r4(x: Optional[float]) -> Optional[float]:
    return None if x is None else jq_round(x * 10000) / 10000


def r2(x: Optional[float]) -> Optional[float]:
    return None if x is None else jq_round(x * 100) / 100


def _alt(x: Any) -> Any:
    """jq `x // null`: null and false both become null; 0 and "" are kept."""
    return None if (x is None or x is False) else x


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


# ---- stage A: series registry -----------------------------------------------------------
def build_registry(table: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Port of stage_a_registry.jq. `table` is the parsed GB-145 series_table.json array."""
    known = set(r["series"] for r in table)
    out = []
    for r in table:
        s = r["series"]
        sport, fam, prot = parse_series(s)
        kind = kind_of(fam)
        core = sport in CORE_SPORTS
        base = s[:len(s) - 4]
        yes_only = r["yes_only"] != ""
        out.append({
            "reg": True, "v": 1, "snapshot": SNAPSHOT, "series": s, "sport": sport,
            "sport_label": r["sport"], "label_blank": r["sport"] == "", "core": core, "fam": fam,
            "kind": kind if core else "non_core", "precise": "PRECISE" in fam, "is_prot": prot,
            "yes_only": yes_only, "sides": ["yes"] if yes_only else ["yes", "no"],
            "prot_twin": (s + "PROT") if ((not prot) and (s + "PROT") in known) else None,
            "std_twin": base if (prot and base in known) else None,
            "markets": r.get("markets"), "dates": r.get("dates"), "d80": r.get("d80"),
            "d90": r.get("d90"), "dyes": r.get("dyes"), "dno": r.get("dno"),
            "dprotyes": r.get("dprotyes"), "a80": r.get("a80"), "a90": r.get("a90"),
        })
    return out


# ---- stage B: leg lint ------------------------------------------------------------------
def lint_leg(leg: Dict[str, Any], reg: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Port of `lint($reg)` in stage_b_leg_lint.jq. `reg` maps series -> registry row."""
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
    ask = leg.get("ask")
    bid = leg.get("bid")
    tip = leg.get("tip")
    logged_at = leg.get("logged_at")
    twin_ask = leg.get("twin_ask")
    twin_bid = leg.get("twin_bid")
    cal_p = leg.get("cal_p")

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

    tw = twin_ask is not None and twin_bid is not None and (twin_ask - twin_bid) <= TIGHT_WIDTH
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

    cb = cal_p is not None and an is not None and cal_p < an
    spx = an is not None and an >= SECURE_P and (cl != "A_PROT_YES" or ask >= PROT_SECURE_ASK)
    sec = spx and st != "BLOCK" and qs == "tight" and (W_LATE not in wn)

    if act == "route_to_prot_twin":
        route = prot_tk
    elif act == "route_to_std_twin":
        route = std_tk
    else:
        route = None

    out: Dict[str, Any] = {
        "v": 1, "schema": LEG_SCHEMA, "ticker": ticker, "side": side, "series": ser, "sport": sport,
        "fam": fam, "kind": kind, "elig_class": cl, "is_prot": prot, "in_snapshot": rg is not None,
        "game": tp[1] if len(tp) > 1 else None, "subject": tp[2] if len(tp) > 2 else None,
        "struct_status": st, "block_reasons": bl, "warn_reasons": wn,
        "kalshi_combo_ok": st != "BLOCK", "kalshi_action": act, "route_ticker": route,
        "ask": ask, "bid": _alt(bid), "width": r4(w), "quote_status": qs,
        "twin_ask": _alt(twin_ask), "twin_bid": _alt(twin_bid), "cal_p": _alt(cal_p),
        "cal_below_anchor": cb, "p_anchor": r4(an), "p_anchor_source": an_src, "p_leg": r4(an),
        "secure90": sec, "secure90_px": spx,
        "booster_band": (ask is not None and ask >= BOOSTER_LO and ask <= BOOSTER_HI
                         and qs == "tight" and st != "BLOCK"),
        "mult_naive": r4(1 / ask) if (ask is not None and ask > 0) else None,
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
    through unchanged, every other row is linted against the registry seen so far."""
    reg: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        if "reg" in r:
            reg[r["series"]] = r
        elif "tmeta" in r:
            yield r
        else:
            yield lint_leg(r, reg)


# ---- stage C: ticket lint ---------------------------------------------------------------
def _has_warn(legs: List[Dict[str, Any]], w: str) -> bool:
    return any(w in (x.get("warn_reasons") or []) for x in legs)


def lint_tickets(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Port of stage_c_ticket_lint.jq. Input rows: `tmeta` rows, leg-lint rows carrying `ticket`,
    and outcome rows (no `ticket`, `outcome` not null) joined by ticker|side."""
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
        odds_sum: Optional[float] = None
        for x in priced:
            t = (1 - x["p_leg"]) / x["p_leg"]
            odds_sum = t if odds_sum is None else odds_sum + t
        ple1 = pall * (1 + (odds_sum if odds_sum is not None else 0))
        nm: float = 1
        for x in legs:
            if x.get("ask") is not None and x["ask"] > 0:
                nm = nm / x["ask"]
        nstd = sum(1 for x in legs if x["elig_class"] == "B_STD_YES")
        max_g = max(g) if g else 0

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

        reasons: Dict[str, int] = {}
        for x in blocked:
            for k in x["block_reasons"]:
                reasons[k] = reasons.get(k, 0) + 1
        fill = m.get("fill_multiple")
        weakest = None
        if priced:
            wk = min(priced, key=lambda x: x["p_leg"])  # first minimum, as jq min_by
            weakest = {"ticker": wk["ticker"], "side": wk["side"], "p_leg": wk["p_leg"]}
        out.append({
            "v": 1, "schema": TICKET_SCHEMA, "ticket": m.get("ticket"), "slate": m.get("slate"),
            "ts_utc": m.get("ts_utc"), "protected_picks": m.get("protected_picks"), "n_legs": n,
            "n_block": len(blocked), "n_warn": len(warned),
            "block_reasons": [{"k": k, "n": reasons[k]} for k in sorted(reasons)],
            "n_std_yes_props": nstd,
            "n_prot_yes": sum(1 for x in legs if x["elig_class"] == "A_PROT_YES"),
            "n_secure90_px": sum(1 for x in legs if x.get("secure90_px")),
            "n_games": len(g), "max_legs_one_game": max_g, "same_game_extra": n - len(g),
            "same_player_pairs": spp, "sports": sorted(set(x["sport"] for x in legs)),
            "p_all_hit": r4(pall), "p_at_most_one_miss": r4(ple1), "mult_naive": r2(nm),
            "posted_mult": m.get("posted_mult"), "fill_multiple": fill,
            "fill_credit": r4(fill / nm) if (fill is not None and nm > 0) else None,
            "stake_usd": m.get("stake"), "weakest": weakest,
            "ticket_status": "BLOCK" if tb else ("WARN" if tw else "PASS"),
            "ticket_block_reasons": tb, "ticket_warn_reasons": tw,
            "prebet_audit_verdict": m.get("prebet_audit_verdict"),
            "n_graded": sum(1 for x in legs if x["outcome"] is not None),
            "n_miss": sum(1 for x in legs if x["outcome"] is not None and x["outcome"] == 0),
            "n_graded_block": sum(1 for x in blocked if x["outcome"] is not None),
            "n_miss_block": sum(1 for x in blocked if x["outcome"] is not None and x["outcome"] == 0),
        })
    return out


# ---- stage D: post-mortem join ----------------------------------------------------------
def apply_outcomes(shadow_rows: Iterable[Dict[str, Any]], outcome_rows: Iterable[Dict[str, Any]],
                   graded_at: Optional[str] = None) -> List[Dict[str, Any]]:
    """Fill `outcome` (1 hit, 0 miss) and `graded_at` on leg shadow rows, joined by ticker|side.
    Outcome rows carry `ticker`, `side` and `outcome` (or `y`). Unmatched rows are returned unchanged."""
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
    else:
        sys.stdout.write(__doc__ or "")
        return 2
    for row in rows:
        sys.stdout.write(dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
