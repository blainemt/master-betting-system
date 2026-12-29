#!/usr/bin/env python3
"""Exp 108 — IDEA-145 overlapping vs game-disjoint 3-ticket sets.

PREREGISTERED (declared before any confirmation-window computation).
PAPER ONLY. Read-only on paper-trial leg_grades / candidates and the Dec 1
jsonl / receipts. No builder/placer change. Exploratory / unregistered
(8 preregs remain open; no new prereg opened).

Question: at equal ticket EV, do game-disjoint 3-ticket sets have a higher
P(at least one ticket hits) than tightly overlapping 3-ticket sets?
Adopt a max-1-shared-game rule only if the relative gain
  (P_disjoint - P_overlap) / P_overlap
is >= 0.20 AND the night-clustered bootstrap CI on that gain (and on
ΔP = P_disjoint - P_overlap) excludes 0.

Windows (America/Los_Angeles):
  CONFIRM / rule-selection: graded paper-trial nights 2026-11-06 .. 2026-11-27.
  Nov 28-29 are excluded from rule selection (Nov 28 grades, if present, are
  descriptive only; Nov 29 has no leg_grades).
  Dec 1 real placed tickets are descriptive only (hypothesis-generating slate;
  T1a may still be open).

Data note on "cal_EV":
  Paper-trial leg_grades and candidates have model_p and ask, not cal_p.
  Equalization uses eq_EV := prod(model_p) / prod(ask) for a 6-leg ticket
  (fee ignored for matching only). This is a model-implied EV, not
  cal_EV_filled. If that proxy is judged insufficient, the idea cannot be
  scored on literal cal_EV and the missing field is cal_p on graded legs.
  We still run the equal-eq_EV comparison because the hypothesis is about
  game-overlap correlation, not about calibration.

Construction (frozen, outcome-blind; realized grades are used only after
sets are chosen):
  Eligible legs: league in {nba, nhl}, grade in {win, loss},
  0.85 <= ask <= 0.97, 0.001 < model_p < 0.999 (drop Exp-90 saturation /
  zero-mass Out sides). One row per (ticker, side).
  Game key: candidates.event_id if joinable, else ticker event code.
  Per game, take the 2 eligible legs with highest model_p (tie: ticker).
  A ticket is a 3-game set (6 legs, 2 per game). Ticket HITS iff all 6
  legs grade == win.
  OVERLAP arm: T1={A,B,C}, T2={A,B,D}, T3={A,B,E} — every pair shares
  exactly 2 games (the core).
  DISJOINT arm: 3 tickets on 9 distinct games (pairwise empty intersection).
  Night is usable only if it has >= 9 eligible games.
  Overlap set choice: among all 2-core + 3-thirds combinations, pick the
  set whose mean eq_EV is closest to the median of all such overlap means
  (pre-outcome; no peeking at hits). Ties: lexicographic (core, thirds).
  Disjoint match: sample N_SAMPLE=400 random 9-game subsets (rng seed 145);
  for each, enumerate the 280 unlabeled partitions into 3 triples; pick the
  partition whose mean eq_EV is closest to the chosen overlap mean. Ties:
  lexicographic. Accept the night only if
    |E_disj - E_olap| / mean(E_disj, E_olap) <= EV_TOL=0.10.
  Nights that cannot be matched are skipped (reported).

Metric: P_arm = mean over included nights of 1{>=1 of the 3 tickets hits}.
Night-clustered bootstrap: B=5000, seed=145, resample nights with
replacement, percentile 95% CI on ΔP and on relative gain. If a resample
has P_overlap == 0, relative gain is treated as undefined and that draw is
dropped from the relative-gain CI (ΔP CI still uses every draw).

IDEA-56 holdout line is printed on the verdict: date_min, date_max, n_days,
n_games. n_days < 14 = TOO SHORT, cannot adopt.

Verdict:
  ALIVE: n_days>=14, relative gain point >= 0.20, and both CIs exclude 0.
  DEAD: n_days>=14 and (point < 0.20 and ΔP CI excludes 0 as <=0, or
        point CI entirely below 0.20). Do not adopt.
  INCONCLUSIVE: TOO SHORT, or CI on ΔP or relative gain includes 0, or
        nights cannot be built/matched.
  The max-1-shared-game rule is adopted only under ALIVE.
"""
from __future__ import annotations

import gzip
import json
import math
import os
import random
from collections import defaultdict
from datetime import date, datetime
from itertools import combinations
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
DAYS = ROOT / "data/paper_trial_2026-11-06_to_2026-12-05/days"
JSONL = ROOT / "data/real_kalshi_combos.jsonl"
BETS = ROOT / "data/real_bets"
OUT = ROOT / "research/strategy_lab/exp108_idea145_results.json"

PT = ZoneInfo("America/Los_Angeles")
CONFIRM_LO = date(2026, 11, 6)
CONFIRM_HI = date(2026, 11, 27)
ASK_LO, ASK_HI = 0.85, 0.97
P_LO, P_HI = 0.001, 0.999
N_LEGS = 6
GAMES_PER_TICKET = 3
K_TICKETS = 3
MIN_GAMES = 9
EV_TOL = 0.10
N_SAMPLE = 400
B_BOOT = 5000
SEED = 145
REL_GAIN_BAR = 0.20
LEAGUES = {"nba", "nhl"}


def _f(x):
    try:
        if x is None:
            return None
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except (TypeError, ValueError):
        return None


def _prod(xs):
    p = 1.0
    for x in xs:
        p *= x
    return p


def parse_game_from_ticker(ticker: str) -> str:
    # KXNBAREB-26NOV11BKNNOP-BKNEDEMIN8-1  -> 26NOV11BKNNOP
    parts = (ticker or "").split("-")
    if len(parts) >= 2:
        return parts[1]
    return ticker or "?"


def load_night(day_dir: Path):
    grades_files = sorted(
        p for p in day_dir.iterdir()
        if p.name.startswith("leg_grades") and p.name.endswith(".json.gz")
    )
    if not grades_files:
        return None, "no_leg_grades"
    # latest file if several
    gp = grades_files[-1]
    with gzip.open(gp, "rt") as f:
        grades = json.load(f)
    if isinstance(grades, dict):
        grades = grades.get("legs") or grades.get("rows") or grades.get("grades") or []
    cand_map = {}
    cp = day_dir / "candidates.json.gz"
    if cp.exists():
        with gzip.open(cp, "rt") as f:
            cand = json.load(f)
        rows = cand.get("candidates_included") or cand.get("candidates") or []
        for r in rows:
            cand_map[(r.get("ticker"), str(r.get("side") or "").lower())] = r
    return {"grades": grades, "cand": cand_map, "grades_file": gp.name}, None


def eligible_legs(bundle):
    """Deduped eligible legs with game keys."""
    by_key = {}
    for lg in bundle["grades"]:
        if str(lg.get("league") or "").lower() not in LEAGUES:
            continue
        if lg.get("grade") not in ("win", "loss"):
            continue
        ask = _f(lg.get("ask"))
        mp = _f(lg.get("model_p"))
        if ask is None or mp is None:
            continue
        if not (ASK_LO <= ask <= ASK_HI):
            continue
        if not (P_LO < mp < P_HI):
            continue
        ticker = lg.get("ticker")
        side = str(lg.get("side") or "").lower()
        cand = bundle["cand"].get((ticker, side)) or bundle["cand"].get((ticker, lg.get("side")))
        if cand and cand.get("event_id"):
            game = str(cand["event_id"])
            game_label = cand.get("game") or parse_game_from_ticker(ticker)
        else:
            game = parse_game_from_ticker(ticker)
            game_label = game
        rec = {
            "ticker": ticker,
            "side": side,
            "ask": ask,
            "model_p": mp,
            "grade": lg.get("grade"),
            "hit": lg.get("grade") == "win",
            "game": game,
            "game_label": game_label,
            "league": str(lg.get("league") or "").lower(),
        }
        k = (ticker, side)
        # last write wins if duplicates; both should agree
        by_key[k] = rec
    return list(by_key.values())


def top2_per_game(legs):
    by = defaultdict(list)
    for lg in legs:
        by[lg["game"]].append(lg)
    games = {}
    for g, xs in by.items():
        xs = sorted(xs, key=lambda r: (-r["model_p"], r["ticker"] or ""))
        if len(xs) >= 2:
            top = xs[:2]
            games[g] = {
                "game": g,
                "game_label": top[0]["game_label"],
                "legs": top,
                "eq_num": _prod(r["model_p"] for r in top),  # partial
                "eq_den": _prod(r["ask"] for r in top),
            }
    return games


def ticket_from_games(games_map, triple):
    legs = []
    for g in triple:
        legs.extend(games_map[g]["legs"])
    assert len(legs) == N_LEGS
    ev = _prod(r["model_p"] for r in legs) / _prod(r["ask"] for r in legs)
    hit = all(r["hit"] for r in legs)
    return {
        "games": list(triple),
        "game_labels": [games_map[g]["game_label"] for g in triple],
        "tickers": [r["ticker"] for r in legs],
        "eq_EV": ev,
        "hit": hit,
        "n_legs_hit": sum(1 for r in legs if r["hit"]),
    }


def mean_ev(tickets):
    return sum(t["eq_EV"] for t in tickets) / len(tickets)


def any_hit(tickets):
    return any(t["hit"] for t in tickets)


def overlap_sets(game_ids):
    """All (core of 2, three thirds) combinations."""
    g = list(game_ids)
    out = []
    for core in combinations(g, 2):
        rest = [x for x in g if x not in core]
        for thirds in combinations(rest, 3):
            out.append((tuple(sorted(core)), tuple(sorted(thirds))))
    return out


def triple_partitions(games9):
    g = list(games9)
    out = []
    for a in combinations(g, 3):
        rem1 = [x for x in g if x not in a]
        for b in combinations(rem1, 3):
            c = tuple(x for x in rem1 if x not in b)
            ta, tb, tc = tuple(sorted(a)), tuple(sorted(b)), tuple(sorted(c))
            if ta <= tb <= tc:
                out.append((ta, tb, tc))
    return out


def choose_overlap(games_map, game_ids):
    records = []
    for core, thirds in overlap_sets(game_ids):
        triples = (
            tuple(sorted(core + (thirds[0],))),
            tuple(sorted(core + (thirds[1],))),
            tuple(sorted(core + (thirds[2],))),
        )
        tickets = [ticket_from_games(games_map, tr) for tr in triples]
        e = mean_ev(tickets)
        records.append((e, core, thirds, triples, tickets))
    if not records:
        return None
    evs = sorted(r[0] for r in records)
    median = evs[len(evs) // 2]
    # closest to median; tie = lexicographic core, thirds
    records.sort(key=lambda r: (abs(r[0] - median), r[1], r[2]))
    e, core, thirds, triples, tickets = records[0]
    return {
        "mean_eq_EV": e,
        "median_target": median,
        "n_candidates": len(records),
        "core": list(core),
        "thirds": list(thirds),
        "tickets": tickets,
        "any_hit": any_hit(tickets),
    }


def choose_disjoint(games_map, game_ids, target_ev, rng):
    g = list(game_ids)
    samples = []
    # unique 9-sets; if C(n,9) is small, enumerate
    n = len(g)
    all9 = list(combinations(g, 9))
    if len(all9) <= N_SAMPLE:
        chosen9 = all9
    else:
        chosen9 = [tuple(sorted(rng.sample(g, 9))) for _ in range(N_SAMPLE)]
        # de-dup
        chosen9 = list(dict.fromkeys(chosen9))
    best = None
    n_part = 0
    for s9 in chosen9:
        for part in triple_partitions(s9):
            n_part += 1
            tickets = [ticket_from_games(games_map, tr) for tr in part]
            e = mean_ev(tickets)
            key = (abs(e - target_ev), part)
            if best is None or key < (abs(best["mean_eq_EV"] - target_ev), tuple(best["triples"])):
                best = {
                    "mean_eq_EV": e,
                    "triples": part,
                    "tickets": tickets,
                    "any_hit": any_hit(tickets),
                    "games9": list(s9),
                }
    if best is None:
        return None
    best["n_9sets"] = len(chosen9)
    best["n_partitions_scored"] = n_part
    return best


def bootstrap(flags_olap, flags_disj, rng, B=B_BOOT):
    n = len(flags_olap)
    dps = []
    rels = []
    for _ in range(B):
        idx = [rng.randrange(n) for _ in range(n)]
        po = sum(flags_olap[i] for i in idx) / n
        pd = sum(flags_disj[i] for i in idx) / n
        dps.append(pd - po)
        if po > 0:
            rels.append((pd - po) / po)
    dps.sort()
    rels.sort()

    def ci(xs):
        if not xs:
            return None, None
        lo = xs[int(0.025 * (len(xs) - 1))]
        hi = xs[int(0.975 * (len(xs) - 1))]
        return lo, hi

    dp_lo, dp_hi = ci(dps)
    rg_lo, rg_hi = ci(rels)
    return {
        "B": B,
        "delta_p_ci95": [dp_lo, dp_hi],
        "relative_gain_ci95": [rg_lo, rg_hi] if rg_lo is not None else None,
        "n_rel_defined": len(rels),
        "delta_p_ci_excludes_0": bool(dp_lo is not None and (dp_lo > 0 or dp_hi < 0)),
        "relative_gain_ci_excludes_0": bool(rg_lo is not None and (rg_lo > 0 or rg_hi < 0)),
    }


def idea56(nights, games):
    ds = sorted(nights)
    return {
        "date_min": str(ds[0]) if ds else None,
        "date_max": str(ds[-1]) if ds else None,
        "n_days": len(ds),
        "n_games": len(games),
        "too_short": len(ds) < 14,
        "nights": [str(d) for d in ds],
    }


def dec01_descriptive():
    """Report overlap / outcomes of the six Dec 1 placed tickets. Not used to pick."""
    orders, settles = [], []
    with JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            (settles if r.get("event") == "settlement" else orders).append(r)
    by_ref = {s.get("ref_id"): s for s in settles if s.get("ref_id")}
    # Dec 1 tickets by known ids/tags
    want = {
        "dec01_forced_T1a_01a233fc": "T1a",
        "dec01_forced_T2a_01a233fb": "T2a",
        "dec01_forced_T3a_01a233fc": "T3a",
        "dec01_hp_50x": "H50",
        "dec01_hp_100x": "H100",
        "dec01_hp_250x": "H250b",
        "H50": "H50",
        "H100": "H100",
        "H250b": "H250b",
        "T1a": "T1a",
        "T2a": "T2a",
        "T3a": "T3a",
    }
    rec_names = {
        "T1a": "dec01_forced_T1a_receipt.json",
        "T2a": "dec01_forced_T2a_receipt.json",
        "T3a": "dec01_forced_T3a_receipt.json",
        "H50": "dec01_hp_50x_receipt.json",
        "H100": "dec01_hp_100x_receipt.json",
        "H250b": "dec01_hp_250x_receipt.json",
    }
    rows = []
    for o in orders:
        lab = (
            want.get(o.get("id") or "")
            or want.get(o.get("tag") or "")
            or want.get(o.get("ticket") or "")
        )
        if not lab:
            continue
        rec = {}
        rp = BETS / rec_names[lab]
        if rp.exists():
            rec = json.load(rp.open())
        games = rec.get("games") or o.get("games") or []
        if isinstance(games, list) and games and isinstance(games[0], dict):
            games = [g.get("game") for g in games]
        if not games:
            games = sorted({lg.get("game") for lg in (rec.get("legs") or o.get("legs") or []) if isinstance(lg, dict) and lg.get("game")})
        ev = rec.get("cal_EV_filled") or o.get("cal_EV_filled")
        st = by_ref.get(o.get("id") or "") or by_ref.get(o.get("tag") or "")
        rows.append({
            "label": lab,
            "id": o.get("id"),
            "tag": o.get("tag"),
            "games": list(games),
            "cal_EV_filled": ev,
            "settled": bool(st),
            "won": None if not st else st.get("won") is True,
            "result": None if not st else st.get("result"),
            "pnl": None if not st else st.get("pnl"),
        })
    # pairwise shared games
    pairs = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            a, b = set(rows[i]["games"] or []), set(rows[j]["games"] or [])
            sh = sorted(a & b)
            pairs.append({
                "a": rows[i]["label"], "b": rows[j]["label"],
                "n_shared": len(sh), "shared": sh,
            })
    settled = [r for r in rows if r["settled"]]
    p_atleast = None
    if settled:
        p_atleast = float(any(r["won"] for r in settled))
    # which tickets share the two famous games
    from collections import Counter
    cnt = Counter()
    for r in rows:
        for g in r["games"] or []:
            cnt[g] += 1
    return {
        "tickets": rows,
        "pairwise_shared_games": pairs,
        "game_ticket_counts": dict(cnt),
        "n_settled": len(settled),
        "n_open": len(rows) - len(settled),
        "P_at_least_one_hit_among_settled": p_atleast,
        "note": (
            "Descriptive only; not a controlled equal-EV overlapping vs disjoint "
            "construction. Open tickets are excluded from the settled P(>=1) figure."
        ),
    }


def main():
    rng = random.Random(SEED)
    night_rows = []
    skipped = []
    all_confirm_games = set()
    usable_games = set()
    usable_nights = []

    day_names = sorted(p.name for p in DAYS.iterdir() if p.is_dir() and p.name[:4] == "2026")
    for name in day_names:
        d = date.fromisoformat(name)
        if d < CONFIRM_LO:
            continue
        bundle, err = load_night(DAYS / name)
        in_confirm = CONFIRM_LO <= d <= CONFIRM_HI
        if err:
            skipped.append({"night": name, "reason": err, "in_confirm": in_confirm})
            continue
        legs = eligible_legs(bundle)
        gmap = top2_per_game(legs)
        games = sorted(gmap)
        for g in games:
            if in_confirm:
                all_confirm_games.add(g)
        if len(games) < MIN_GAMES:
            skipped.append({
                "night": name, "reason": f"only_{len(games)}_eligible_games",
                "n_elig_legs": len(legs), "n_games": len(games),
                "in_confirm": in_confirm,
            })
            continue
        if not in_confirm:
            # Nov 28+ : do not use for set selection / verdict. Record availability only.
            skipped.append({
                "night": name, "reason": "held_out_of_rule_selection",
                "n_elig_legs": len(legs), "n_games": len(games),
                "in_confirm": False,
            })
            continue
        olap = choose_overlap(gmap, games)
        if olap is None:
            skipped.append({"night": name, "reason": "no_overlap_set", "in_confirm": True})
            continue
        disj = choose_disjoint(gmap, games, olap["mean_eq_EV"], rng)
        if disj is None:
            skipped.append({"night": name, "reason": "no_disjoint_set", "in_confirm": True})
            continue
        mean_both = 0.5 * (olap["mean_eq_EV"] + disj["mean_eq_EV"])
        rel_gap = abs(disj["mean_eq_EV"] - olap["mean_eq_EV"]) / mean_both if mean_both else 999
        if rel_gap > EV_TOL:
            skipped.append({
                "night": name, "reason": "ev_unmatched",
                "rel_gap": rel_gap,
                "E_olap": olap["mean_eq_EV"], "E_disj": disj["mean_eq_EV"],
                "in_confirm": True,
            })
            continue
        usable_nights.append(d)
        for t in olap["tickets"] + disj["tickets"]:
            usable_games.update(t["games"])
        night_rows.append({
            "night": name,
            "n_elig_legs": len(legs),
            "n_elig_games": len(games),
            "E_olap": olap["mean_eq_EV"],
            "E_disj": disj["mean_eq_EV"],
            "rel_ev_gap": rel_gap,
            "olap_any_hit": olap["any_hit"],
            "disj_any_hit": disj["any_hit"],
            "olap_n_tickets_hit": sum(1 for t in olap["tickets"] if t["hit"]),
            "disj_n_tickets_hit": sum(1 for t in disj["tickets"] if t["hit"]),
            "olap_core_labels": [gmap[g]["game_label"] for g in olap["core"]],
            "olap_tickets": [
                {"games": t["game_labels"], "eq_EV": t["eq_EV"], "hit": t["hit"], "n_legs_hit": t["n_legs_hit"]}
                for t in olap["tickets"]
            ],
            "disj_tickets": [
                {"games": t["game_labels"], "eq_EV": t["eq_EV"], "hit": t["hit"], "n_legs_hit": t["n_legs_hit"]}
                for t in disj["tickets"]
            ],
        })

    flags_o = [1 if r["olap_any_hit"] else 0 for r in night_rows]
    flags_d = [1 if r["disj_any_hit"] else 0 for r in night_rows]
    n = len(night_rows)
    p_o = (sum(flags_o) / n) if n else None
    p_d = (sum(flags_d) / n) if n else None
    delta = (p_d - p_o) if n else None
    rel = ((p_d - p_o) / p_o) if (n and p_o) else None

    boot = None
    if n:
        boot = bootstrap(flags_o, flags_d, random.Random(SEED))

    i56 = idea56(usable_nights, usable_games)
    i56_pool = idea56(
        [date.fromisoformat(nm) for nm in day_names
         if CONFIRM_LO <= date.fromisoformat(nm) <= CONFIRM_HI],
        all_confirm_games,
    )
    i56_pool["note"] = "all confirm nights with a day dir, games=eligible games even if night was skipped"

    adopt = False
    if not n:
        verdict, conf, why = "INCONCLUSIVE", "high", "No nights produced a matched overlapping vs disjoint 3-ticket pair."
    elif i56["too_short"]:
        verdict, conf, why = "INCONCLUSIVE", "high", (
            f"IDEA-56 TOO SHORT: n_days={i56['n_days']} < 14 on the matched confirmation nights. Cannot adopt."
        )
    else:
        dp_ex = boot and boot["delta_p_ci_excludes_0"]
        rg_ex = boot and boot["relative_gain_ci_excludes_0"]
        dp_lo, dp_hi = (boot["delta_p_ci95"] if boot else [None, None])
        rg_lo, rg_hi = (boot["relative_gain_ci95"] or [None, None]) if boot else [None, None]
        if rel is not None and rel >= REL_GAIN_BAR and dp_ex and rg_ex and dp_lo > 0 and rg_lo > 0:
            verdict, conf, why = "ALIVE", "medium", (
                f"Relative gain {rel:.4f} >= 0.20 and night-clustered CIs exclude 0. "
                "Adopt max-1-shared-game."
            )
            adopt = True
        elif rel is not None and boot and ((dp_hi is not None and dp_hi < 0) or (rg_hi is not None and rg_hi < 0)):
            verdict, conf, why = "DEAD", "medium", (
                f"Disjoint is not better (relative gain {rel:.4f}; CI is entirely on the negative side). Do not adopt."
            )
        elif rel is not None and boot and dp_ex and rg_ex and rel < REL_GAIN_BAR and dp_lo > 0:
            verdict, conf, why = "DEAD", "medium", (
                f"Disjoint is better but relative gain {rel:.4f} is below the 0.20 bar "
                f"(CI {rg_lo:.4f} to {rg_hi:.4f}). Do not adopt max-1-shared-game."
            )
        elif rel is not None and boot and dp_ex and (rg_hi is not None and rg_hi < REL_GAIN_BAR) and dp_lo > 0:
            verdict, conf, why = "DEAD", "medium", (
                f"Relative-gain CI is entirely below 0.20 (point {rel:.4f}, CI {rg_lo:.4f} to {rg_hi:.4f}). Do not adopt."
            )
        else:
            verdict, conf, why = "INCONCLUSIVE", "medium", (
                f"Relative gain point={rel}; ΔP CI={boot['delta_p_ci95'] if boot else None}; "
                f"rel CI={boot['relative_gain_ci95'] if boot else None}. "
                "CI includes 0 or the 20% bar is not cleared with a CI that excludes 0. Do not adopt."
            )

    dec01 = dec01_descriptive()

    payload = {
        "exp": 108,
        "idea": "IDEA-145",
        "title": "overlapping vs game-disjoint 3-ticket sets at equal eq_EV, P(at least one hits)",
        "prereg": "exploratory/unregistered (8 preregs remain open; no new prereg opened)",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "equalization_field": "eq_EV = prod(model_p)/prod(ask)  (cal_p is not on paper-trial graded legs)",
        "rule": {
            "shape": "6-leg, 2 legs/game, 3 games/ticket, K=3 tickets",
            "overlap": "core of 2 games + 3 unique thirds (every pair shares exactly 2 games)",
            "disjoint": "9 distinct games, 3 triples",
            "ev_tol": EV_TOL,
            "ask_band": [ASK_LO, ASK_HI],
            "model_p_band": [P_LO, P_HI],
            "leagues": sorted(LEAGUES),
            "adopt_if": "relative gain >= 0.20 and night-clustered CI excludes 0, n_days>=14",
            "confirm_window": "2026-11-06..2026-11-27",
            "seed": SEED,
            "bootstrap_B": B_BOOT,
            "n_9set_samples": N_SAMPLE,
        },
        "idea56_matched_confirm": i56,
        "idea56_confirm_eligible_pool": i56_pool,
        "n_matched_nights": n,
        "P_overlap": p_o,
        "P_disjoint": p_d,
        "delta_P": delta,
        "relative_gain": rel,
        "bootstrap": boot,
        "adopt_max_1_shared_game": adopt,
        "verdict": verdict,
        "confidence": conf,
        "verdict_reason": why,
        "nights": night_rows,
        "skipped": skipped,
        "dec01_descriptive": dec01,
    }
    OUT.write_text(json.dumps(payload, indent=2, default=str) + "\n")

    print("=" * 72)
    print("EXP 108  IDEA-145  overlapping vs game-disjoint 3-ticket sets")
    print("=" * 72)
    print("IDEA-56 matched confirm:", json.dumps(i56))
    print("IDEA-56 confirm eligible pool:", json.dumps({k: i56_pool[k] for k in ("date_min", "date_max", "n_days", "n_games", "too_short")}))
    print(f"matched nights={n}  P_overlap={p_o}  P_disjoint={p_d}  delta={delta}  rel_gain={rel}")
    print("bootstrap:", json.dumps(boot))
    print(f"VERDICT {verdict}  confidence={conf}  adopt_max_1_shared_game={adopt}")
    print(why)
    print("skipped:", json.dumps(skipped))
    print("Dec 1 descriptive:", json.dumps(dec01, default=str)[:2000])
    print("wrote", OUT)


if __name__ == "__main__":
    main()
