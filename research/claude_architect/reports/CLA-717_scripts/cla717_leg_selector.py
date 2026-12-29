#!/usr/bin/env python3
"""CLA-717 leg-selection rules (lsr717_v1) -- RESEARCH PROTOTYPE, SHADOW ONLY.

Builds on CLA-693 gate cla651_v2. Adds:
  * kappa (hidden cost per log-multiple) and its veto,
  * rung admissibility under the CLA-679 hidden-spread budget H <= 0.357,
  * dependence caps (one leg per player, NHL one skater NO per team,
    per-sport game caps, total YES + total NO "middle" veto),
  * a Dabble 16 builder with the same dependence rules,
  * shadow rows (one per leg, one per ticket).

It never places orders, sends RFQs, or touches any database. It reads a pool
JSON (list of legs or {"legs": [...]}) that already carries fresh ask/bid from
the placer's own GET. It was NOT executed in the CLA-717 runner (python3 was
gated); run `python3 cla717_leg_selector.py --self-check` before any use.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone

VERSION = "lsr717_v1"
H_BUDGET = 0.357            # CLA-679: -ln(0.70)
KAPPA_VETO = 0.25           # R10 = 10**-kappa < 0.56 when calibrated
KAPPA_PREFERRED = 0.12      # R10 >= 0.76
PROT_MIN_ASK = 0.96         # CLA-276/296/693
DABBLE_FLOOR = 0.92         # CLA-466 G7 (guard; inert in CLA-693)
GAME_CAP = {"NBA": 5, "NHL": 2, "NFL": 3, "NCAAF": 3, "MLB": 3, "NCAAB": 2}
LINE_CAP_PER_GAME = 2       # spread + total allowed together (rho ~ 0)
PLAYER_MARKETS_NHL = ("KXNHLPTS", "KXNHLGOAL", "KXNHLAST")


@dataclass
class Verdict:
    status: str                      # ELIGIBLE / BLOCK
    reasons: list = field(default_factory=list)
    flags: list = field(default_factory=list)


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def is_prop(leg: dict) -> bool:
    kind = (leg.get("kind") or "").lower()
    lt = (leg.get("leg_type") or "").lower()
    ser = (leg.get("series") or "").upper()
    return (kind in {"prot_prop", "player_prop", "prop"} or lt.startswith(("player", "prot_"))
            or ser.endswith("PROT"))


def is_protected(leg: dict) -> bool:
    return (leg.get("series") or "").upper().endswith("PROT") or leg.get("kind") == "prot_prop"


def features(leg: dict) -> dict:
    ask, bid = _f(leg.get("side_ask")), _f(leg.get("side_bid"))
    mid = (ask + bid) / 2 if ask is not None and bid is not None else None
    model_p = _f(leg.get("model_p")) if leg.get("prob_source") == "model" else None
    p_use = min(mid, model_p) if (mid is not None and model_p is not None) else mid
    lnmult = -math.log(ask) if ask and 0 < ask < 1 else None
    kappa = (math.log(ask / p_use) / lnmult) if (lnmult and p_use and p_use > 0) else None
    ticker = leg.get("ticker") or leg.get("market_ticker") or ""
    parts = ticker.split("-")
    game = leg.get("game_key") or (parts[1] if len(parts) > 1 else "")
    player = leg.get("player") or (parts[2] if len(parts) > 2 and is_prop(leg) else None)
    code = game[7:] if len(game) > 7 else ""
    pid = parts[2] if len(parts) > 2 else ""
    team = ("A" if pid[:3] == code[:3] else "B") if is_prop(leg) else None
    return {"mid": mid, "width": (ask - bid) if mid is not None else None, "p_use": p_use,
            "lnmult": lnmult, "kappa": kappa, "game": game, "player": player, "team": team,
            "series": (leg.get("series") or parts[0] if parts else "").upper(),
            "sport": (leg.get("sport") or "").upper(), "prop": is_prop(leg),
            "protected": is_protected(leg)}


def minutes_to_start(leg: dict, now: datetime):
    s = leg.get("start_utc")
    if not s:
        return None
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (t - now).total_seconds() / 60.0


def leg_verdict(leg: dict, now: datetime, ticket_kind: str, floor: float) -> tuple[Verdict, dict]:
    fx = features(leg)
    v = Verdict("ELIGIBLE")
    side = (leg.get("side") or "yes").lower()
    if fx["mid"] is None:
        v.reasons.append("NO_QUOTE")
    if fx["sport"] == "NCAAB":                # standing exclusion on live tickets, Kalshi and Dabble
        v.reasons.append("G0_NCAAB_excluded")
    if ticket_kind == "kalshi" and fx["prop"] and side == "yes":
        if not fx["protected"]:
            v.reasons.append("G0_yes_prop_not_PROT")
        elif (_f(leg.get("side_ask")) or 0) < PROT_MIN_ASK:
            v.reasons.append("G0_PROT_yes_under_96c")
    lead = minutes_to_start(leg, now)
    if lead is None:
        v.reasons.append("G1_start_unverified")
    elif lead <= 0:
        v.reasons.append("G1_in_play")
    if fx["width"] is not None and (fx["width"] > 0.05 or (_f(leg.get("side_bid")) or 0) < 0.30):
        v.reasons.append("G3_width_or_bid")
    if fx["p_use"] is not None and fx["p_use"] < floor:
        v.reasons.append("FLOOR_on_p_use")
    anchor = fx["protected"] and side == "yes"
    if ticket_kind == "kalshi" and not anchor and fx["kappa"] is not None and fx["kappa"] > KAPPA_VETO:
        v.reasons.append("V1_kappa_over_0.25")
    if ticket_kind == "dabble" and fx["p_use"] is not None and fx["p_use"] < DABBLE_FLOOR:
        v.reasons.append("G7_dabble_floor")
    sel_mid = _f(leg.get("selection_mid"))
    if fx["sport"] == "NBA" and sel_mid is not None and fx["mid"] is not None \
            and 0.90 <= sel_mid <= 0.99 and fx["mid"] - sel_mid >= 0.02:
        v.flags.append("F2_NBA_UP_FROM_90")          # shadow only, never priced
    if anchor:
        v.flags.append("ANCHOR_PROT")
    if v.reasons:
        v.status = "BLOCK"
    return v, fx


def _is_total(fx: dict, leg: dict) -> bool:
    return "TOTAL" in fx["series"] and "TEAMTOTAL" not in fx["series"]


def select_legs(cands: list, target_lnmult: float | None, ticket_kind: str, max_legs: int | None):
    """Greedy: kappa ascending (Kalshi) or p_use descending (Dabble), dependence caps enforced.
    F2-flagged legs sort last among equals. Returns (chosen, skipped_with_reason)."""
    if ticket_kind == "kalshi":
        key = lambda c: (c["fx"]["kappa"], "F2_NBA_UP_FROM_90" in c["v"].flags, -c["fx"]["p_use"])
    else:
        key = lambda c: (-c["fx"]["p_use"], "F2_NBA_UP_FROM_90" in c["v"].flags)
    chosen, skipped = [], []
    per_game, per_player, nhl_team, lines_game, totals_side = {}, set(), set(), {}, {}
    ln, H = 0.0, 0.0
    for c in sorted(cands, key=key):
        fx, leg = c["fx"], c["leg"]
        g, side = fx["game"], (leg.get("side") or "yes").lower()
        why = None
        if fx["player"] and (g, fx["player"]) in per_player:
            why = "V3_one_leg_per_player"
        elif fx["sport"] == "NHL" and fx["prop"] and fx["series"].startswith(PLAYER_MARKETS_NHL) \
                and side == "no" and (g, fx["team"]) in nhl_team:
            why = "V4_nhl_one_skater_no_per_team"
        elif per_game.get(g, 0) >= GAME_CAP.get(fx["sport"], 3):
            why = "CAP_game"
        elif not fx["prop"] and lines_game.get(g, 0) >= LINE_CAP_PER_GAME:
            why = "CAP_lines_per_game"
        elif _is_total(fx, leg) and totals_side.get(g) not in (None, side):
            why = "V2_total_middle"
        elif ticket_kind == "kalshi" and H + fx["lnmult"] * fx["kappa"] > H_BUDGET:
            why = "BUDGET_H"
        if why:
            skipped.append((c, why))
            continue
        chosen.append(c)
        per_game[g] = per_game.get(g, 0) + 1
        if fx["player"]:
            per_player.add((g, fx["player"]))
        if fx["sport"] == "NHL" and fx["prop"] and side == "no":
            nhl_team.add((g, fx["team"]))
        if not fx["prop"]:
            lines_game[g] = lines_game.get(g, 0) + 1
        if _is_total(fx, leg):
            totals_side[g] = side
        ln += fx["lnmult"]
        H += fx["lnmult"] * fx["kappa"]
        if target_lnmult is not None and ln >= target_lnmult:
            break
        if max_legs is not None and len(chosen) >= max_legs:
            break
    return chosen, skipped, ln, H


def build_rung(pool: list, M: float, now: datetime, floor: float):
    cands = []
    for leg in pool:
        v, fx = leg_verdict(leg, now, "kalshi", floor)
        if v.status == "ELIGIBLE":
            cands.append({"leg": leg, "v": v, "fx": fx})
    chosen, skipped, ln, H = select_legs(cands, math.log(M), "kalshi", None)
    reached = ln >= math.log(M)
    p_win = math.exp(sum(math.log(c["fx"]["p_use"]) for c in chosen)) if chosen else 0.0
    return {"rung": M, "verdict": "BUILD" if reached else "NOT_BUILT_clean_supply",
            "legs": len(chosen), "price_mult": round(math.exp(ln), 1), "H": round(H, 4),
            "p_win_puse": p_win, "fair_mult": round(1 / p_win, 1) if p_win else None,
            "games": len({c["fx"]["game"] for c in chosen}),
            "tickers": [c["leg"].get("ticker") for c in chosen],
            "skip_counts": _count(w for _, w in skipped)}


def build_dabble16(pool: list, now: datetime):
    cands = []
    for leg in pool:
        v, fx = leg_verdict(leg, now, "dabble", DABBLE_FLOOR)
        if v.status == "ELIGIBLE":
            cands.append({"leg": leg, "v": v, "fx": fx})
    saved = dict(GAME_CAP)
    for k in GAME_CAP:
        GAME_CAP[k] = 2                       # Dabble: <= 2 per game (inert on hits; concentration)
    try:
        chosen, skipped, _, _ = select_legs(cands, None, "dabble", 16)
    finally:
        GAME_CAP.update(saved)
    teams = {(c["fx"]["game"], c["fx"]["team"]) for c in chosen}
    ok = len(chosen) == 16 and len({c["fx"]["game"] for c in chosen}) >= 1 and len(teams) >= 2
    return {"verdict": "SLIP_16" if ok else "NO_SLIP_short_supply", "legs": len(chosen),
            "exp_hits": round(sum(c["fx"]["p_use"] for c in chosen), 2),
            "p_16_of_16_indep": math.exp(sum(math.log(c["fx"]["p_use"]) for c in chosen)) if chosen else 0,
            "tickers": [c["leg"].get("ticker") for c in chosen]}


def _count(it):
    out = {}
    for x in it:
        out[x] = out.get(x, 0) + 1
    return out


def shadow_leg_rows(pool, now, floor, ticket_kind="kalshi"):
    ts = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    for leg in pool:
        v, fx = leg_verdict(leg, now, ticket_kind, floor)
        yield {"gate_version": VERSION, "eval_ts": ts, "ticket_kind": ticket_kind, "floor": floor,
               "ticker": leg.get("ticker"), "side": leg.get("side"), "game": fx["game"],
               "sport": fx["sport"], "player": fx["player"], "team": fx["team"],
               "is_prop": fx["prop"], "is_protected": fx["protected"], "ask": leg.get("side_ask"),
               "bid": leg.get("side_bid"), "mid": fx["mid"], "p_use": fx["p_use"],
               "lnmult": fx["lnmult"], "kappa": fx["kappa"], "status": v.status,
               "reasons": v.reasons, "flags": v.flags, "y": None, "graded_ts": None}


def _self_check():
    now = datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc)
    st = "2026-12-29T03:00:00+00:00"
    def L(t, side, ask, bid, **kw):
        d = {"ticker": t, "side": side, "side_ask": ask, "side_bid": bid, "start_utc": st,
             "series": t.split("-")[0], "game_key": t.split("-")[1], "sport": kw.pop("sport", "NBA")}
        d.update(kw)
        return d
    prot_lo = L("KXNBAPTSPROT-26DEC28MINDEN-MINAEDWARDS5-20", "yes", 0.93, 0.91, kind="prot_prop")
    prot_hi = L("KXNBAPTSPROT-26DEC28MINDEN-MINAEDWARDS5-10", "yes", 0.97, 0.96, kind="prot_prop")
    unprot = L("KXNBAPTS-26DEC28MINDEN-MINAEDWARDS5-10", "yes", 0.97, 0.96, kind="player_prop")
    nhl1 = L("KXNHLPTS-26DEC28BOSNYR-BOSDPASTRNAK88-3", "no", 0.89, 0.88, kind="player_prop", sport="NHL")
    nhl2 = L("KXNHLPTS-26DEC28BOSNYR-BOSBMARCHAND63-3", "no", 0.89, 0.88, kind="player_prop", sport="NHL")
    nhl3 = L("KXNHLPTS-26DEC28BOSNYR-NYRAPANARIN10-3", "no", 0.89, 0.88, kind="player_prop", sport="NHL")
    ncaab = L("KXNCAAMBSPREAD-26DEC28DUKEUNC-DUKE12", "no", 0.90, 0.89, sport="NCAAB", leg_type="spread_no")
    wide = L("KXNBAREB-26DEC28MINDEN-DENNJOKIC15-18", "no", 0.97, 0.90, kind="player_prop")
    rich = L("KXNBAREB-26DEC28MINDEN-DENNJOKIC15-20", "no", 0.99, 0.97, kind="player_prop")
    v = lambda leg: leg_verdict(leg, now, "kalshi", 0.85)[0]
    assert "G0_PROT_yes_under_96c" in v(prot_lo).reasons
    assert v(prot_hi).status == "ELIGIBLE" and "ANCHOR_PROT" in v(prot_hi).flags
    assert "G0_yes_prop_not_PROT" in v(unprot).reasons
    assert "G0_NCAAB_excluded" in v(ncaab).reasons
    assert "G3_width_or_bid" in v(wide).reasons
    assert "V1_kappa_over_0.25" in v(rich).reasons          # kappa = ln(.99/.98)/.01005 ~ 1.0
    cands = [{"leg": x, "v": v(x), "fx": features(x)} for x in (nhl1, nhl2, nhl3)]
    chosen, skipped, _, _ = select_legs(cands, None, "kalshi", None)
    assert len(chosen) == 2 and [w for _, w in skipped] == ["V4_nhl_one_skater_no_per_team"]
    k = features(L("KXNBAAST-26DEC28MINDEN-MINMCONLEY10-6", "no", 0.89, 0.88, kind="player_prop"))["kappa"]
    assert abs(k - math.log(0.89 / 0.885) / -math.log(0.89)) < 1e-12 and k < KAPPA_PREFERRED
    print("self-check ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pool")
    ap.add_argument("--floor", type=float, default=0.90)
    ap.add_argument("--ladder", default="100,250,500,1000")
    ap.add_argument("--shadow-out")
    ap.add_argument("--self-check", action="store_true")
    a = ap.parse_args(argv)
    if a.self_check:
        _self_check()
        return 0
    if not a.pool:
        ap.error("--pool is required unless --self-check")
    with open(a.pool) as fh:
        raw = json.load(fh)
    pool = raw.get("legs", raw) if isinstance(raw, dict) else raw
    pool = [x if isinstance(x, dict) else {"ticker": x, "side": "yes"} for x in pool]
    now = datetime.now(timezone.utc)
    out = {"version": VERSION, "floor": a.floor,
           "rungs": [build_rung(pool, float(m), now, a.floor) for m in a.ladder.split(",")],
           "dabble16": build_dabble16(pool, now)}
    for r in out["rungs"]:
        r.pop("tickers") if r["verdict"] != "BUILD" else None
    print(json.dumps(out, indent=1))
    if a.shadow_out:
        with open(a.shadow_out, "w") as fh:
            for row in shadow_leg_rows(pool, now, a.floor):
                fh.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
