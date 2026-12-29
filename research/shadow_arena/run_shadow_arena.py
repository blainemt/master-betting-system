#!/usr/bin/env python3
"""50-ticket Shadow Arena (GB-153). Paper parlays only; zero real dollars; no orders/RFQs.

Builds 50 shadow tickets per slate across four strategy buckets:
  A. prot_star_floors        (15 tickets): 15-30 legs of *PROT YES player floors
  B. prot_plus_tail_boosters (15 tickets): *PROT YES floors + independent team-level
     extreme tail boosters from games with no other leg on the ticket
     (NHL NO Over 9.5 and NBA/NFL/NCAAF/MLB equivalents: game-total NO, spread NO)
  C. right_tail_rockets      (10 tickets): 4-6 leg YES alt high-rung breakouts
  D. dabble16_v21            (10 tickets): Dabble 16-leg v2.1 shadow slips

Kalshi legs come from the pre-warmed pool (data/prewarm_pool/latest_pool.json) and, for
bucket C, from a GET-only scan of *PROT series (reusing prewarm_pool helpers).
Dabble slips come from the v2.1 builder output (dry run) plus deterministic variants.
Writes research/shadow_arena/slates/<YYYY-MM-DD>.json.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from research.live_snipe import prewarm_pool as pw  # noqa: E402
from research.live_snipe import fast_parlay_placer as fp  # noqa: E402

PT = ZoneInfo("America/Los_Angeles")
SLATES = REPO / "research" / "shadow_arena" / "slates"
POOL = REPO / "data" / "prewarm_pool" / "latest_pool.json"
BUCKETS = {"prot_star_floors": 15, "prot_plus_tail_boosters": 15, "right_tail_rockets": 10, "dabble16_v21": 10}
CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
# Minimum rung for a leg to count as a right-tail (high alt) breakout, by series stat code.
RIGHT_TAIL_MIN_RUNG = {
    "NBAPTS": 25, "NBAREB": 10, "NBAAST": 8, "NBA3PT": 4, "NBAPRA": 35,
    "NFLRECYDS": 70, "NFLRSHYDS": 70, "NFLPASSYDS": 250, "NFLREC": 6, "NFLRRYDS": 100,
    "NFLPASSTDS": 2, "NFLTD": 2,
    "NHLPTS": 2, "NHLGOAL": 2, "NHLAST": 2, "NHLSHOT": 4, "NHLSOG": 4,
    "MLBHIT": 2, "MLBHR": 1, "MLBTB": 3, "MLBK": 7,
}
TAIL_MIN_ASK = {"nhl": 0.90, "nba": 0.90, "nfl": 0.90, "ncaaf": 0.90, "mlb": 0.88, "ncaab": 0.90}


def load_pool(path: Path) -> dict:
    return json.loads(path.read_text())


def p_of(l: dict) -> float:
    if l.get("phase") == "live":
        return float(l.get("side_ask") or 0)
    bp = l.get("best_p")
    return float(bp) if bp is not None else float(l.get("side_ask") or 0)


def kleg(l: dict) -> dict:
    keys = ("ticker", "side", "title", "sport", "game_key", "leg_type", "kind", "side_ask", "side_bid",
            "model_p", "sharp_p", "best_p", "prob_source", "phase", "player", "rung", "line", "start_utc",
            "protected", "series")
    d = {k: l.get(k) for k in keys if k in l}
    d["venue"] = "kalshi"
    return d


def ticket_stats(legs: list, pkey="p") -> dict:
    ps = [x.get(pkey) for x in legs if x.get(pkey) is not None]
    posted = 1.0
    for x in legs:
        a = x.get("side_ask") or x.get("price")
        if a:
            posted /= float(a)
    return {"n_legs": len(legs), "joint_p_est": round(math.prod(ps), 6) if ps and len(ps) == len(legs) else None,
            "posted_mult_est": round(posted, 2) if legs else None,
            "games": len({x.get("game_key") or x.get("game") for x in legs})}


def rotate(seq: list, k: int) -> list:
    if not seq:
        return []
    k %= len(seq)
    return seq[k:] + seq[:k]


def build_bucket_a(floors: list, n_tickets=15) -> list:
    ranked = sorted(floors, key=lambda l: (-p_of(l), l["ticker"]))
    out = []
    sizes = [15, 18, 20, 22, 24, 25, 26, 28, 30, 16, 19, 21, 23, 27, 29]
    for i in range(n_tickets):
        size = sizes[i % len(sizes)]
        if i < 5 or len(ranked) <= size:
            chosen = ranked[:size]
            variant = "top_%d_by_probability" % size
        else:
            # diversify: keep the safest core, rotate the remainder
            core = ranked[: max(5, size // 2)]
            rest = rotate(ranked[len(core):], (i - 4) * 2)
            chosen = core + rest[: max(0, size - len(core))]
            variant = "core_%d_plus_rotated" % len(core)
        legs = [dict(kleg(l), p=round(p_of(l), 4)) for l in chosen]
        out.append({"bucket": "prot_star_floors", "variant": variant, "legs": legs})
    return out


EXTREME_TOTAL_LINE = {"nhl": 8.5, "nba": 245.5, "nfl": 55.5, "ncaaf": 65.5, "mlb": 12.5, "ncaab": 175.5}


def is_tail_booster(l: dict) -> bool:
    if l.get("side") != "no" or l.get("kind") not in ("game_total", "spread", "team_total"):
        return False
    sport = str(l.get("sport", "")).lower()
    if l.get("kind") == "game_total" and (l.get("line") or 0) < EXTREME_TOTAL_LINE.get(sport, 0):
        return False
    if l.get("best_p") is not None and l["best_p"] < 0.85:
        return False
    return (l.get("side_ask") or 0) >= TAIL_MIN_ASK.get(sport, 0.90)


def build_bucket_b(floors: list, boosters: list, n_tickets=15) -> list:
    fr = sorted(floors, key=lambda l: (-p_of(l), l["ticker"]))
    # extreme game-total NO first (NHL NO Over 9.5 style), then spread NO / team-total NO
    br = sorted(boosters, key=lambda l: (0 if l.get("kind") == "game_total" else 1, -p_of(l), l["ticker"]))
    out = []
    for i in range(n_tickets):
        n_floor = [10, 12, 14, 16, 18][i % 5]
        n_boost = [3, 4, 5][i % 3]
        floors_i = fr[:n_floor] if i < 5 else fr[: n_floor // 2] + rotate(fr[n_floor // 2:], i)[: n_floor - n_floor // 2]
        used_games = {l["game_key"] for l in floors_i}
        boosts = []
        for b in rotate(br, i):
            if b["game_key"] in used_games:
                continue
            boosts.append(b)
            used_games.add(b["game_key"])
            if len(boosts) >= n_boost:
                break
        legs = [dict(kleg(l), p=round(p_of(l), 4)) for l in floors_i] + \
               [dict(kleg(b), p=round(p_of(b), 4), booster=True) for b in boosts]
        out.append({"bucket": "prot_plus_tail_boosters", "variant": "%d_floors+%d_boosters" % (len(floors_i), len(boosts)),
                    "boosters_independent": all(b["game_key"] not in {l["game_key"] for l in floors_i} for b in boosts),
                    "legs": legs})
    return out


def scan_right_tail(slate_dates: list, *, min_ask=0.20, max_ask=0.60, workers=8) -> list:
    """GET-only scan of *PROT series for high alt rungs priced in the breakout band."""
    transport = pw.GetOnly(pw.default_req())
    tokens = [pw.date_token(d) for d in slate_dates]
    scan = pw.scan_markets(transport, tokens, workers=workers)
    now = datetime.now(PT)
    cands = []
    for se, ms in scan["markets_by_series"].items():
        if pw.market_kind(se) != "prot_prop":
            continue
        sport = pw.series_sport(se)
        for m in ms:
            if m.get("status") not in ("active", "open"):
                continue
            leg = pw.base_leg(m, "yes", "prot_prop", sport, now)
            if fp.PROTECTED_RULE_TEXT not in leg["rules_secondary"]:
                continue
            if not (min_ask <= leg["side_ask"] <= max_ask) or leg["spread"] > 0.10:
                continue
            player, rung = pw.prop_player_and_rung(m)
            code = se[2:].replace("PROT", "")
            min_rung = RIGHT_TAIL_MIN_RUNG.get(code)
            if min_rung is None or rung is None or rung < min_rung:
                continue
            leg.update(player=player, rung=rung, leg_type="prot_yes_right_tail", min_right_tail_rung=min_rung)
            cands.append(leg)
    # keep the highest rung per player+stat inside the band (true right tail)
    best: dict = {}
    for l in cands:
        k = pw._player_key(l)
        if k not in best or (l.get("rung") or 0) > (best[k].get("rung") or 0):
            best[k] = l
    return list(best.values()), transport.calls


def build_bucket_c(cands: list, models: dict, n_tickets=10) -> list:
    for l in cands:
        mp = pw.model_prob_for_prop(l, models)
        if mp:
            l.update(mp)
        pw.combine_probs(l)
    # prefer model-supported breakouts: rank by model_p / price (value) then probability
    def score(l):
        mp = l.get("model_p")
        return (-(mp if mp is not None else l["side_ask"] * 0.9), l["ticker"])
    ranked = sorted(cands, key=score)
    out = []
    for i in range(n_tickets):
        size = [4, 5, 6, 5, 4][i % 5]
        legs, players, games = [], set(), {}
        for l in rotate(ranked, i * 2):
            pk = pw.norm_name(l.get("player"))
            if pk in players:
                continue
            if games.get(l["game_key"], 0) >= 2:
                continue
            legs.append(l)
            players.add(pk)
            games[l["game_key"]] = games.get(l["game_key"], 0) + 1
            if len(legs) >= size:
                break
        out.append({"bucket": "right_tail_rockets",
                    "variant": "%d_leg_alt_high_rung" % len(legs),
                    "legs": [dict(kleg(l), p=(l.get("model_p") if l.get("model_p") is not None else l["side_ask"]))
                             for l in legs]})
    return out


def _dabble_sources(slate: str) -> list:
    pats = [str(REPO / "research" / "dabble_tracking" / "backtest_gb151" / "dryrun_v21_snapshot*.json"),
            "/tmp/dab_v2_test/*v2*.json", "/tmp/dab_v2_test/*/*.json",
            str(REPO / "research" / "dabble_tracking" / "slips" / ("%s_dabble16*.json" % slate))]
    docs = []
    for pat in pats:
        for f in glob.glob(pat):
            try:
                d = json.loads(Path(f).read_text())
            except Exception:
                continue
            if isinstance(d, dict) and isinstance(d.get("legs"), list) and len(d["legs"]) == 16 and d.get("date") == slate:
                docs.append((f, d))
    docs.sort(key=lambda fd: (0 if "v2.1" in str(fd[1].get("selector", "")) or "v2" in Path(fd[0]).name else 1,
                              -os.path.getmtime(fd[0])))
    return docs


def _dleg(l: dict) -> dict:
    keys = ("player", "team", "league", "stat", "line", "side", "selection", "game", "short", "start_utc",
            "espn_event", "p_est", "model_p", "sharp_p", "market_fair_p", "dabble_decimal_at_build")
    d = {k: l.get(k) for k in keys if k in l}
    d["venue"] = "dabble"
    d["sport"] = str(l.get("league") or "").upper()
    d["p"] = l.get("p_est") if l.get("p_est") is not None else l.get("market_fair_p")
    if l.get("dabble_decimal_at_build"):
        d["price"] = round(1.0 / float(l["dabble_decimal_at_build"]), 4)
    return d


def _dkey(l: dict):
    return (l.get("player"), l.get("stat"), l.get("line"), l.get("side"))


def build_bucket_d(slate: str, n_tickets=10) -> tuple:
    docs = _dabble_sources(slate)
    if not docs:
        return [], {"reason": "no 16-leg Dabble slip found for slate"}
    base_path, base = docs[0]
    base_legs = [l for l in base["legs"] if str(l.get("league", "")).upper() in CORE]
    pool: dict = {}
    for f, d in docs:
        for l in list(d.get("legs") or []) + list(d.get("backups") or []):
            if str(l.get("league", "")).upper() in CORE:
                pool.setdefault(_dkey(l), l)
    alternates = sorted([l for k, l in pool.items() if k not in {_dkey(x) for x in base_legs}],
                        key=lambda l: -(l.get("p_est") or l.get("market_fair_p") or 0))
    out = [{"bucket": "dabble16_v21", "variant": "v21_base", "source": base_path,
            "legs": [_dleg(l) for l in base_legs]}]
    weakest = sorted(range(len(base_legs)), key=lambda i: (base_legs[i].get("p_est") or 0))
    k = 0
    while len(out) < n_tickets and alternates:
        legs = list(base_legs)
        swaps = 1 + (k % 3)
        alt_rot = rotate(alternates, k)
        done = 0
        for wi in weakest:
            if done >= swaps or done >= len(alt_rot):
                break
            cand = alt_rot[done]
            if any(x.get("player") == cand.get("player") for j, x in enumerate(legs) if j != wi):
                continue
            legs[wi] = cand
            done += 1
        if len(legs) == 16 and done:
            out.append({"bucket": "dabble16_v21", "variant": "v21_swap_%d_weakest" % done, "source": base_path,
                        "legs": [_dleg(l) for l in legs]})
        k += 1
        if k > 60:
            break
    # if not enough alternates, add rotated source slips (still 16 legs) as additional shadows
    j = 1
    while len(out) < n_tickets and j < len(docs):
        f, d = docs[j]
        legs = [l for l in d["legs"] if str(l.get("league", "")).upper() in CORE]
        if len(legs) == 16:
            out.append({"bucket": "dabble16_v21", "variant": "saved_slip_shadow", "source": f,
                        "legs": [_dleg(l) for l in legs]})
        j += 1
    return out, {"base": base_path, "sources": len(docs), "alternates": len(alternates),
                 "base_selector": base.get("selector")}


def run(args) -> dict:
    now = datetime.now(PT)
    slate = args.date or now.date().isoformat()
    pool = load_pool(Path(args.pool))
    legs = [l for l in pool.get("legs", []) if str(l.get("sport", "")).upper() in CORE - {"NCAAB"}]
    floors = [l for l in legs if l.get("kind") == "prot_prop" and l.get("side") == "yes" and "PROT" in l["ticker"].split("-")[0]]
    boosters = [l for l in legs if is_tail_booster(l)]
    slate_d = datetime.fromisoformat(slate).date()
    dates = [slate_d, slate_d + timedelta(days=1)] if args.include_next_day else [slate_d]
    rt_calls = 0
    if args.right_tail_file:
        rt = json.loads(Path(args.right_tail_file).read_text())
    else:
        rt, rt_calls = scan_right_tail(dates)
    models = pw.load_models(dates)
    tickets = []
    tickets += build_bucket_a(floors)
    tickets += build_bucket_b(floors, boosters)
    tickets += build_bucket_c(rt, models)
    d_tickets, d_info = build_bucket_d(slate)
    tickets += d_tickets
    for i, t in enumerate(tickets, 1):
        t["ticket_id"] = "SHADOW_%s_%02d_%s" % (slate.replace("-", ""), i, t["bucket"])
        t["paper_only"] = True
        t["stake_dollars"] = 0
        t.update(ticket_stats(t["legs"]))
        t["status"] = "pending"
    counts: dict = {}
    for t in tickets:
        counts[t["bucket"]] = counts.get(t["bucket"], 0) + 1
    doc = {
        "slate_date": slate, "generated_pt": now.isoformat(timespec="seconds"), "paper_only": True,
        "real_dollars": 0, "pool_generated_pt": pool.get("generated_pt"),
        "n_tickets": len(tickets), "bucket_counts": counts, "bucket_targets": BUCKETS,
        "inputs": {"prot_floors": len(floors), "tail_boosters": len(boosters), "right_tail_candidates": len(rt),
                   "right_tail_get_calls": rt_calls, "dabble": d_info},
        "tickets": tickets,
    }
    out = Path(args.out) if args.out else SLATES / ("%s.json" % slate)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1, default=str))
    os.replace(tmp, out)
    doc["out"] = str(out)
    return doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", default=None)
    ap.add_argument("--pool", default=str(POOL))
    ap.add_argument("--out", default=None)
    ap.add_argument("--include-next-day", action="store_true")
    ap.add_argument("--right-tail-file", default=None, help="offline right-tail candidates JSON (tests)")
    a = ap.parse_args(argv)
    d = run(a)
    print(json.dumps({k: d[k] for k in ("slate_date", "generated_pt", "n_tickets", "bucket_counts", "inputs", "out")},
                     default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
