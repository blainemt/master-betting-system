#!/usr/bin/env python3
"""CLA-268 prototype: the GB-145 "practical rule from the experiments" as code.

Shadow only. Standard library only. Reads JSON rows, writes JSON rows; it never
opens a database, sends a quote request, places an order or edits a ticket.

Four parts, each a port of an inline jq stage saved beside this file:

  leg_features      stage1_leg_features.jq   per-leg rule features and status
  sequence_tickets  stage2_sequencer.jq      independent-leg sequencer (one leg per game)
  requote_guard     stage3_requote_guard.jq  keep / recheck / drop after a re-quote
  audit_ticket      stage4_ticket_audit.jq   pre-bet audit and post-mortem of a ticket

STATUS: this file was written in a runner that refuses Python. It has never been
executed. Run `python3 -I -B -m unittest discover -s tests` from this folder
before any use; the tests assert equality with the jq outputs in tests/.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA_LEG = "cla268.practical_rule.leg.v1"
SCHEMA_TICKET = "cla268.practical_rule.ticket.v1"
SCHEMA_REQUOTE = "cla268.practical_rule.requote.v1"
SCHEMA_AUDIT = "cla268.practical_rule.audit.v1"

# Thresholds (the half-tick offsets keep cent-grid prices on the intended side).
BAND_LOW = 0.8499          # ask below 85c -> BELOW_BAND
BAND_HIGH = 0.9901         # ask above 99c -> ABOVE_BAND
MAX_WIDTH = 0.0401         # quote wider than 4c -> WIDE
KAPPA_PAD = 1.25           # ln(mid)/ln(ask) above this -> PAD
PROT_FLOOR = 0.9599        # protected YES floor asked under 96c -> PROT_FLOOR_SOFT
MAKER_CHECK_ASK = 0.985    # 99c+ leg: confirm the best maker still quotes
PAD_NOBID_ASK = 0.975      # no bid known: 97.5c+ is treated as padding
EXP_MISS_BUDGET = 0.69     # Poisson mean at which P(no miss) = 1/2
CREDIT_DROP = 0.95
CREDIT_RECHECK = 0.97
FEE_RATE = 0.07
ZONES = ((25.0, "SHORT", 0.995), (100.0, "MID", 0.725), (1000.0, "LONG", 0.671))
ZONE_TOP = ("XL", 0.474)

_SPORT_PREFIXES = (("KXNCAAMB", "ncaab"), ("KXNCAAWB", None), ("KXNCAAF", "ncaaf"),
                   ("KXNBA", "nba"), ("KXNHL", "nhl"), ("KXNFL", "nfl"), ("KXMLB", "mlb"))
_PROPS = frozenset(["PTS", "REB", "AST", "3PT", "PRA", "STL", "BLK", "STOCK", "2D", "3D", "GOAL",
                    "FIRSTGOAL", "SOG", "SAVES", "PASSYDS", "PASSTDS", "PASSINT", "PASSCOMP",
                    "PASSATT", "REC", "RECYDS", "RSHYDS", "RSHATT", "RRYDS", "TD", "FIRSTTD",
                    "KS", "HITS", "TB", "HR", "OUTS", "HRR", "RBI", "SB"])
_GAME_TOTAL = frozenset(["TOTAL", "TOTALPRECISE", "1HTOTAL", "1QTOTAL", "1PTOTAL"])
_TEAM_TOTAL = frozenset(["TEAMTOTAL", "1HTEAMTOTAL"])
_SPREAD = frozenset(["SPREAD", "1HSPREAD", "1QSPREAD", "1PSPREAD", "WINMARGIN"])
_MONEYLINE = frozenset(["GAME", "1H", "1Q", "1P", "RACE"])
_YES_ONLY = frozenset(["KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE"])
_MONTHS = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
           "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}
_DABBLE_CORE = frozenset(["nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb", "cbb", "cfb"])
_AUDIT_KEYS = ("ADMIT", "BELOW_BAND", "ABOVE_BAND", "BLOCK_UNPROT", "PROT_FLOOR_SOFT", "PAD_NOBID")


# ---------------------------------------------------------------- helpers

def jq_round(x: float) -> float:
    """jq `round` (C round): halves go away from zero. Python round() does not."""
    if x >= 0:
        f = math.floor(x)
        return float(f + 1) if (x - f) >= 0.5 else float(f)
    c = math.ceil(x)
    return float(c - 1) if (c - x) >= 0.5 else float(c)


def _r(x: float, k: int) -> float:
    scale = 10 ** k
    return jq_round(x * scale) / scale


def _clamp(p: float) -> float:
    return 0.01 if p < 0.01 else (0.995 if p > 0.995 else p)


def _key(v: Any) -> Tuple[int, Any]:
    """jq ordering for a group key: null first, then strings by code point."""
    return (0, "") if v is None else (1, v)


def _group(rows: Iterable[Dict[str, Any]], field: str) -> List[List[Dict[str, Any]]]:
    """jq group_by(.field): groups ordered by key, rows in input order inside a group."""
    buckets: Dict[Any, List[Dict[str, Any]]] = {}
    for row in rows:
        buckets.setdefault(row.get(field), []).append(row)
    return [buckets[k] for k in sorted(buckets, key=_key)]


def _rank(leg: Dict[str, Any]) -> Tuple[float, str]:
    """Safest first: highest p_leg, ties by ticker (jq sort_by([(0 - .p_leg), .tk]))."""
    return (-leg["p_leg"], leg["tk"])


def _zone(posted: float) -> Tuple[str, float]:
    for top, name, share in ZONES:
        if posted < top:
            return name, share
    return ZONE_TOP


# ---------------------------------------------------------------- stage 1

def parse_ticker(tk: str, side: str) -> Dict[str, Any]:
    """Port of the ticker parse in CLA-262_scripts/stage1_vet.jq."""
    seg = str(tk).upper().split("-")
    ser = seg[0]
    sport, prefix = None, ""
    for pre, name in _SPORT_PREFIXES:
        if ser.startswith(pre):
            sport, prefix = name, pre
            break
    fam = ser[len(prefix):]
    prot = fam.endswith("PROT")
    base = fam[:-4] if prot else fam
    is_prop = base in _PROPS
    if base in _GAME_TOTAL:
        lf = "game_total"
    elif base in _TEAM_TOTAL:
        lf = "team_total"
    elif base in _SPREAD:
        lf = "spread"
    elif base in _MONEYLINE:
        lf = "moneyline"
    else:
        lf = "other"
    game = seg[1] if len(seg) > 1 else ""
    tok = seg[2] if len(seg) > 2 else ""
    sd = str(side).lower()
    if is_prop:
        unit = game + "|" + tok
        ladder = unit + "|" + base + "|" + sd
        if sd == "yes":
            cls = "PROT_FLOOR_YES" if prot else "STD_PROP_YES"
        else:
            cls = "PROT_NO_TWIN" if prot else "PROP_CEILING_NO"
    else:
        lead = ""
        for ch in tok:
            if "A" <= ch <= "Z":
                lead += ch
            else:
                break
        unit = game + "|" + lf
        ladder = unit + "|" + base + "|" + lead + "|" + sd
        if lf in ("game_total", "team_total"):
            cls = "TAIL_TOTAL_NO" if sd == "no" else "TOTAL_FLOOR_YES"
        elif lf == "spread":
            cls = "ALT_SPREAD_NO" if sd == "no" else "SPREAD_YES"
        elif lf == "moneyline":
            cls = "MONEYLINE_YES" if sd == "yes" else "MONEYLINE_NO"
        else:
            cls = "OTHER"
    hard: List[str] = []
    if sport is None:
        hard.append("non_core_sport")
    if sd == "no" and ser in _YES_ONLY:
        hard.append("no_side_on_yes_only_event")
    if cls == "STD_PROP_YES":
        hard.append("yes_prop_without_prot")
    if cls == "PROT_NO_TWIN":
        hard.append("prot_no_twin")
    if cls == "OTHER":
        hard.append("unknown_family")
    slate = None
    if len(game) >= 7:
        slate = "20" + game[0:2] + "-" + _MONTHS.get(game[2:5], "00") + "-" + game[5:7]
    return {"tk": str(tk).upper(), "sd": sd, "sport": sport, "series": ser, "base": base,
            "prot": prot, "is_prop": is_prop, "line_family": None if is_prop else lf,
            "game": game, "slate": slate, "unit": unit, "ladder": ladder, "cls": cls, "hard": hard}


def leg_features(quote: Dict[str, Any]) -> Dict[str, Any]:
    """One quote row {tk, sd, a, b, ...} -> one cla268.practical_rule.leg.v1 row."""
    info = parse_ticker(quote["tk"], quote["sd"])
    a, b = quote.get("a"), quote.get("b")
    two = b is not None and b > 0 and a is not None
    mid = (a + b) / 2 if two else None
    width = (a - b) if two else None
    if a is None:
        p = None
    elif two:
        p = _clamp(mid)
    else:
        p = _clamp(a - 0.01)
    kappa = None
    if two and 0 < a < 0.9999 and mid < 0.9999:
        kappa = math.log(mid) / math.log(a)
    hard = info["hard"]
    if hard:
        status = "BLOCK"
    elif not two:
        status = "NO_QUOTE"
    elif a < BAND_LOW:
        status = "BELOW_BAND"
    elif a > BAND_HIGH:
        status = "ABOVE_BAND"
    elif width > MAX_WIDTH:
        status = "WIDE"
    elif kappa is not None and kappa > KAPPA_PAD:
        status = "PAD"
    elif info["cls"] == "PROT_FLOOR_YES" and a < PROT_FLOOR:
        status = "PROT_FLOOR_SOFT"
    else:
        status = "ADMIT"
    slate = quote.get("d") or quote.get("slate") or info["slate"]
    return {
        "schema": SCHEMA_LEG, "tk": info["tk"], "sd": info["sd"], "sport": info["sport"],
        "series": info["series"], "stat": info["base"], "cls": info["cls"], "game": info["game"],
        "slate": slate, "unit": info["unit"], "ladder": info["ladder"],
        "player": quote.get("pl"), "thr": quote.get("th"), "a": a, "b": b, "mid": mid,
        "width": None if width is None else _r(width, 2), "p_leg": p,
        "kappa": None if kappa is None else _r(kappa, 4),
        "lift": _r(1 / a - 1, 4) if (a is not None and a > 0) else None,
        "status": status, "hard_blocks": hard,
        "maker_check": a is not None and a >= MAKER_CHECK_ASK,
        "kalshi_ok": status == "ADMIT" and info["sport"] != "ncaab",
        "asof": quote.get("t"), "tip": quote.get("tip"), "y": quote.get("y"),
        "source": quote.get("source"),
    }


# ---------------------------------------------------------------- stage 2

def addon_tier(candidate: Dict[str, Any], base_legs: Optional[Iterable[Dict[str, Any]]]) -> str:
    """Where a candidate sits relative to the legs already on the ticket."""
    base = list(base_legs or [])
    unit, stat, game = candidate.get("unit"), candidate.get("stat"), candidate.get("game")
    if any(b.get("unit") == unit and b.get("stat") == stat for b in base):
        return "SAME_PLAYER_SAME_STAT"
    if any(b.get("unit") == unit for b in base):
        return "SAME_PLAYER_CROSS_STAT"
    if any(b.get("game") == game for b in base):
        return "SAME_GAME_OTHER_PLAYER"
    return "NEW_GAME"


def _ticket_row(slate: Any, j: int, chosen: List[Tuple[Dict[str, Any], str]],
                base: List[Dict[str, Any]], stake_usd: float) -> Dict[str, Any]:
    pa, pp = 1.0, 1.0
    for leg in base:
        pa *= leg["a"]
        pp *= leg["p_leg"]
    steps = []
    for i, (leg, tier) in enumerate(chosen):
        pa *= leg["a"]
        pp *= leg["p_leg"]
        steps.append({
            "step": i + 1, "tk": leg["tk"], "sd": leg.get("sd"), "sport": leg.get("sport"),
            "cls": leg.get("cls"), "game": leg.get("game"), "unit": leg.get("unit"),
            "a": leg["a"], "b": leg.get("b"), "p_leg": leg["p_leg"], "kappa": leg.get("kappa"),
            "tier": tier, "posted_after": _r(1 / pa, 4), "p_survive_after": _r(pp, 4),
            "requote_required": True, "maker_check": bool(leg.get("maker_check")),
            "y": leg.get("y"),
        })
    legs = base + [leg for leg, _ in chosen]
    posted = 1 / pa
    zone, share = _zone(posted)
    paid = posted * share
    px = 1 / paid
    exp_miss = sum(1 - leg["p_leg"] for leg in legs)
    n_games = len({leg.get("game") for leg in legs})
    flags = []
    if exp_miss > EXP_MISS_BUDGET:
        flags.append("EXP_MISS_OVER_0.69")
    if any(leg.get("maker_check") for leg in legs):
        flags.append("HAS_99C_LEG")
    if any(tier != "NEW_GAME" for _, tier in chosen):
        flags.append("HAS_SAME_GAME_ADD")
    return {
        "schema": SCHEMA_TICKET, "ticket_id": "cla268|%s|INDEP|%d" % (slate, j),
        "mode": "shadow", "book": "kalshi", "slate": slate, "policy": "NEW_GAME_FIRST_P_DESC",
        "cap_rank": j, "protected_picks_required": True, "n_legs": len(legs),
        "n_games": n_games, "n_same_game_extra": len(legs) - n_games,
        "n_units": len({leg.get("unit") for leg in legs}),
        "posted_mult": _r(posted, 4), "zone": zone, "expected_paid_share": share,
        "expected_paid_mult": _r(paid, 4), "p_survive_mid": _r(pp, 4),
        "p_survive_ask": _r(pa, 4), "exp_miss": _r(exp_miss, 4), "stake_usd": stake_usd,
        "payout_if_hit_usd": _r(stake_usd / (px * (1 + FEE_RATE * (1 - px))), 2),
        "steps": steps, "flags": flags, "settled": None, "n_miss": None, "ticket_hit": None,
    }


def sequence_tickets(legs: Iterable[Dict[str, Any]], n_max: int = 8, n_min: int = 4,
                     stake_usd: float = 5.0,
                     base_legs: Optional[Iterable[Dict[str, Any]]] = None,
                     exposure: Optional[Dict[str, int]] = None, unit_cap: int = 1,
                     allow_same_game: bool = False,
                     include_pad: bool = False) -> List[Dict[str, Any]]:
    """Build shadow tickets from stage-1 leg rows.

    Per slate: keep the safest rung of every ladder, then the safest leg of every
    unit (player, or game line family), then queue the units of each game safest
    first. Round j offers the next unit of every game; the offers are sorted
    safest first and cut to n_max. A round with fewer than n_min offers is not
    written. An offer cut by n_max is not carried to a later round.

    The default call reproduces stage2_sequencer.jq. Extras:
      base_legs        stage-1 rows already on the ticket. Their games are skipped
                       unless allow_same_game. Their units count toward exposure.
                       Products, counts and flags then cover base plus added legs;
                       n_max and n_min count added legs only.
      exposure         {unit: legs already held across open tickets}.
      unit_cap         a unit at or above this is skipped and the next unit of the
                       same game is offered: a different player, never a tighter
                       rung of the capped player (tighter rungs are not in the pool).
      include_pad      also admit legs with status PAD (accuracy mode).
    A candidate on the same unit and stat as a base leg is never offered.
    """
    ok_status = ("ADMIT", "PAD") if include_pad else ("ADMIT",)
    pool = [leg for leg in legs if leg.get("sport") != "ncaab" and leg.get("a") is not None
            and leg.get("status") in ok_status]
    base = list(base_legs or [])
    base_games = {leg.get("game") for leg in base}
    held = dict(exposure or {})
    for leg in base:
        held[leg.get("unit")] = held.get(leg.get("unit"), 0) + 1
    out: List[Dict[str, Any]] = []
    for day in _group(pool, "slate"):
        slate = day[0].get("slate")
        reps = [sorted(g, key=_rank)[0] for g in _group(day, "ladder")]
        if base:
            reps = [r for r in reps if addon_tier(r, base) != "SAME_PLAYER_SAME_STAT"]
        units = [sorted(g, key=_rank)[0] for g in _group(reps, "unit")]
        queues: List[List[Tuple[Dict[str, Any], str]]] = []
        for g in _group(units, "game"):
            if g[0].get("game") in base_games and not allow_same_game:
                continue
            queue = [(leg, addon_tier(leg, base)) for leg in sorted(g, key=_rank)
                     if held.get(leg.get("unit"), 0) < unit_cap]
            if queue:
                queues.append(queue)
        rounds = max([len(q) for q in queues] or [0])
        for j in range(rounds):
            offers = [q[j] for q in queues if len(q) > j]
            offers.sort(key=lambda pair: _rank(pair[0]))
            chosen = offers[:n_max]
            if len(chosen) >= n_min:
                out.append(_ticket_row(slate, j, chosen, base, stake_usd))
    return out


# ---------------------------------------------------------------- stage 3

def requote_guard(added: List[Dict[str, Any]], mult_before: float, mult_after: float,
                  prev_best_maker_present: bool,
                  same_game: Optional[bool] = None,
                  posted_before: Optional[float] = None,
                  posted_after: Optional[float] = None) -> Dict[str, Any]:
    """Judge one addition from the best quote before and after it.

    added: [{ask, bid, same_game?}] for the legs added in this step.

    Two controls:
      time_interpolated (default; what stage3_requote_guard.jq replays)
          ratio  = mult_after / mult_before
          credit = ratio / (1 / product of added asks)
      same_read (when posted_before and posted_after are both given: the posted
          multiple, 1 / product of leg asks, read in the same second as each quote)
          credit = (mult_after / posted_after) / (mult_before / posted_before)
          ratio  = credit * (1 / product of added asks)
    The second form removes drift in the base legs' own asks between the two quotes.
    """
    pa = 1.0
    for leg in added:
        pa *= leg["ask"]
    naive = 1 / pa
    if posted_before is not None and posted_after is not None:
        credit = (mult_after / posted_after) / (mult_before / posted_before)
        ratio = credit * naive
        control = "same_read"
    else:
        ratio = mult_after / mult_before
        credit = ratio / naive
        control = "time_interpolated"
    sg = bool(same_game) if same_game is not None else any(bool(x.get("same_game")) for x in added)
    near = any(x["ask"] >= MAKER_CHECK_ASK for x in added)
    wide = any(x.get("bid") is not None and (x["ask"] - x["bid"]) > MAX_WIDTH for x in added)
    maker_absent = not prev_best_maker_present
    flags = []
    if ratio < 1:
        flags.append("PAYOUT_DOWN")
    if credit < CREDIT_RECHECK:
        flags.append("ADD_UNDERPAID")
    if maker_absent:
        flags.append("BEST_MAKER_ABSENT")
    if near:
        flags.append("NEAR_CERTAIN_LEG")
    if wide:
        flags.append("WIDE_ADDED_LEG")
    if sg:
        flags.append("SAME_GAME_ADD")
    if ratio < 1 or credit < CREDIT_DROP:
        verdict = "DROP_ADD"
    elif credit < CREDIT_RECHECK or maker_absent:
        verdict = "RECHECK"
    else:
        verdict = "KEEP"
    if sg:
        pre_tier = "SAME_GAME"
    elif near:
        pre_tier = "NEW_GAME_99C"
    elif wide:
        pre_tier = "NEW_GAME_WIDE"
    else:
        pre_tier = "NEW_GAME_CLEAN"
    return {"schema": SCHEMA_REQUOTE, "control": control, "n_add": len(added),
            "asks": [x["ask"] for x in added],
            "same_game": sg, "ratio": _r(ratio, 3), "naive": _r(naive, 3),
            "credit": _r(credit, 3), "flags": flags, "verdict": verdict, "pre_tier": pre_tier}


# ---------------------------------------------------------------- stage 4

def _audit_status(leg: Dict[str, Any]) -> str:
    """Rule status of a ticket leg. Ledger rows carry no bid, so they use the ask only."""
    a, b = leg.get("a"), leg.get("b")
    cls = leg.get("cls")
    if cls is None:
        cls = parse_ticker(leg.get("m") or leg.get("tk"), leg.get("s") or leg.get("sd"))["cls"]
    yes_prop = cls in ("YES_PROP", "STD_PROP_YES")
    prot_yes = cls in ("PROT_YES", "PROT_FLOOR_YES")
    if yes_prop:
        return "BLOCK_UNPROT"
    if a is None:
        return "NO_ASK"
    if a < BAND_LOW:
        return "BELOW_BAND"
    if a > BAND_HIGH:
        return "ABOVE_BAND"
    if b is not None and b > 0:
        if (a - b) > MAX_WIDTH:
            return "WIDE"
        mid = (a + b) / 2
        if a < 0.9999 and mid < 0.9999 and math.log(mid) / math.log(a) > KAPPA_PAD:
            return "PAD"
        if prot_yes and a < PROT_FLOOR:
            return "PROT_FLOOR_SOFT"
        return "ADMIT"
    if prot_yes and a < PROT_FLOOR:
        return "PROT_FLOOR_SOFT"
    if a >= PAD_NOBID_ASK:
        return "PAD_NOBID"
    return "ADMIT"


def _audit_dabble(legs: List[Dict[str, Any]], stake_usd: Optional[float],
                  ticket_id: Optional[str], slate: Optional[str]) -> Dict[str, Any]:
    n = len(legs)
    players = [leg.get("player") for leg in legs]
    events = [leg.get("ev") for leg in legs]
    flags = []
    if n != 16:
        flags.append("DABBLE_NOT_16")
    if len(set(players)) < n:
        flags.append("SAME_PLAYER_ON_SLIP")
    if any((leg.get("lg") or leg.get("sport")) not in _DABBLE_CORE for leg in legs):
        flags.append("NON_CORE_SPORT")
    if "DABBLE_NOT_16" in flags or "NON_CORE_SPORT" in flags:
        verdict = "BLOCK"
    elif flags:
        verdict = "ADVISE"
    else:
        verdict = "PASS"
    probs = [leg.get("p") for leg in legs]
    graded = n > 0 and all(leg.get("y") is not None for leg in legs)
    per_event: Dict[Any, int] = {}
    for ev in events:
        per_event[ev] = per_event.get(ev, 0) + 1
    return {
        "schema": SCHEMA_AUDIT, "ticket_id": ticket_id, "book": "dabble", "mode": "shadow",
        "slate": slate, "stake_usd": None if stake_usd is None else _r(stake_usd, 2),
        "n_legs": n, "n_players": len(set(players)), "n_events": len(per_event),
        "max_legs_per_event": max(per_event.values()) if per_event else 0,
        "exp_hits": sum(probs) if all(p is not None for p in probs) else None,
        "verdict": verdict, "flags": flags, "settled": True if graded else None,
        "n_hits": sum(leg["y"] for leg in legs) if graded else None,
    }


def audit_ticket(legs: Iterable[Dict[str, Any]], book: str = "kalshi",
                 stake_usd: Optional[float] = None, protected_picks: Optional[bool] = None,
                 ticket_id: Optional[str] = None, slate: Optional[str] = None) -> Dict[str, Any]:
    """Pre-bet audit of one ticket; fills the post-mortem fields when every leg has `y`.

    Kalshi legs may be ledger rows {m, s, a, y, cls, g, tk=ticket id, ld, stake} or
    stage-1 rows {tk=market, sd, a, b, cls, game}. Dabble legs are {player, lg, ev, p, y}.
    """
    rows = list(legs)
    if book == "dabble":
        return _audit_dabble(rows, stake_usd, ticket_id, slate)
    ledger = bool(rows) and "m" in rows[0]
    if ticket_id is None and ledger:
        ticket_id = rows[0].get("tk")
    if slate is None and rows:
        slate = rows[0].get("ld") or rows[0].get("slate")
    if stake_usd is None and rows:
        stake_usd = rows[0].get("stake")
    status = [_audit_status(leg) for leg in rows]
    pa, pa_admit, n_admit = 1.0, 1.0, 0
    for leg, rs in zip(rows, status):
        if leg.get("a") is not None:
            pa *= leg["a"]
        if rs == "ADMIT":
            pa_admit *= leg["a"]
            n_admit += 1
    games = set()
    for leg in rows:
        game = leg.get("g") or leg.get("game")
        if game is None:
            game = parse_ticker(leg.get("m") or leg.get("tk"), leg.get("s") or leg.get("sd"))["game"]
        games.add(game)
    counts = {key: 0 for key in _AUDIT_KEYS}
    for rs in status:
        counts[rs] = counts.get(rs, 0) + 1
    flags = sorted({rs for rs in status if rs != "ADMIT"})
    blocked = "BLOCK_UNPROT" in flags
    if protected_picks is False:
        flags.append("PROTECTED_PICKS_OFF")
        blocked = True
    verdict = "BLOCK" if blocked else ("ADVISE" if flags else "PASS")
    posted = 1 / pa
    out = {
        "schema": SCHEMA_AUDIT, "ticket_id": ticket_id, "book": "kalshi", "mode": "shadow",
        "slate": slate, "stake_usd": None if stake_usd is None else _r(stake_usd, 2),
        "n_legs": len(rows), "n_games": len(games), "n_same_game_extra": len(rows) - len(games),
        "status_counts": counts, "posted_mult": _r(posted, 4), "zone": _zone(posted)[0],
        "p_survive_ask": pa, "n_admit": n_admit, "p_survive_admit_core": pa_admit,
        "verdict": verdict, "flags": flags, "settled": None, "n_miss": None,
        "miss_by_status": None, "lost_only_on_nonadmit": None, "admit_core_hit": None,
    }
    if rows and all(leg.get("y") is not None for leg in rows):
        n_miss = sum(1 - leg["y"] for leg in rows)
        miss_admit = sum(1 - leg["y"] for leg, rs in zip(rows, status) if rs == "ADMIT")
        by_status: Dict[str, int] = {}
        for leg, rs in zip(rows, status):
            if leg["y"] != 1:
                by_status[rs] = by_status.get(rs, 0) + 1
        out.update({"settled": True, "n_miss": n_miss, "miss_by_status": by_status,
                    "lost_only_on_nonadmit": n_miss > 0 and miss_admit == 0,
                    "admit_core_hit": n_admit >= 2 and miss_admit == 0})
    return out


# ---------------------------------------------------------------- CLI

def _read_jsonl(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _selftest() -> int:
    tk = "KXNBAREB-26DEC28AAABBB-AAAPLAYER1-10"
    checks = [
        leg_features({"tk": tk, "sd": "no", "a": 0.84, "b": 0.83})["status"] == "BELOW_BAND",
        leg_features({"tk": tk, "sd": "no", "a": 0.85, "b": 0.84})["status"] == "ADMIT",
        leg_features({"tk": tk, "sd": "no", "a": 0.98, "b": 0.97})["status"] == "PAD",
        leg_features({"tk": tk, "sd": "no", "a": 1.0, "b": 0.99})["status"] == "ABOVE_BAND",
        leg_features({"tk": tk, "sd": "yes", "a": 0.93, "b": 0.92})["status"] == "BLOCK",
        requote_guard([{"ask": 0.98, "bid": 0.97}], 1.0, 0.9678, True)["verdict"] == "DROP_ADD",
        requote_guard([{"ask": 0.94, "bid": 0.93}], 1.0, 1.0623, True)["verdict"] == "KEEP",
        jq_round(2.5) == 3.0 and jq_round(-2.5) == -3.0 and jq_round(2.4999) == 2.0,
    ]
    print("PASS" if all(checks) else "FAIL %s" % checks)
    return 0 if all(checks) else 1


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-268 practical-rule prototype (shadow only)")
    ap.add_argument("--stage1", metavar="QUOTES_JSONL", help="quote rows -> leg rows on stdout")
    ap.add_argument("--stage2", metavar="LEGS_JSONL", help="stage-1 leg rows -> ticket rows on stdout")
    ap.add_argument("--include-pad", action="store_true", help="stage 2: also admit PAD legs")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    if args.stage1:
        for row in _read_jsonl(args.stage1):
            sys.stdout.write(json.dumps(leg_features(row), separators=(",", ":")) + "\n")
        return 0
    if args.stage2:
        for row in sequence_tickets(_read_jsonl(args.stage2), include_pad=args.include_pad):
            sys.stdout.write(json.dumps(row, separators=(",", ":")) + "\n")
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
