#!/usr/bin/env python3
"""CLA-172 prototype: de-duplicated, state-stamped booster inventory and ticket count budget.

SHADOW / RESEARCH ONLY. Pure functions over quote dicts. No network, no database, no orders.
It replaces the raw "booster-leg count" (market-sides at 80-98c) of
research/discovery/all_sport_booster_universe.md section 2 with counts that survive the
CLA-172 walk-forward checks:

  * probability for counting = mid (ask+bid)/2, never the ask        (report section 4)
  * width cap 4c, the cap the gate enforces (the count table used 5c) (report section 4)
  * pre-game and in-play sides are counted apart                      (report section 3)
  * one unit per player (outcome-independent) and one unit per game
    (payout-independent); ladder rungs and *PROT NO twins are not units (report section 6)
  * YES player props count only on *PROT series (standing rule)
  * six core sports only; NCAAB is counted but flagged not Kalshi-parlay eligible

Usage:
  python3 cla172_booster_inventory.py --selftest
  python3 cla172_booster_inventory.py --replay   # tracker panel -> shadow_inventory_replay.jsonl
"""
from __future__ import annotations
import json, math, re, sys, collections
from typing import Any, Iterable, Mapping, Optional

BAND_LO, BAND_HI = 0.80, 0.98      # count band from the GB-145 definition
MAX_WIDTH = 0.04                   # gate cap (preplacement_gate.OOS_MAX_SPREAD); GB-145 counted to 0.05
MIN_SIZE = 5                       # contracts displayed; None in the quote = not checked (flagged)
EPS = 1e-9
SPORT_PREFIX = (("KXNCAAMB", "ncaab"), ("KXNCAAWB", "ncaab"), ("KXNCAAB", "ncaab"), ("KXNCAAF", "ncaaf"),
                ("KXNBA", "nba"), ("KXNHL", "nhl"), ("KXNFL", "nfl"), ("KXMLB", "mlb"))
YES_ONLY = {"KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE", "KXNCAAWBGAME"}
PROP_STATS = {"PTS", "REB", "AST", "3PT", "PRA", "STL", "BLK", "STOCK", "2D", "3D", "GOAL", "FIRSTGOAL",
              "PASSYDS", "PASSTDS", "PASSINT", "PASSCOMP", "PASSATT", "REC", "RECYDS", "RSHYDS", "RSHATT",
              "RRYDS", "TD", "FIRSTTD", "KS", "HITS", "TB", "HR", "OUTS", "SOG", "SAVES"}
TOTAL_FAMS = {"TOTAL", "TEAMTOTAL", "1HTOTAL", "1QTOTAL", "1PTOTAL", "1HTEAMTOTAL", "TOTALPRECISE"}
SPREAD_FAMS = {"SPREAD", "1HSPREAD", "1QSPREAD", "1PSPREAD", "WINMARGIN"}


def parse(ticker: str) -> dict:
    parts = str(ticker).upper().split("-")
    series = parts[0]
    sport = next((s for p, s in SPORT_PREFIX if series.startswith(p)), None)
    prefix = next((p for p, s in SPORT_PREFIX if series.startswith(p)), "")
    fam = series[len(prefix):]
    prot = fam.endswith("PROT")
    base = fam[:-4] if prot else fam
    game = parts[1] if len(parts) > 1 else None
    tok = parts[2] if len(parts) > 2 else ""
    is_prop = base in PROP_STATS
    if is_prop:
        unit = f"{game}|{tok}"                       # one unit per player
        ladder = f"{unit}|{base}"
    else:
        unit = f"{game}|{base}"                      # one unit per game-line family
        ladder = f"{unit}|{re.sub(r'[0-9.]+$', '', tok)}"   # team letters keep the two spread sides apart
    return dict(series=series, sport=sport, fam=fam, base=base, prot=prot, game=game, is_prop=is_prop,
                unit=unit, ladder=ladder)


def leg_class(p: Mapping[str, Any], side: str) -> str:
    if p["is_prop"]:
        if side == "yes":
            return "PROT_FLOOR_YES" if p["prot"] else "STD_PROP_YES"
        return "PROT_NO_TWIN" if p["prot"] else "PROP_CEILING_NO"
    if p["base"] in TOTAL_FAMS:
        return "TAIL_TOTAL_NO" if side == "no" else "TOTAL_FLOOR_YES"
    if p["base"] in SPREAD_FAMS:
        return "ALT_SPREAD_NO" if side == "no" else "SPREAD_YES"
    return "OTHER_LINE"


def vet(q: Mapping[str, Any]) -> dict:
    """q: {ticker, side, ask, bid, size?, state?('pre'|'live')}. Returns the row with class, mid and reasons."""
    p = parse(q["ticker"]); side = str(q.get("side", "")).lower()
    ask, bid, size = q.get("ask"), q.get("bid"), q.get("size")
    reasons = []; flags = []
    if p["sport"] is None: reasons.append("non_core_sport")
    if ask is None or bid is None or not bid > 0: reasons.append("no_two_sided_quote")
    else:
        if ask < BAND_LO - EPS or ask > BAND_HI + EPS: reasons.append("ask_outside_80_98")
        if ask - bid > MAX_WIDTH + EPS: reasons.append("width_over_4c")
    if size is None: flags.append("size_not_checked")
    elif size < MIN_SIZE: reasons.append("size_under_5")
    if side == "no" and p["series"] in YES_ONLY: reasons.append("no_side_on_yes_only_event")
    cls = leg_class(p, side)
    if cls == "STD_PROP_YES": reasons.append("yes_prop_without_PROT")
    if cls == "PROT_NO_TWIN": reasons.append("no_side_of_PROT_market_twin")
    if p["sport"] == "ncaab": flags.append("ncaab_not_kalshi_parlay_eligible")
    mid = None if (ask is None or bid is None) else (ask + bid) / 2
    return dict(q, **p, side=side, cls=cls, mid=mid, state=q.get("state", "pre"), ok=not reasons, reasons=reasons, flags=flags)


def inventory(quotes: Iterable[Mapping[str, Any]], asof: str = "") -> list:
    """One shadow row per (sport, state, class)."""
    rows = [vet(q) for q in quotes]
    out = []
    key = lambda r: (r["sport"], r["state"], r["cls"])
    groups = collections.defaultdict(list)
    for r in rows:
        if r["sport"] is not None: groups[key(r)].append(r)
    for (sport, state, cls), g in sorted(groups.items()):
        band = [r for r in g if r.get("ask") is not None and BAND_LO - EPS <= r["ask"] <= BAND_HI + EPS]
        ok = [r for r in g if r["ok"]]
        best_unit = {}
        for r in ok:                                   # safest side per unit = highest mid
            if r["unit"] not in best_unit or r["mid"] > best_unit[r["unit"]]["mid"]: best_unit[r["unit"]] = r
        best_game = {}
        for r in best_unit.values():
            if r["game"] not in best_game or r["mid"] > best_game[r["game"]]["mid"]: best_game[r["game"]] = r
        rej = collections.Counter(x for r in g for x in r["reasons"])
        out.append(dict(
            schema="cla172_booster_inventory_v1", asof=asof, sport=sport, state=state, cls=cls,
            raw_sides_80=len(band), raw_sides_90=sum(1 for r in band if r["ask"] >= 0.90 - EPS), raw_sides_95=sum(1 for r in band if r["ask"] >= 0.95 - EPS),
            eligible_sides=len(ok), eligible_sides_90=sum(1 for r in ok if r["mid"] >= 0.90),
            ladders=len({r["ladder"] + "|" + r["side"] for r in ok}), units=len(best_unit), games=len(best_game),
            exp_miss_ask=round(sum(1 - r["ask"] for r in ok), 3), exp_miss_mid=round(sum(1 - r["mid"] for r in ok), 3),
            unit_mean_mid=round(sum(r["mid"] for r in best_unit.values()) / len(best_unit), 4) if best_unit else None,
            log_capacity_units=round(sum(math.log(1 / r["ask"]) for r in best_unit.values()), 4),
            log_capacity_games=round(sum(math.log(1 / r["ask"]) for r in best_game.values()), 4),
            size_checked=all(r.get("size") is not None for r in g), kalshi_parlay_eligible=(sport != "ncaab"),
            rejected=dict(rej)))
    return out


def poisson_binomial_le(ps: list, k: int) -> float:
    """P(at most k misses) for independent legs with hit probabilities ps."""
    f = [1.0]
    for p in ps:
        g = [0.0] * (len(f) + 1)
        for i, v in enumerate(f):
            g[i] += v * p; g[i + 1] += v * (1 - p)
        f = g
    return sum(f[: k + 1])


def ticket_count_budget(legs: Iterable[Mapping[str, Any]], allowed_misses: int = 1) -> dict:
    """Pre-bet telemetry for one ticket. legs: {ticker, side, ask, bid}. allowed_misses = 1 with Protected Picks."""
    rows = [vet(l) for l in legs]
    ps = [r["mid"] if r["mid"] is not None else r.get("ask") for r in rows]
    ps = [min(max(p, 0.01), 0.999) for p in ps if p is not None]
    per_unit = collections.Counter(r["unit"] for r in rows); per_game = collections.Counter(r["game"] for r in rows)
    per_ladder = collections.Counter(r["ladder"] + "|" + r["side"] for r in rows)
    lam = sum(1 - p for p in ps)
    return dict(schema="cla172_ticket_count_budget_v1", n_legs=len(rows), n_band=sum(1 for r in rows if r.get("ask") is not None and BAND_LO <= r["ask"] <= BAND_HI),
                units=len(per_unit), games=len(per_game), max_legs_per_game=max(per_game.values()) if per_game else 0,
                same_player_extra_legs=sum(v - 1 for v in per_unit.values() if v > 1), same_ladder_extra_legs=sum(v - 1 for v in per_ladder.values() if v > 1),
                exp_miss_mid=round(lam, 3), p_clean=round(poisson_binomial_le(ps, 0), 5), p_within_allowed=round(poisson_binomial_le(ps, allowed_misses), 5),
                posted_mult_at_ask=round(1 / math.prod(r["ask"] for r in rows if r.get("ask")), 3) if rows else None,
                rule_blocks=sorted({x for r in rows for x in r["reasons"] if x in ("yes_prop_without_PROT", "non_core_sport", "width_over_4c", "no_two_sided_quote")}),
                advisories=[a for a, c in (("exp_miss_over_1.68_for_one_allowed_miss", lam > 1.68 and allowed_misses == 1),
                                           ("exp_miss_over_0.69_for_clean_ticket", lam > 0.69 and allowed_misses == 0),
                                           ("same_player_duplicate_units", any(v > 1 for v in per_unit.values()))) if c])


def _selftest() -> None:
    q = [dict(ticker="KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-8", side="no", ask=0.95, bid=0.93, size=40),
         dict(ticker="KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-10", side="no", ask=0.98, bid=0.97, size=40),      # same ladder
         dict(ticker="KXNBAPTS-26DEC26DETCHI-DETATHOMPSON9-20", side="no", ask=0.92, bid=0.91, size=12),      # same player
         dict(ticker="KXNBAPTS-26DEC26DETCHI-CHITJONES30-20", side="no", ask=0.96, bid=0.90, size=12),        # 6c wide
         dict(ticker="KXNBAPTS-26DEC26DETCHI-CHINPOWELL24-10", side="yes", ask=0.94, bid=0.93, size=12),      # YES without PROT
         dict(ticker="KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-10", side="yes", ask=0.94, bid=0.92, size=12),
         dict(ticker="KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-25", side="no", ask=0.90, bid=0.89, size=12),   # PROT NO twin
         dict(ticker="KXNHLTOTAL-26DEC26PITCAR-10", side="no", ask=0.94, bid=0.93, size=9, state="live"),
         dict(ticker="KXNHLTOTAL-26DEC26PITCAR-11", side="no", ask=0.97, bid=0.96, size=9, state="live"),
         dict(ticker="KXNHLTOTAL-26DEC26NYIBOS-10", side="no", ask=0.85, bid=0.84, size=3),                   # size 3
         dict(ticker="KXEPLTOTAL-26DEC27CRYARS-6", side="no", ask=0.97, bid=0.96, size=50),                   # soccer
         dict(ticker="KXNCAAMBSPREAD-26DEC27DUKEUNC-UNC12", side="no", ask=0.93, bid=0.92, size=20),
         dict(ticker="KXNBAGAME-26DEC26DETCHI-CHI", side="no", ask=0.90, bid=0.89, size=20)]
    inv = {(r["sport"], r["state"], r["cls"]): r for r in inventory(q, "selftest")}
    c = inv[("nba", "pre", "PROP_CEILING_NO")]
    assert c["raw_sides_80"] == 4 and c["eligible_sides"] == 3 and c["ladders"] == 2 and c["units"] == 1 and c["games"] == 1, c
    assert c["rejected"] == {"width_over_4c": 1}, c
    assert inv[("nba", "pre", "STD_PROP_YES")]["eligible_sides"] == 0
    assert inv[("nba", "pre", "PROT_FLOOR_YES")]["units"] == 1 and inv[("nba", "pre", "PROT_NO_TWIN")]["eligible_sides"] == 0
    t = inv[("nhl", "live", "TAIL_TOTAL_NO")]; assert t["eligible_sides"] == 2 and t["units"] == 1, t
    assert inv[("nhl", "pre", "TAIL_TOTAL_NO")]["rejected"] == {"size_under_5": 1}
    assert not any(k[0] is None for k in inv) and ("ncaab", "pre", "ALT_SPREAD_NO") in inv and not inv[("ncaab", "pre", "ALT_SPREAD_NO")]["kalshi_parlay_eligible"]
    assert inv[("nba", "pre", "OTHER_LINE")]["rejected"] == {"no_side_on_yes_only_event": 1}
    assert abs(poisson_binomial_le([0.9, 0.9], 0) - 0.81) < 1e-12 and abs(poisson_binomial_le([0.9, 0.9], 1) - 0.99) < 1e-12
    b = ticket_count_budget(q[:3] + [q[5]])
    assert b["n_legs"] == 4 and b["units"] == 2 and b["same_player_extra_legs"] == 2 and b["same_ladder_extra_legs"] == 1, b
    assert "same_player_duplicate_units" in b["advisories"] and b["rule_blocks"] == [], b
    assert ticket_count_budget([q[4]])["rule_blocks"] == ["yes_prop_without_PROT"]
    print("SELFTEST PASS")


def _replay() -> None:
    """Replay over the CLA-172 tracker panel (last pre-tip quote per leg): writes one shadow row per slate/sport/class with realised misses."""
    here = __file__.rsplit("/", 1)[0] + "/"
    by = collections.defaultdict(list)
    for line in open(here + "panel.jsonl"):
        r = json.loads(line)
        by[r["d"]].append(dict(ticker=r["tk"], side=r["sd"], ask=r["a"], bid=r["b"], size=None, state="pre", y=r["y"]))
    n = 0
    with open(here + "shadow_inventory_replay.jsonl", "w") as o:
        for d in sorted(by):
            rows = inventory(by[d], asof=d)
            vetted = [vet(q) for q in by[d]]
            for row in rows:
                g = [v for v in vetted if v["ok"] and v["sport"] == row["sport"] and v["cls"] == row["cls"] and v.get("y") is not None]
                row["graded_sides"] = len(g); row["realised_miss"] = sum(1 - v["y"] for v in g)
                row["exp_miss_mid_graded"] = round(sum(1 - v["mid"] for v in g), 3); row["exp_miss_ask_graded"] = round(sum(1 - v["ask"] for v in g), 3)
                o.write(json.dumps(row) + "\n"); n += 1
    print("wrote", n, "rows to shadow_inventory_replay.jsonl")
    tot = collections.defaultdict(lambda: [0, 0, 0.0, 0.0, 0, 0, 0])
    for line in open(here + "shadow_inventory_replay.jsonl"):
        r = json.loads(line); t = tot[(r["sport"], r["cls"])]
        t[0] += r["graded_sides"]; t[1] += r["realised_miss"]; t[2] += r["exp_miss_mid_graded"]; t[3] += r["exp_miss_ask_graded"]; t[4] += r["raw_sides_80"]; t[5] += r["eligible_sides"]; t[6] += r["units"]
    for k, t in sorted(tot.items()):
        print(f"  {k[0]:6s} {k[1]:16s} raw80={t[4]:6d} eligible={t[5]:6d} units={t[6]:5d} graded={t[0]:6d} miss={t[1]:5d} exp_mid={t[2]:8.1f} exp_ask={t[3]:8.1f}")


if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest()
    elif "--replay" in sys.argv: _replay()
    else: print(__doc__)
