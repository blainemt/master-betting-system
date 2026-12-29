#!/usr/bin/env python3
"""CLA-277 "Verdict" prototype: leg verdict, ticket verdict and experiment verdict.

STATUS: written against the jq reference programs in this folder
(stage_a_leg_verdict.jq, stage_b_ticket_verdict.jq, stage_c_decide.jq).
It was NOT executed in the runner that produced it (every python3 form was
refused there). The jq programs are the reference; tests/*_golden.* were
produced by the jq, and test_cla277_verdict.py asserts this port against them.
Run `python3 -m unittest test_cla277_verdict -v` from this folder before use.

Shadow only: nothing here places, blocks or reorders a bet. It reads quotes the
builder already holds and returns one record per leg / ticket / experiment.

Standing rules encoded as checks (never as choices):
  * six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB);
  * Protected Picks on for every Kalshi parlay (False blocks, None warns);
  * every YES player prop on Kalshi must be the *PROT twin;
  * a Dabble slip has exactly 16 legs;
  * stakes and payouts are in dollars.

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any, Dict, Iterable, List, Optional

LEG_SCHEMA = "cla277.verdict.leg.v1"
TICKET_SCHEMA = "cla277.verdict.ticket.v1"
EXPERIMENT_SCHEMA = "cla277.verdict.experiment.v1"
DISCOVERY_SCHEMA = "cla277.verdict.discovery.v1"
FEED = "CLA277-VERDICT"

CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")

# Leg thresholds (identical to the jq literals).
WIDTH_MAX = 0.0501        # tight quote: ask - bid <= 5c (tolerance for float noise)
FLOOR_90 = 0.8999         # ask >= 0.90
PROT_FLOOR_96 = 0.9599    # ask-only *PROT YES counts as 90%+ only at 96c+
PROT_HAIRCUT = 0.06       # ask-only *PROT YES: p_leg = ask - 6c (CLA-269)
ROSE = 0.0099             # mid rose 1c+ since the selection quote
FELL = -0.0299            # mid fell 3c+ since the selection quote
HZ_12H_MIN = 720
EARLY_MIN = 60
QUOTE_AGE_MIN = 360

# Ticket thresholds.
CURVE_KNOTS = ((20.0, 0.149), (300.0, 0.284), (3000.0, 0.407))
POSTED_WARN = 300
LEGS_WARN = 31
EXP_MISS_WARN = 2
DABBLE_LEGS = 16


# --------------------------------------------------------------------------
# jq-compatible helpers
# --------------------------------------------------------------------------
def _missing(v: Any) -> bool:
    """jq `//` treats null and false as missing (and nothing else: 0 stays)."""
    return v is None or v is False


def alt(v: Any, default: Any) -> Any:
    """jq `v // default`."""
    return default if _missing(v) else v


def jq_round(v: float) -> float:
    """C round(): half away from zero. Python round() is half-to-even."""
    a = abs(v)
    f = math.floor(a)
    r = f + 1 if (a - f) >= 0.5 else f
    return float(-r if v < 0 else r)


def rk(v: Optional[float], k: int) -> Optional[float]:
    """jq `(. * pow(10; k) | round) / pow(10; k)`, null-safe."""
    if v is None:
        return None
    s = math.pow(10, k)
    return jq_round(v * s) / s


def _log(x: float) -> float:
    if x > 0:
        return math.log(x)
    return -math.inf if x == 0 else math.nan


def _sqrt(x: float) -> float:
    return math.sqrt(x) if x >= 0 else math.nan


def _add(values: List[float]) -> Optional[float]:
    """jq `add`: left-to-right, null for an empty list (no compensated sum)."""
    acc: Optional[float] = None
    for x in values:
        acc = x if acc is None else acc + x
    return acc


def norm_sport(sport: Any) -> Any:
    if sport == "cbb":
        return "ncaab"
    if sport == "cfb":
        return "ncaaf"
    return sport


def is_core(sport: Any) -> bool:
    return sport in CORE_SPORTS


# --------------------------------------------------------------------------
# Stage A: leg verdict
# --------------------------------------------------------------------------
def hz_bucket(lead_min: Optional[float]) -> str:
    """Lead-time bucket. A null lead sorts below 0 in jq, so it reads as live."""
    if lead_min is None or lead_min < 0:
        return "live"
    if lead_min < 60:
        return "u60"
    if lead_min < 180:
        return "h1_3"
    if lead_min < 360:
        return "h3_6"
    if lead_min < 720:
        return "h6_12"
    if lead_min < 1440:
        return "h12_24"
    return "h24p"


def leg_verdict(row: Dict[str, Any]) -> Dict[str, Any]:
    """One decision row -> one cla277.verdict.leg.v1 record.

    Input fields: leg, ticker, sport, market, side, game_id, slate, venue, prot,
    lead_min, ask, bid, cal_p, quote_age_min, sel_ask, sel_bid; optional as_of,
    start_pt, player, y. ask/bid are the leg's own side.
    """
    sp = norm_sport(row.get("sport"))
    core = is_core(sp)
    market = row.get("market")
    pp = str(alt(market, "")).startswith("player_")
    prot = alt(row.get("prot"), False)
    side = row.get("side")
    if pp:
        if side == "yes":
            cls = "PROT_YES" if not _missing(prot) else "YES_PROP_UNPROT"
        else:
            cls = "NO_CEIL"
    elif market == "moneyline":
        cls = "ML"
    else:
        cls = "TAIL"

    ask = row.get("ask")
    bid = row.get("bid")
    two = ask is not None and bid is not None
    mid = (ask + bid) / 2 if two else None
    w = (ask - bid) if two else None
    tight = bool(two and w <= WIDTH_MAX)

    sel_ask = row.get("sel_ask")
    sel_bid = row.get("sel_bid")
    selok = sel_ask is not None and sel_bid is not None
    sel_mid = (sel_ask + sel_bid) / 2 if selok else None
    drift = (mid - sel_mid) if (selok and two) else None
    sel90 = bool(selok and sel_ask >= FLOOR_90 and (sel_ask - sel_bid) <= WIDTH_MAX)

    protask = bool(cls == "PROT_YES" and ask is not None and not two)
    if tight:
        p: Optional[float] = mid
        psrc: Optional[str] = "mid"
        c90 = bool(ask >= FLOOR_90)
    elif protask:
        p = ask - PROT_HAIRCUT
        psrc = "prot_ask_minus_6c"
        c90 = bool(ask >= PROT_FLOOR_96)
    else:
        p = None
        psrc = None
        c90 = False

    lead = row.get("lead_min")
    live = lead is None or lead < 0   # jq: null < 0 is true (fails closed)

    if not core:
        ka = "BLOCK_SPORT"
    elif live:
        ka = "BLOCK_LIVE"
    elif p is None:
        ka = "NO_PROB"
    elif cls == "YES_PROP_UNPROT":
        ka = "SWAP_TO_PROT"
    elif not c90:
        ka = "PROT_BELOW_96" if protask else "BELOW_90"
    else:
        ka = "ALLOW"

    if not core:
        da = "BLOCK_SPORT"
    elif live:
        da = "BLOCK_LIVE"
    elif p is None:
        da = "NO_PROB"
    else:
        da = "USE_P_LEG"

    cal_p = row.get("cal_p")
    flags: List[str] = []
    if lead is not None and lead >= HZ_12H_MIN:
        flags.append("HZ_12H_PLUS")
    if lead is not None and lead >= EARLY_MIN:
        flags.append("EARLY_60")
    if drift is not None and drift >= ROSE:
        flags.append("ROSE_1C")
    if drift is not None and drift <= FELL:
        flags.append("FELL_3C")
    if sel90 and ((ask is not None and ask < FLOOR_90) or (not tight)
                  or (drift is not None and drift <= FELL)):
        flags.append("RECHECK_FAIL")
    if cal_p is not None and c90 and cal_p < FLOOR_90:
        flags.append("MODEL_BELOW_90")
    if alt(row.get("quote_age_min"), 0) >= QUOTE_AGE_MIN:
        flags.append("QUOTE_AGE_6H")

    return {
        "schema": LEG_SCHEMA,
        "feed": FEED,
        "shadow_only": True,
        "as_of": alt(row.get("as_of"), None),
        "slate": row.get("slate"),
        "venue": alt(row.get("venue"), "kalshi"),
        "sport": sp,
        "game_id": row.get("game_id"),
        "start_pt": alt(row.get("start_pt"), None),
        "ticker": row.get("ticker"),
        "side": side,
        "leg": row.get("leg"),
        "player": alt(row.get("player"), None),
        "market": market,
        "cls": cls,
        "prot": prot,
        "lead_min": lead,
        "hz_bucket": hz_bucket(lead),
        "ask": ask,
        "bid": bid,
        "mid": rk(mid, 4),
        "width": rk(w, 4),
        "tight": tight,
        "p_leg": rk(p, 4),
        "p_leg_src": psrc,
        "p_model": cal_p,
        "hz_adjust": 0,
        "quote_age_min": alt(row.get("quote_age_min"), None),
        "sel_mid": rk(sel_mid, 4) if selok else None,
        "mid_drift": rk(drift, 4),
        "counts_as_90": c90,
        "flags": flags,
        "kalshi_action": ka,
        "dabble_action": da,
        "y": alt(row.get("y"), None),
    }


# --------------------------------------------------------------------------
# Stage B: ticket verdict
# --------------------------------------------------------------------------
def curve_markup(u: float) -> float:
    """Frozen three-knot price curve: ln(price / ask product) given u = -ln(product)."""
    total = 0.0
    first = True
    for knot, slope in CURVE_KNOTS:
        d = u - math.log(knot)
        term = slope * (d if d > 0 else 0)
        total = term if first else total + term
        first = False
    return total


def cost_from_price(price: float) -> float:
    """All-in dollars per contract: price plus the 7% * P * (1 - P) fee."""
    return 1.07 * price - 0.07 * price * price


def price_from_cost(cost: float) -> float:
    """Inverse of cost_from_price."""
    return (1.07 - _sqrt(1.1449 - 0.28 * cost)) / 0.14


def ticket_verdict(t: Dict[str, Any]) -> Dict[str, Any]:
    """One ticket -> one cla277.verdict.ticket.v1 record.

    Input: ticket_id, venue ("kalshi" | "dabble"), slate, stake_usd, contracts
    (None before placement), posted_multiple (Dabble only), protected_picks
    (True / False / None), n_games, legs[] with sport, cls, ask, p_leg,
    lead_min, y.
    """
    legs: List[Dict[str, Any]] = t.get("legs") or []
    n = len(legs)
    v = alt(t.get("venue"), "kalshi")
    unp = sum(1 for l in legs if l.get("ask") is None)
    nop = sum(1 for l in legs if l.get("p_leg") is None)

    A: Optional[float] = None
    if unp == 0 and v == "kalshi":
        A = 1
        for l in legs:
            A = A * l["ask"]
    u = (0 - _log(A)) if A is not None else None
    cm = curve_markup(u) if u is not None else None
    Ph = (A * math.exp(cm)) if A is not None else None
    chat = cost_from_price(Ph) if Ph is not None else None

    stake = t.get("stake_usd")
    contracts = t.get("contracts")
    cact = (stake / contracts) if (stake is not None and contracts is not None
                                   and contracts > 0) else None
    if v == "dabble":
        pm = t.get("posted_multiple")
        c = (1 / pm) if pm is not None else None
    else:
        c = alt(cact, chat)
    lm = _log(price_from_cost(cact) / A) if (cact is not None and A is not None) else None

    if nop == 0:
        pw: Optional[float] = 1
        for l in legs:
            pw = pw * l["p_leg"]
        em = _add([1 - l["p_leg"] for l in legs])
        odds = _add([(1 - l["p_leg"]) / l["p_leg"] for l in legs])
        p1: Optional[float] = pw * (1 + (odds if odds is not None else 0))
    else:
        pw = None
        em = None
        p1 = None

    need = math.exp(_log(c) / n) if (c is not None and c > 0) else None
    have = math.exp(_log(pw) / n) if (pw is not None and pw > 0) else None
    pu = sum(1 for l in legs if l.get("cls") == "PROT_YES" and l.get("ask") is not None
             and l["ask"] < PROT_FLOOR_96)

    pp_flag = t.get("protected_picks")
    blk: List[str] = []
    if any(not is_core(l.get("sport")) for l in legs):
        blk.append("NON_CORE_SPORT")
    if v == "kalshi" and any(l.get("cls") in ("YES_PROP", "YES_PROP_UNPROT") for l in legs):
        blk.append("YES_PROP_NOT_PROT")
    if v == "kalshi" and pp_flag is False:
        blk.append("PROTECTED_PICKS_OFF")
    if any(l.get("lead_min") is not None and l["lead_min"] < 0 for l in legs):
        blk.append("LIVE_LEG")
    if v == "dabble" and n != DABBLE_LEGS:
        blk.append("DABBLE_NOT_16_LEGS")

    wrn: List[str] = []
    if unp > 0 or nop > 0:
        wrn.append("UNPRICED_LEG")
    if A is not None and (1 / A) >= POSTED_WARN:
        wrn.append("POSTED_300X_PLUS")
    if v == "kalshi" and n >= LEGS_WARN:
        wrn.append("LEGS_31_PLUS")
    if pu > 0:
        wrn.append("PROT_YES_UNDER_96C")
    if em is not None and em >= EXP_MISS_WARN:
        wrn.append("EXP_MISS_2_PLUS")
    if v == "kalshi" and pp_flag is None:
        wrn.append("PROTECTED_PICKS_NOT_ASSERTED")

    n_games = t.get("n_games")
    graded = all(l.get("y") is not None for l in legs)
    priced = [l for l in legs if l.get("p_leg") is not None]
    weakest = [{"leg": l.get("leg"), "cls": l.get("cls"), "p_leg": l.get("p_leg")}
               for l in sorted(priced, key=lambda l: l["p_leg"])[0:3]]

    return {
        "schema": TICKET_SCHEMA,
        "feed": FEED,
        "shadow_only": True,
        "ticket_id": t.get("ticket_id"),
        "tag": alt(t.get("tag"), None),
        "venue": v,
        "slate": t.get("slate"),
        "ts_pt": alt(t.get("ts_pt"), None),
        "stake_usd": stake,
        "contracts": alt(contracts, None),
        "n_legs": n,
        "n_games": alt(n_games, None),
        "legs_per_game": rk(n / n_games, 2) if alt(n_games, 0) > 0 else None,
        "n_prot_yes": sum(1 for l in legs if l.get("cls") == "PROT_YES"),
        "n_prot_under_96": pu,
        "n_unpriced": unp,
        "n_noprob": nop,
        "prod_ask": A,
        "posted_multiple": rk(1 / A, 2) if A is not None else alt(t.get("posted_multiple"), None),
        "u": rk(u, 4),
        "curve_markup": rk(cm, 4),
        "price_hat": rk(Ph, 6),
        "cost_hat": rk(chat, 6),
        "cost_paid": rk(cact, 6),
        "ln_markup": rk(lm, 4),
        "resid": rk(lm - cm, 4) if (lm is not None and cm is not None) else None,
        "paid_multiple": rk(1 / c, 2) if c is not None else None,
        "payout_usd": rk(stake / c, 2) if (c is not None and stake is not None) else None,
        "p_win": pw,
        "exp_miss": rk(em, 3),
        "p_le1_miss": rk(p1, 4),
        "need_leg_p": rk(need, 4),
        "have_leg_p": rk(have, 4),
        "price_gap_pp": rk((need - have) * 100, 2) if (need is not None and have is not None) else None,
        "ev_usd": rk(pw * stake / c - stake, 2) if (pw is not None and c is not None
                                                     and stake is not None) else None,
        "protected_picks": pp_flag,
        "weakest": weakest,
        "block_reasons": blk,
        "warn_reasons": wrn,
        "verdict": "BLOCK" if blk else ("WARN" if wrn else "PASS"),
        "misses": _add([1 - l["y"] for l in legs]) if graded else None,
        "won": all(l.get("y") == 1 for l in legs) if graded else None,
    }


# --------------------------------------------------------------------------
# Stage C: experiment verdict
# --------------------------------------------------------------------------
def decide(e: Dict[str, Any]) -> Dict[str, Any]:
    """One paired comparison -> PASS / FAIL_NO_GAIN / FAIL_WORSE.

    delta = baseline loss - candidate loss (positive = candidate better);
    se is its fold-clustered standard error. Rules:
      ci_lower_above_zero: pass when delta - 1.96 se > 0;
      every_fold:          pass when folds_won == folds.
    Any other rule name never passes.
    """
    lo = e["delta"] - 1.96 * e["se"]
    hi = e["delta"] + 1.96 * e["se"]
    rule = e.get("rule")
    if rule == "ci_lower_above_zero":
        ok = lo > 0
    elif rule == "every_fold":
        ok = e.get("folds_won") == e.get("folds")
    else:
        ok = False
    out = dict(e)
    out["ci_lo"] = lo
    out["ci_hi"] = hi
    out["z"] = (e["delta"] / e["se"]) if e["se"] > 0 else None
    out["test"] = "PASS" if ok else ("FAIL_WORSE" if hi < 0 else "FAIL_NO_GAIN")
    return out


_TEST_KEYS = ("cand", "base", "rule", "required", "n", "folds", "folds_won",
              "cand_loss", "base_loss", "delta", "se", "z", "ci_lo", "ci_hi", "test")


def experiment_rollup(tests: Iterable[Dict[str, Any]],
                      note: str = "research/discovery/2026-12-24_discovery.md",
                      heading: str = "Verdict",
                      computed_pt: str = "2026-12-27") -> Dict[str, Any]:
    """All comparisons -> one cla277.verdict.discovery.v1 record.

    An experiment is a CANDIDATE only if every required comparison passes.
    Note (same as the jq): an experiment with no required comparison is a
    CANDIDATE by vacuous truth; register at least one required test per
    experiment.
    """
    decided = [decide(e) for e in tests]
    groups: Dict[Any, List[Dict[str, Any]]] = {}
    for d in decided:
        groups.setdefault(d.get("exp"), []).append(d)
    experiments: List[Dict[str, Any]] = []
    for exp in sorted(groups, key=lambda k: (k is not None, k if k is not None else "")):
        g = groups[exp]
        required = [d for d in g if not _missing(d.get("required"))]
        experiments.append({
            "schema": EXPERIMENT_SCHEMA,
            "exp": g[0].get("exp"),
            "unit": g[0].get("unit"),
            "data_through": g[0].get("dmax"),
            "required_tests": len(required),
            "required_passed": sum(1 for d in required if d["test"] == "PASS"),
            "decision": "CANDIDATE" if all(d["test"] == "PASS" for d in required) else "REJECT",
            "tests": [{k: d.get(k) for k in _TEST_KEYS} for d in g],
        })
    n_cand = sum(1 for x in experiments if x["decision"] == "CANDIDATE")
    return {
        "schema": DISCOVERY_SCHEMA,
        "note": note,
        "heading": heading,
        "computed_pt": computed_pt,
        "n_experiments": len(experiments),
        "n_candidate": n_cand,
        "discovery_verdict": "NO_NEW_EDGE" if n_cand == 0 else "CANDIDATE_FOUND",
        "leg_probability_rule": "mid_on_tight_quote",
        "horizon_adjustment": 0,
        "leg_count_price_term": 0,
        "experiments": experiments,
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _read_jsonl(path: Optional[str]) -> List[Dict[str, Any]]:
    fh = sys.stdin if path in (None, "-") else open(path, "r", encoding="utf-8")
    try:
        return [json.loads(line) for line in fh if line.strip()]
    finally:
        if fh is not sys.stdin:
            fh.close()


def _dump(obj: Any) -> str:
    return json.dumps(obj, separators=(",", ":"))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-277 verdict prototype (shadow only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, hlp in (("legs", "decision rows (JSONL) -> leg verdicts (JSONL)"),
                      ("tickets", "ticket inputs (JSONL) -> ticket verdicts (JSONL)"),
                      ("experiments", "comparison records (JSONL) -> one discovery verdict (JSON)")):
        sp_ = sub.add_parser(name, help=hlp)
        sp_.add_argument("path", nargs="?", default="-", help="JSONL file, or - for stdin")
    args = ap.parse_args(argv)
    rows = _read_jsonl(args.path)
    out = sys.stdout
    if args.cmd == "legs":
        for r in rows:
            out.write(_dump(leg_verdict(r)) + "\n")
    elif args.cmd == "tickets":
        for r in rows:
            out.write(_dump(ticket_verdict(r)) + "\n")
    else:
        out.write(_dump(experiment_rollup(rows)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
