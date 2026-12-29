#!/usr/bin/env python3
"""CLA-636 prototype: booster-leg count gate with live/sharp freshness (shadow only).

Research prototype. NOT EXECUTED in the authoring run (python3 was refused in the
parallel runner). First step: ``python3 -I cla636_booster_live_gate.py --selftest``.

Reads candidate legs as plain dicts (pool rows enriched with requote/refresh data).
Never calls Kalshi, the Odds API or any database; never places orders or RFQs.

Spec: research/claude_architect/reports/cla-636_live_and_sharp_market_integration_2_booster_leg_counts.md §4.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

SCHEMA = "cla636.booster_live.v1"

# ---- thresholds (spec §4.2) -------------------------------------------------
SHARP_MAX_AGE_GAME_MIN = 20.0
SHARP_MAX_AGE_PROP_MIN = 30.0
KALSHI_MAX_QUOTE_AGE_S = 120.0
REQUOTE_MAX_AGE_S = 60.0
CONS_TOTAL_MAX_AGE_MIN = 60.0
NEWS_FREEZE_MIN = 20.0
STEAM_CUT = 0.02           # d_sharp / lag_gap threshold
NCAAB_KAL_DROP_CUT = 0.02  # Dabble-only NCAAB spread NO veto
LIVE_TAPE_MAX_AGE_S = 60.0
LIVE_MAX_WIDTH = 0.03
LIVE_MIN_MID = 0.90
BOOSTER_FLOOR = 0.85
PROT_FLOOR = 0.96
MODEL_P_CAP = 0.97         # NCAAB max-p selection trap (§3.2)
DRAG_MIN_E = -0.14         # CLA-357 per-leg efficiency floor
LIVE_SHADOW_VETOES = {("nba", "spread", 4), ("nhl", "total", 1)}


def _f(x: Any) -> Optional[float]:
    try:
        if x is None:
            return None
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def is_prop(leg: Mapping[str, Any]) -> bool:
    return bool(leg.get("is_prop")) or str(leg.get("cls", "")).startswith("prop")


def p_fresh(leg: Mapping[str, Any]) -> Optional[float]:
    """Spec §4.1 p_fresh. Returns None when no usable fresh probability exists."""
    k_now = _f(leg.get("k_mid_now"))
    if leg.get("live"):
        return k_now
    if leg.get("is_prot"):
        return k_now
    s_now = _f(leg.get("s_p_now"))
    s_age = _f(leg.get("s_age_min"))
    max_age = SHARP_MAX_AGE_PROP_MIN if is_prop(leg) else SHARP_MAX_AGE_GAME_MIN
    sharp_ok = s_now is not None and s_age is not None and s_age <= max_age
    if k_now is not None and sharp_ok:
        return min(k_now, s_now)
    if k_now is not None:
        return k_now
    # model/residual-CDF only (no two-sided market): cap (NCAAB trap)
    mp = _f(leg.get("model_p"))
    if mp is not None:
        return min(mp, MODEL_P_CAP)
    if sharp_ok and not leg.get("sharp_two_sided", True):
        return min(s_now, MODEL_P_CAP)
    return s_now if sharp_ok else None


def efficiency(p: float, ask: float) -> Optional[float]:
    if p is None or ask is None or not (0 < ask < 1) or p <= 0:
        return None
    return math.log(p / ask) / math.log(1.0 / ask)


def gate_leg(leg: Mapping[str, Any], *, floor: float = BOOSTER_FLOOR,
             venue: str = "kalshi") -> Tuple[str, Dict[str, str], List[str]]:
    """Run G0..G5. Returns (decision, gate_results, reasons).

    decision in {KEEP, DROP, REQUOTE, REFRESH, FREEZE, BLOCK}.
    """
    g: Dict[str, str] = {}
    why: List[str] = []
    sport = str(leg.get("sport", "")).lower()
    cls = str(leg.get("cls", "")).lower()
    side = str(leg.get("side", "yes")).lower()

    # G0 standing rules
    if venue == "kalshi" and sport == "ncaab":
        g["G0"] = "fail"; why.append("ncaab excluded on kalshi")
        return "BLOCK", g, why
    if venue == "kalshi" and is_prop(leg) and side == "yes" and not leg.get("is_prot"):
        g["G0"] = "fail"; why.append("YES player prop must be *PROT")
        return "BLOCK", g, why
    if leg.get("tighter_rung_same_player"):
        g["G0"] = "fail"; why.append("safer rung capped: switch player, never tighter rung")
        return "BLOCK", g, why
    g["G0"] = "pass"

    # G1 freshness
    live = bool(leg.get("live"))
    if not live and not leg.get("is_prot"):
        s_age = _f(leg.get("s_age_min"))
        max_age = SHARP_MAX_AGE_PROP_MIN if is_prop(leg) else SHARP_MAX_AGE_GAME_MIN
        if s_age is None or s_age > max_age:
            g["G1"] = "refresh_sharp"; why.append("sharp age %s > %s min" % (s_age, max_age))
            return "REFRESH", g, why
    qa = _f(leg.get("k_quote_age_s"))
    rq = _f(leg.get("requote_age_s"))
    if qa is None or qa > KALSHI_MAX_QUOTE_AGE_S or rq is None or rq > REQUOTE_MAX_AGE_S:
        g["G1"] = "requote"; why.append("kalshi quote/requote stale")
        return "REQUOTE", g, why
    if cls == "tail_total_no":
        ca = _f(leg.get("cons_total_age_min"))
        if ca is None or ca > CONS_TOTAL_MAX_AGE_MIN:
            g["G1"] = "block_consensus_age"; why.append("consensus total age %s min (fail closed)" % ca)
            return "BLOCK", g, why
    g["G1"] = "pass"

    # G2 news freeze
    if leg.get("news_flag"):
        na = _f(leg.get("news_age_min"))
        if na is not None and na < NEWS_FREEZE_MIN:
            g["G2"] = "freeze"; why.append("news %.0f min ago < %.0f" % (na, NEWS_FREEZE_MIN))
            return "FREEZE", g, why
        g["G2"] = "post_freeze_requoted"
    else:
        g["G2"] = "pass"

    # G3 steam
    tags: List[str] = []
    s_sel, s_now = _f(leg.get("s_p_sel")), _f(leg.get("s_p_now"))
    k_sel, k_now = _f(leg.get("k_mid_sel")), _f(leg.get("k_mid_now"))
    d_sharp = (s_now - s_sel) if (s_now is not None and s_sel is not None) else None
    d_kal = (k_now - k_sel) if (k_now is not None and k_sel is not None) else None
    lag_gap = (d_sharp - d_kal) if (d_sharp is not None and d_kal is not None) else None
    g["G3"] = "pass"
    if not live and d_sharp is not None:
        if d_sharp <= -STEAM_CUT and lag_gap is not None and lag_gap <= -STEAM_CUT:
            g["G3"] = "drop_stale_ask"; why.append("sharp fell %.3f, kalshi lagging %.3f" % (d_sharp, lag_gap))
            return "DROP", g, why
        if d_sharp <= -STEAM_CUT:
            g["G3"] = "keep_followed"; why.append("d_sharp<=-0.02 but kalshi followed")
        elif d_sharp >= STEAM_CUT and lag_gap is not None and lag_gap >= STEAM_CUT:
            g["G3"] = "boost"; tags.append("BOOST")
    if venue == "dabble" and sport == "ncaab" and "spread" in cls and side == "no" \
            and d_kal is not None and d_kal <= -NCAAB_KAL_DROP_CUT:
        g["G3"] = "drop_ncaab_underreaction"; why.append("ncaab spread NO kalshi mirror fell %.3f" % d_kal)
        return "DROP", g, why

    # G4 live
    if live:
        ta = _f(leg.get("tape_age_s"))
        w = _f(leg.get("k_width_now"))
        if ta is None or ta > LIVE_TAPE_MAX_AGE_S or leg.get("tape_mm"):
            g["G4"] = "stale_tape"; why.append("live tape stale or mismatched")
            return "REQUOTE", g, why
        if w is None or w > LIVE_MAX_WIDTH or k_now is None or k_now < LIVE_MIN_MID:
            g["G4"] = "fail"; why.append("live width/mid outside limits")
            return "DROP", g, why
        mkt = "spread" if "spread" in cls else ("total" if "total" in cls else cls)
        if (sport, mkt, int(leg.get("period") or 0)) in LIVE_SHADOW_VETOES:
            g["G4"] = "shadow_veto"; why.append("shadow veto %s %s period %s" % (sport, mkt, leg.get("period")))
            return "DROP", g, why
        g["G4"] = "pass"
    else:
        g["G4"] = "na"

    # G5 floor
    p = p_fresh(leg)
    need = max(floor, BOOSTER_FLOOR)
    if leg.get("is_prot"):
        need = max(need, PROT_FLOOR)
    if p is None or p < need:
        g["G5"] = "fail"; why.append("p_fresh %s < floor %.2f" % (p, need))
        return "DROP", g, why
    g["G5"] = "pass"
    why.extend(tags)
    return "KEEP", g, why


def count_boosters(anchors: Iterable[Mapping[str, Any]], boosters: Iterable[Mapping[str, Any]], *,
                   budget_clean: Optional[float] = None, floor: float = BOOSTER_FLOOR,
                   venue: str = "kalshi", max_legs: Optional[int] = None) -> Dict[str, Any]:
    """Spec §4.3. Greedy add of gated boosters while the fresh product clears budget_clean."""
    A = [dict(a) for a in anchors]
    for a in A:
        a["_p"] = p_fresh(a) if p_fresh(a) is not None else _f(a.get("k_mid_now")) or 0.0
    units = {a.get("game_unit") for a in A if a.get("game_unit")}
    prod = 1.0
    for a in A:
        prod *= a["_p"]
    if budget_clean is None:
        budget_clean = prod * 0.75
    cands = []
    log = []
    for b in boosters:
        dec, gates, why = gate_leg(b, floor=floor, venue=venue)
        log.append({"ticker": b.get("ticker"), "side": b.get("side"), "decision": dec, "gates": gates, "reasons": why})
        if dec != "KEEP":
            continue
        p = p_fresh(b)
        ask = _f(b.get("k_ask_now"))
        e = efficiency(p, ask) if ask is not None else None
        cands.append((("BOOST" in why), p, e if e is not None else 0.0, b))
    cands.sort(key=lambda t: (-t[1], not t[0], -t[2]))
    added = []
    for boost, p, e, b in cands:
        if max_legs is not None and len(A) + len(added) >= max_legs:
            break
        u = b.get("game_unit")
        if u and u in units:
            continue
        if e < DRAG_MIN_E:
            continue
        if prod * p < budget_clean:
            break
        prod *= p
        if u:
            units.add(u)
        added.append(dict(b, _p=p, _e=e))
    legs = A + added
    return {
        "legs": legs,
        "n_anchors": len(A),
        "n_boosters": len(added),
        "p_clean_fresh": prod,
        "expected_misses_fresh": sum(1 - l["_p"] for l in legs),
        "expected_misses_stale": sum(1 - (_f(l.get("k_mid_sel")) or l["_p"]) for l in legs),
        "gate_log": log,
    }


def dabble_fill16(candidates: Iterable[Mapping[str, Any]], *, floor: float = BOOSTER_FLOOR) -> List[Dict[str, Any]]:
    """Exactly 16 legs: gate each (venue=dabble), rank by p_fresh, one leg per game unit."""
    kept = []
    for c in candidates:
        dec, gates, why = gate_leg(c, floor=floor, venue="dabble")
        if dec == "KEEP":
            kept.append(dict(c, _p=p_fresh(c), _decision=dec))
    kept.sort(key=lambda r: -r["_p"])
    out, units = [], set()
    for r in kept:
        u = r.get("game_unit")
        if u and u in units:
            continue
        out.append(r)
        if u:
            units.add(u)
        if len(out) == 16:
            return out
    raise ValueError("only %d gated independent legs; Dabble needs exactly 16" % len(out))


def shadow_row(leg: Mapping[str, Any], decision: str, gates: Mapping[str, str], reasons: List[str],
               **extra: Any) -> Dict[str, Any]:
    s_sel, s_now = _f(leg.get("s_p_sel")), _f(leg.get("s_p_now"))
    k_sel, k_now = _f(leg.get("k_mid_sel")), _f(leg.get("k_mid_now"))
    d_sharp = None if s_sel is None or s_now is None else round(s_now - s_sel, 4)
    d_kal = None if k_sel is None or k_now is None else round(k_now - k_sel, 4)
    pf = p_fresh(leg)
    ask = _f(leg.get("k_ask_now"))
    row = {
        "schema": SCHEMA,
        "slate_date": leg.get("slate_date"), "wave": leg.get("wave"), "ticket_ref": leg.get("ticket_ref"),
        "ticker": leg.get("ticker"), "side": leg.get("side"), "sport": leg.get("sport"), "cls": leg.get("cls"),
        "game_unit": leg.get("game_unit"), "is_prot": bool(leg.get("is_prot")), "live": bool(leg.get("live")),
        "t_sel": leg.get("t_sel"), "t_place": leg.get("t_place"),
        "lead_h": None if leg.get("t_start") is None or leg.get("t_place") is None
        else round((float(leg["t_start"]) - float(leg["t_place"])) / 3600.0, 3),
        "k_mid_sel": k_sel, "k_mid_now": k_now, "k_ask_now": ask, "k_width_now": _f(leg.get("k_width_now")),
        "k_quote_age_s": _f(leg.get("k_quote_age_s")),
        "s_p_open": _f(leg.get("s_p_open")), "s_p_sel": s_sel, "s_p_now": s_now, "s_age_min": _f(leg.get("s_age_min")),
        "s_source": leg.get("s_source"),
        "d_sharp": d_sharp,
        "d_open": None if s_now is None or _f(leg.get("s_p_open")) is None else round(s_now - float(leg["s_p_open"]), 4),
        "d_kal": d_kal, "lag_gap": None if d_sharp is None or d_kal is None else round(d_sharp - d_kal, 4),
        "news_flag": int(bool(leg.get("news_flag"))), "news_age_min": _f(leg.get("news_age_min")),
        "cons_total_age_min": _f(leg.get("cons_total_age_min")),
        "tape_age_s": _f(leg.get("tape_age_s")), "tape_mm": leg.get("tape_mm"),
        "period": leg.get("period"), "need": leg.get("need"),
        "p_fresh": pf, "p_stale": k_sel if k_sel is not None else s_sel,
        "e_drag": None if pf is None or ask is None else round(efficiency(pf, ask) or 0.0, 4),
        "gates": dict(gates), "decision": decision, "reasons": list(reasons),
        "outcome": None, "post": {"k_mid_last_pregame": None, "post_drift": None, "tag": None},
    }
    row.update(extra)
    return row


def post_tag(row: Mapping[str, Any], *, k_ask_fill: float, k_mid_last_pregame: Optional[float],
             hit: int) -> Optional[str]:
    """Spec §6 tag order; only for misses."""
    if hit:
        return None
    if row.get("d_sharp") is not None and row["d_sharp"] <= -STEAM_CUT:
        return "STEAM_IGNORED"
    if k_mid_last_pregame is not None and (k_mid_last_pregame - k_ask_fill) <= -0.03:
        return "STEAM_AFTER"
    if row.get("news_flag"):
        return "NEWS"
    if row.get("live") or (row.get("tape_age_s") is not None and row["tape_age_s"] > LIVE_TAPE_MAX_AGE_S):
        return "LIVE_STATE"
    return "VARIANCE"


# ---- self test ---------------------------------------------------------------
def _base(**kw: Any) -> Dict[str, Any]:
    d = {"ticker": "KXNHLTOTAL-26DEC29AAABBB-10", "side": "no", "sport": "nhl", "cls": "tail_total_no",
         "game_unit": "26DEC29AAABBB|total", "k_mid_sel": 0.92, "k_mid_now": 0.92, "k_ask_now": 0.93,
         "k_width_now": 0.02, "k_quote_age_s": 30, "requote_age_s": 10, "s_p_sel": 0.93, "s_p_now": 0.93,
         "s_age_min": 5, "cons_total_age_min": 10}
    d.update(kw)
    return d


def selftest() -> int:
    fails = 0

    def chk(name: str, got: Any, want: Any) -> None:
        nonlocal fails
        ok = got == want
        print(("ok   " if ok else "FAIL ") + name + (": got %r want %r" % (got, want) if not ok else ""))
        if not ok:
            fails += 1

    chk("keep_basic", gate_leg(_base())[0], "KEEP")
    chk("p_fresh_min", p_fresh(_base(s_p_now=0.90)), 0.90)
    chk("p_fresh_stale_sharp_uses_mid", p_fresh(_base(s_age_min=45, s_p_now=0.80)), 0.92)
    chk("ncaab_kalshi_block", gate_leg(_base(sport="ncaab"))[0], "BLOCK")
    chk("yes_prop_needs_prot", gate_leg(_base(cls="prop_pts", is_prop=True, side="yes"))[0], "BLOCK")
    chk("tighter_rung_block", gate_leg(_base(tighter_rung_same_player=True))[0], "BLOCK")
    chk("sharp_stale_refresh", gate_leg(_base(s_age_min=25))[0], "REFRESH")
    chk("prop_sharp_29min_ok", gate_leg(_base(cls="prop_reb", is_prop=True, side="no", s_age_min=29))[0], "KEEP")
    chk("quote_stale_requote", gate_leg(_base(k_quote_age_s=300))[0], "REQUOTE")
    chk("cons_total_stale_block", gate_leg(_base(cons_total_age_min=90))[0], "BLOCK")
    chk("news_freeze", gate_leg(_base(news_flag=1, news_age_min=5))[0], "FREEZE")
    chk("news_after_freeze_keep", gate_leg(_base(news_flag=1, news_age_min=25))[0], "KEEP")
    chk("steam_kalshi_lag_drop", gate_leg(_base(s_p_now=0.90, k_mid_now=0.92))[0], "DROP")
    dec, g, why = gate_leg(_base(s_p_now=0.90, k_mid_now=0.90, k_ask_now=0.91))
    chk("steam_followed_keep", (dec, g["G3"]), ("KEEP", "keep_followed"))
    dec, g, why = gate_leg(_base(s_p_now=0.96, k_mid_now=0.92))
    chk("boost_tag", (dec, g["G3"], "BOOST" in why), ("KEEP", "boost", True))
    chk("floor_drop", gate_leg(_base(k_mid_now=0.84, s_p_now=0.84, k_mid_sel=0.84, s_p_sel=0.84))[0], "DROP")
    chk("prot_floor_96", gate_leg(_base(sport="nba", cls="prop_pts", is_prop=True, side="yes", is_prot=True,
                                        k_mid_now=0.95, k_mid_sel=0.95))[0], "DROP")
    chk("prot_ok_97", gate_leg(_base(sport="nba", cls="prop_pts", is_prop=True, side="yes", is_prot=True,
                                     k_mid_now=0.97, k_mid_sel=0.97))[0], "KEEP")
    live = _base(live=True, tape_age_s=20, tape_mm=False, k_width_now=0.02, k_mid_now=0.93, period=2)
    chk("live_keep", gate_leg(live)[0], "KEEP")
    chk("live_stale_tape", gate_leg(dict(live, tape_age_s=120))[0], "REQUOTE")
    chk("live_nhl_p1_veto", gate_leg(dict(live, period=1))[0], "DROP")
    chk("live_wide", gate_leg(dict(live, k_width_now=0.05))[0], "DROP")
    chk("dabble_ncaab_spread_drop", gate_leg(_base(sport="ncaab", cls="spread_no", k_mid_sel=0.92, k_mid_now=0.89,
                                                   s_p_sel=0.92, s_p_now=0.90), venue="dabble")[0], "DROP")
    chk("model_cap", p_fresh({"model_p": 0.995}), MODEL_P_CAP)

    anchors = [_base(ticker="A1", game_unit="g1", k_mid_now=0.97, k_mid_sel=0.97, s_p_now=0.97, s_p_sel=0.97)]
    boosters = [_base(ticker="B%d" % i, game_unit="g%d" % (i + 2), k_mid_now=0.95 - 0.01 * i,
                      k_mid_sel=0.95 - 0.01 * i, s_p_now=0.95 - 0.01 * i, s_p_sel=0.95 - 0.01 * i,
                      k_ask_now=0.955 - 0.01 * i) for i in range(6)]
    # desk check: products .97*.95*.94*.93 = .8056 >= .75, next *.92 = .7411 < .75 -> 3 boosters;
    # every e = ln(p/ask)/ln(1/ask) is about -0.09 to -0.12, above the -0.14 drag floor
    boosters.append(_base(ticker="DUP", game_unit="g2"))
    res = count_boosters(anchors, boosters, budget_clean=0.75)
    chk("count_respects_budget", res["p_clean_fresh"] >= 0.75, True)
    chk("count_unique_units", len({l.get("game_unit") for l in res["legs"]}) == len(res["legs"]), True)
    chk("count_n", res["n_boosters"], 3)

    pool = [_base(ticker="D%d" % i, game_unit="u%d" % i, k_mid_now=0.90 + 0.004 * (i % 10),
                  k_mid_sel=0.90 + 0.004 * (i % 10), s_p_now=0.95, s_p_sel=0.95) for i in range(20)]
    chk("dabble_16", len(dabble_fill16(pool)), 16)
    try:
        dabble_fill16(pool[:10])
        chk("dabble_short_raises", False, True)
    except ValueError:
        chk("dabble_short_raises", True, True)

    row = shadow_row(_base(), "KEEP", {"G0": "pass"}, [])
    chk("shadow_schema", row["schema"], SCHEMA)
    chk("post_tag_after", post_tag(row, k_ask_fill=0.93, k_mid_last_pregame=0.88, hit=0), "STEAM_AFTER")
    chk("post_tag_hit_none", post_tag(row, k_ask_fill=0.93, k_mid_last_pregame=0.88, hit=1), None)
    print("selftest: %d failure(s)" % fails)
    return 1 if fails else 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs", help="JSONL of enriched candidate legs; writes shadow rows to stdout")
    ap.add_argument("--venue", default="kalshi", choices=["kalshi", "dabble"])
    ap.add_argument("--floor", type=float, default=BOOSTER_FLOOR)
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.legs:
        ap.error("--legs or --selftest required")
    with open(a.legs) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            leg = json.loads(line)
            dec, gates, why = gate_leg(leg, floor=a.floor, venue=a.venue)
            sys.stdout.write(json.dumps(shadow_row(leg, dec, gates, why)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
