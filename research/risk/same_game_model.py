#!/usr/bin/env python3
"""Same-game miss clustering record + overdispersion model.

Read-only. Does not call the Kalshi API or refetch candle asks.
Default legs cache: Market Scout sweep2 export used by Blindspots.

Usage:
  python3 same_game_model.py            # record + model, write JSON
  python3 same_game_model.py --record   # record only (for pull_live.py)
"""
from __future__ import annotations

import argparse
import json
import math
import os
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from scipy.special import ndtri

PT = ZoneInfo("America/Los_Angeles")
ROOT = Path("/workspace/master-betting/research/risk")
DEFAULT_LEGS = Path("/workspace/scratch/blindspots_2026-12-01/p3/sweep2_legs.json")
A14_PATH = Path("/workspace/master-betting/data/real_bets/kalshi_nov30_safe90stack_14leg_2AGXALVUO.json")
B44_PATH = Path("/workspace/master-betting/data/real_bets/kalshi_nov30_big44_44leg_5BYATTPC2.json")
Q5_PATH = Path("/workspace/master-betting/data/real_bets/blaine_nov30_nfl_spreads_12leg_Q5COT2EIU_20261130_legs.json")

SEED = 20261201


def sport_of(event: str) -> str:
    s = (event or "").split("-")[0]
    body = s[2:] if s.startswith("KX") else s
    rules = [
        ("NCAAF", "NCAAF"),
        ("NCAAMB", "NCAAB"),
        ("NCAAWB", "NCAABW"),
        ("NCAAB", "NCAAB"),
        ("WNBA", "WNBA"),
        ("NBA", "NBA"),
        ("NFL", "NFL"),
        ("NHL", "NHL"),
        ("MLB", "MLB"),
        ("WCGAME", "WC"),
        ("WCFUT", "WC"),
        ("WC", "WC"),
    ]
    for key, sp in rules:
        if body.startswith(key):
            return sp
    return "OTHER:" + s


def game_key(event: str, mode: str = "true") -> tuple | str:
    parts = (event or "").split("-")
    seg = parts[1] if len(parts) >= 2 else (event or "")
    if mode == "true":
        return (sport_of(event), seg)
    return event  # event_ticker (series), the sweep-2 bug


def additive_mean_shift(qs, target):
    qs = np.asarray(qs, dtype=float)
    if qs.size == 0:
        return qs
    delta = target - float(qs.mean())
    return np.clip(qs + delta, 1e-9, 1 - 1e-9)


def d_stat(misses, qs):
    """Pooled D = sum (M-E)^2 / sum V, with independence V = sum q(1-q)."""
    num = den = 0.0
    for m, q in zip(misses, qs):
        q = np.asarray(q, dtype=float)
        e = float(q.sum())
        v = float((q * (1 - q)).sum())
        if v <= 0:
            continue
        num += (float(m) - e) ** 2
        den += v
    return (num / den) if den > 0 else float("nan")


def load_tickets(path: Path):
    return json.loads(path.read_text())


def unique_game_legs(tickets, mode="true"):
    """Unique (leg, side) per true game, requiring ask + graded result."""
    games = defaultdict(dict)  # game -> {(leg,side): (hit, ask, event)}
    for t in tickets:
        for L in t.get("legs") or []:
            event = L.get("event") or ""
            side = L.get("side")
            result = L.get("result")
            ask = L.get("ask")
            if result not in ("yes", "no") or side not in ("yes", "no") or ask is None:
                continue
            try:
                ask = float(ask)
            except (TypeError, ValueError):
                continue
            if not (0 < ask < 1):
                continue
            key = (L.get("leg"), side)
            g = game_key(event, mode)
            games[g][key] = (int(result == side), ask, event)
    return games


def build_d_dataset(tickets, mode="true"):
    games = unique_game_legs(tickets, mode)
    multi = {g: v for g, v in games.items() if len(v) >= 2}
    recs = []
    for g, legs in multi.items():
        hits = np.array([x[0] for x in legs.values()], dtype=float)
        asks = np.array([x[1] for x in legs.values()], dtype=float)
        recs.append(dict(game=g, n=len(legs), hits=hits, asks=asks, miss=1 - hits, q_raw=1 - asks))
    return recs


def observed_d(recs, shift=True):
    all_miss = np.concatenate([r["miss"] for r in recs])
    all_q = np.concatenate([r["q_raw"] for r in recs])
    target = float(all_miss.mean())
    # One global additive shift, then clip — not a per-game retarget.
    delta = target - float(all_q.mean())
    qs = []
    misses = []
    for r in recs:
        if shift:
            q = np.clip(np.asarray(r["q_raw"], dtype=float) + delta, 1e-9, 1 - 1e-9)
        else:
            q = np.clip(np.asarray(r["q_raw"], dtype=float), 1e-9, 1 - 1e-9)
        qs.append(q)
        misses.append(float(r["miss"].sum()))
    return d_stat(misses, qs), target, qs, misses


def sim_d_mean(qs_list, rho, nsim, rng):
    """Mean D under equicorrelated Gaussian copula, qs already shifted."""
    srho = math.sqrt(max(rho, 0.0))
    s1 = math.sqrt(max(1.0 - rho, 0.0))
    nums = np.zeros(nsim)
    dens = 0.0
    for q in qs_list:
        q = np.asarray(q, dtype=float)
        e = float(q.sum())
        v = float((q * (1.0 - q)).sum())
        if v <= 0:
            continue
        dens += v
        thr = ndtri(np.clip(q, 1e-12, 1 - 1e-12))
        F = rng.standard_normal(nsim)[:, None]
        E = rng.standard_normal((nsim, q.size))
        Z = srho * F + s1 * E
        M = (Z < thr).sum(axis=1)
        nums += (M - e) ** 2
    ds = nums / dens
    return float(ds.mean()), float(np.quantile(ds, 0.025)), float(np.quantile(ds, 0.975))


def inv_phi(p):
    return float(ndtri(min(max(p, 1e-12), 1 - 1e-12)))


def fit_rho(qs_list, target_d, rng, grid=None, nsim=400):
    if grid is None:
        grid = np.round(np.linspace(0.0, 0.40, 21), 4)
    rows = []
    best = None
    for rho in grid:
        mean_d, lo, hi = sim_d_mean(qs_list, float(rho), nsim, rng)
        err = abs(mean_d - target_d)
        rows.append(dict(rho=float(rho), mean_d=mean_d, d_025=lo, d_975=hi, err=err))
        if best is None or err < best[0]:
            best = (err, float(rho), mean_d)
    # refine around best
    lo_r = max(0.0, best[1] - 0.03)
    hi_r = min(0.6, best[1] + 0.03)
    for rho in np.round(np.linspace(lo_r, hi_r, 13), 4):
        if any(abs(r["rho"] - rho) < 1e-9 for r in rows):
            continue
        mean_d, lo, hi = sim_d_mean(qs_list, float(rho), nsim, rng)
        err = abs(mean_d - target_d)
        rows.append(dict(rho=float(rho), mean_d=mean_d, d_025=lo, d_975=hi, err=err))
        if err < best[0]:
            best = (err, float(rho), mean_d)
    rows.sort(key=lambda r: r["rho"])
    return best[1], best[2], rows


def ticket_record(tickets, mode="true"):
    fully = []
    winners = []
    for t in tickets:
        legs = t.get("legs") or []
        recs = []
        ok = True
        for L in legs:
            event = L.get("event") or ""
            side, result, ask = L.get("side"), L.get("result"), L.get("ask")
            if result not in ("yes", "no") or side not in ("yes", "no") or ask is None:
                ok = False
                break
            recs.append(dict(leg=L.get("leg"), event=event, side=side, ask=float(ask),
                             hit=int(result == side), game=game_key(event, mode)))
        if not ok or not recs:
            continue
        prod = 1.0
        for r in recs:
            prod *= r["ask"]
        by_g = defaultdict(list)
        for r in recs:
            by_g[r["game"]].append(r)
        has_sg = any(len(v) >= 2 for v in by_g.values())
        won = t.get("combo_result") == "yes"
        row = dict(combo=t.get("combo"), won=won, prod=prod, has_sg=has_sg, n=len(recs),
                   n_games=len(by_g), max_sg=max(len(v) for v in by_g.values()))
        fully.append(row)
        if won:
            winners.append(dict(combo=t.get("combo"), has_sg=has_sg, n=len(recs), prod=prod,
                                games={str(g): len(v) for g, v in by_g.items()}))
    n = len(fully)
    wins = sum(x["won"] for x in fully)
    exp = sum(x["prod"] for x in fully)
    sg = [x for x in fully if x["has_sg"]]
    nosg = [x for x in fully if not x["has_sg"]]
    return dict(
        mode=mode,
        n_fully_graded_priced=n,
        wins=wins,
        expected_product_of_asks=round(exp, 4),
        with_same_game_group=dict(
            n=len(sg),
            wins=sum(x["won"] for x in sg),
            expected=round(sum(x["prod"] for x in sg), 4),
        ),
        without_same_game_group=dict(
            n=len(nosg),
            wins=sum(x["won"] for x in nosg),
            expected=round(sum(x["prod"] for x in nosg), 4),
        ),
        winners=winners,
    )


def poisson_cdf(k, lam):
    # P(X <= k)
    s = 0.0
    term = math.exp(-lam)
    s += term
    for i in range(1, k + 1):
        term *= lam / i
        s += term
    return s


def simulate_tickets(ticket_legs, rho, nsim, rng, payouts, stakes):
    """ticket_legs: dict name -> list of (game, ask, unique_leg_id)
    Shared unique_leg_id shares the same miss draw.
    Returns dict of stats + pnl array.
    """
    # Build unique legs and per-game groups
    uid_to = {}
    for name, legs in ticket_legs.items():
        for game, ask, uid in legs:
            uid_to[uid] = (game, float(ask))
    # group uids by game
    by_game = defaultdict(list)
    for uid, (game, ask) in uid_to.items():
        by_game[game].append((uid, ask))
    names = list(ticket_legs.keys())
    # map ticket -> list of uids
    t_uids = {n: [u for _, _, u in ticket_legs[n]] for n in names}
    t_games = {n: defaultdict(list) for n in names}
    for n in names:
        for game, ask, uid in ticket_legs[n]:
            t_games[n][game].append(uid)

    srho = math.sqrt(max(rho, 0.0))
    s1 = math.sqrt(max(1.0 - rho, 0.0))

    pnl = np.zeros(nsim)
    both_lose = 0
    n_win = {n: 0 for n in names}
    # game kills >=2 tickets
    co_kill = 0
    # per-game kill-both (for games present)
    games = list(by_game)
    per_game_both = {g: 0 for g in games}
    # number of tickets killed by at least one shared game event
    any_game_kills_k = {k: 0 for k in range(2, len(names) + 1)}

    # Precompute invPhi(q) per uid
    thr = {}
    for uid, (game, ask) in uid_to.items():
        q = min(max(1.0 - ask, 1e-12), 1 - 1e-12)
        thr[uid] = inv_phi(q)

    for s in range(nsim):
        missed = {}
        for g, items in by_game.items():
            F = rng.standard_normal()
            for uid, ask in items:
                z = srho * F + s1 * rng.standard_normal()
                missed[uid] = z < thr[uid]
        wins = {}
        for n in names:
            wins[n] = not any(missed[u] for u in t_uids[n])
            if wins[n]:
                n_win[n] += 1
            pnl[s] += (payouts[n] - stakes[n]) if wins[n] else (-stakes[n])
        if not any(wins.values()):
            both_lose += 1
        # which tickets each game kills
        max_killed = 0
        for g in games:
            killed = []
            for n in names:
                uids_g = t_games[n].get(g) or []
                if uids_g and any(missed[u] for u in uids_g):
                    killed.append(n)
            k = len(killed)
            if k >= 2:
                per_game_both[g] += 1
            if k > max_killed:
                max_killed = k
        if max_killed >= 2:
            co_kill += 1
            for k in range(2, len(names) + 1):
                if max_killed >= k:
                    any_game_kills_k[k] += 1

    def pctile(arr, p):
        return float(np.quantile(arr, p, method="linear"))

    # discrete outcomes summary
    return dict(
        nsim=nsim,
        rho=rho,
        p_win={n: n_win[n] / nsim for n in names},
        p_all_lose=both_lose / nsim,
        p_some_game_kills_ge2=co_kill / nsim,
        p_some_game_kills_gek={str(k): any_game_kills_k[k] / nsim for k in any_game_kills_k},
        p_game_kills_ge2={str(g): per_game_both[g] / nsim for g in games},
        e_pnl=float(pnl.mean()),
        sd_pnl=float(pnl.std(ddof=1)),
        p01=pctile(pnl, 0.01),
        p05=pctile(pnl, 0.05),
        p10=pctile(pnl, 0.10),
        p50=pctile(pnl, 0.50),
        min_pnl=float(pnl.min()),
        max_pnl=float(pnl.max()),
        p_at_or_below_p05=float((pnl <= pctile(pnl, 0.05) + 1e-12).mean()),
        p_max_loss=float((pnl <= pnl.min() + 1e-12).mean()),
    )


def load_a14_b44():
    a14 = json.loads(A14_PATH.read_text())
    b44 = json.loads(B44_PATH.read_text())
    a_legs = []
    for L in a14["legs"]:
        a_legs.append((L["game"], float(L["live_ask"]), L["ticker"]))
    b_legs = []
    for L in b44["legs"]:
        b_legs.append((L["game"], float(L["live_ask"]), L["ticker"]))
    a_model = [(L["game"], float(L["model_p"]), L["ticker"]) for L in a14["legs"]]
    b_model = [(L["game"], float(L["model_p"]), L["ticker"]) for L in b44["legs"]]
    stakes = dict(A14=float(a14["stake_allin"]), BIG44=float(b44["stake_allin"]))
    payouts = dict(A14=float(a14["payout_if_win"]), BIG44=float(b44["payout_if_win"]))
    return dict(ask=dict(A14=a_legs, BIG44=b_legs),
                model=dict(A14=a_model, BIG44=b_model),
                stakes=stakes, payouts=payouts,
                a14_meta=dict(ask_joint=a14["ask_joint"], model_joint=a14["model_joint"],
                              stake=stakes["A14"], payout=payouts["A14"], n=14, games=a14["games"]),
                b44_meta=dict(ask_joint=b44["ask_joint"], model_joint=b44["model_joint"],
                              stake=stakes["BIG44"], payout=payouts["BIG44"], n=44, games=b44["games"]))


def clone_a14_disjoint(a14_legs, suffix="CLONE"):
    """Second ticket: same game/ask profile, brand-new leg ids (disjoint)."""
    return [(g, ask, f"{uid}::{suffix}") for g, ask, uid in a14_legs]


def high_p_same_game_singles(p=0.80, n=3, stake=1.0, game="GAME1"):
    """n singles on one game, each with hit prob p, $stake, even-money-ish payout 1/p * stake? 
    Use payout = stake / p so each is fair, or just payout=stake/p.
    Better: payout = $1 / (1) wait. Stake $1, if p=0.80 a typical short-odds ticket
    pays 1/0.80 = 1.25 (net +0.25). That's the ask-implied payout.
    """
    payout = stake / p
    tickets = {}
    legs = {}
    stakes = {}
    payouts = {}
    for i in range(n):
        name = f"S{i+1}"
        tickets[name] = [(game, p, f"{game}:{name}")]
        stakes[name] = stake
        payouts[name] = payout
    return tickets, stakes, payouts


def compute_record(tickets):
    recs_true = build_d_dataset(tickets, "true")
    d_obs, target, qs_list, misses = observed_d(recs_true, shift=True)
    n_games = len(recs_true)
    n_legs = int(sum(r["n"] for r in recs_true))
    n_multi_series = 0
    # series count: unique event prefix series vs game
    # already known 387; compute from tickets
    games_series = defaultdict(set)
    for t in tickets:
        for L in t.get("legs") or []:
            event = L.get("event") or ""
            side, result, ask = L.get("side"), L.get("result"), L.get("ask")
            if result not in ("yes", "no") or side not in ("yes", "no") or ask is None:
                continue
            g = game_key(event, "true")
            series = (event or "").split("-")[0]
            games_series[g].add(series)
    n_multi_series = sum(1 for g, s in games_series.items() if g in {(r["game"] if isinstance(r, dict) else None) for r in recs_true} and len(s) >= 2)
    # safer: only multi-leg games
    multi_keys = {r["game"] for r in recs_true}
    n_multi_series = sum(1 for g, s in games_series.items() if g in multi_keys and len(s) >= 2)

    by_sport = defaultdict(list)
    for r in recs_true:
        sp = r["game"][0] if isinstance(r["game"], tuple) else "UNK"
        by_sport[sp].append(r)

    sport_rows = {}
    for sp, rs in sorted(by_sport.items(), key=lambda kv: -sum(x["n"] for x in kv[1])):
        d_sp, _, _, _ = observed_d(rs, shift=True)
        sport_rows[sp] = dict(games=len(rs), legs=int(sum(x["n"] for x in rs)), D=round(d_sp, 3))

    ns = np.array([r["n"] for r in recs_true], dtype=float)
    mean_n = float(ns.mean())
    # moment: D ≈ 1 + ρ_bern * E[n-1]  (exchangeable, similar q)
    rho_bern = (d_obs - 1.0) / max(mean_n - 1.0, 1e-9)

    rec_true = ticket_record(tickets, "true")
    rec_event = ticket_record(tickets, "event")

    return dict(
        source=str(DEFAULT_LEGS),
        true_game_key="(sport, event_ticker.split('-')[1]) e.g. (NBA, 26NOV30LALHOU)",
        overdispersion=dict(
            n_multi_leg_games=n_games,
            n_unique_legs=n_legs,
            n_games_spanning_ge2_series=n_multi_series,
            D_additive_mean_shift=round(d_obs, 4),
            observed_miss_rate=round(target, 4),
            mean_legs_per_game=round(mean_n, 3),
            bernoulli_rho_moment=(d_obs - 1.0) / max(mean_n - 1.0, 1e-9),
            by_sport=sport_rows,
        ),
        ticket_record_true_game=rec_true,
        ticket_record_event_ticker_buggy=rec_event,
        note=(
            "The 0-of-51 / 2-of-67 split matches event_ticker grouping (the Market Scout "
            "sweep-2 bug), not the true game key. Under the true game key the two winners "
            "both had a same-game group (spread+total, and points+rebounds). Product of "
            "stored asks on the 118 tickets is 3.85, not 4.04; Blindspots' own 1.53+2.32 "
            "split also sums to 3.85."
        ),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--legs", default=str(DEFAULT_LEGS))
    args = ap.parse_args()
    now = datetime.now(PT).isoformat(timespec="seconds")
    legs_path = Path(args.legs)
    if not legs_path.is_file():
        out = dict(updated_at_pt=now, error=f"legs cache not found: {legs_path}",
                   hint="Pass --legs or place sweep2_legs.json; no candle refetch is done.")
        (ROOT / "same_game_record.json").write_text(json.dumps(out, indent=2) + "\n")
        print(json.dumps(out, indent=2))
        return

    tickets = load_tickets(legs_path)
    record = compute_record(tickets)
    record["updated_at_pt"] = now
    record["n_tickets_in_cache"] = len(tickets)
    (ROOT / "same_game_record.json").write_text(json.dumps(record, indent=2, default=str) + "\n")

    if args.record:
        print(json.dumps({
            "updated_at_pt": now,
            "D": record["overdispersion"]["D_additive_mean_shift"],
            "games": record["overdispersion"]["n_multi_leg_games"],
            "legs": record["overdispersion"]["n_unique_legs"],
            "true_game": record["ticket_record_true_game"],
            "event_ticker_buggy": record["ticket_record_event_ticker_buggy"],
        }, indent=2, default=str))
        return

    recs = build_d_dataset(tickets, "true")
    d_obs, target, qs_list, _ = observed_d(recs, shift=True)
    rng = np.random.default_rng(SEED)
    print(f"Fitting latent rho so sim D ~ {d_obs:.4f} ({len(qs_list)} games)...", flush=True)
    rho_hat, d_at, fit_rows = fit_rho(qs_list, d_obs, rng, nsim=500)
    print(f"  rho_hat={rho_hat}  mean_D={d_at:.4f}", flush=True)

    # Independent D check (rho=0) already in fit_rows
    mean_n = float(np.mean([r["n"] for r in recs]))
    rho_bern = (d_obs - 1.0) / (mean_n - 1.0)
    # beta-binomial: if p ~ Beta(a,b), then rho = 1/(a+b+1)
    # For mean mu, a = mu * (1/rho - 1), b = (1-mu)*(1/rho-1)
    mu = target  # miss rate
    # Bernoulli intra-class correlation in beta-binomial is 1/(α+β+1)
    # so α+β = 1/rho_bern - 1
    if 0 < rho_bern < 1:
        ab = 1.0 / rho_bern - 1.0
        alpha = mu * ab
        beta = (1 - mu) * ab
    else:
        ab = alpha = beta = float("nan")

    book = load_a14_b44()
    nsim = 80000
    rng2 = np.random.default_rng(SEED + 1)

    scenarios = {}

    # 1. Actual Nov 30 A14+BIG44, live asks
    print("Sim A14+BIG44 ask...", flush=True)
    scenarios["nov30_A14_BIG44_live_ask"] = {
        "independence": simulate_tickets(book["ask"], 0.0, nsim, rng2, book["payouts"], book["stakes"]),
        "copula": simulate_tickets(book["ask"], rho_hat, nsim, np.random.default_rng(SEED + 2),
                                   book["payouts"], book["stakes"]),
        "stakes": book["stakes"],
        "payouts": book["payouts"],
        "meta": dict(nested=True, shared_legs=14, shared_games=["LALHOU", "OKCBKN", "WASCHA"],
                     a14=book["a14_meta"], big44=book["b44_meta"],
                     note="BIG44 contains all 14 A14 tickers. P(both die)=P(A14 dies). 5th percentile is max loss under both models."),
    }

    # 2. Same with model_p
    print("Sim A14+BIG44 model_p...", flush=True)
    scenarios["nov30_A14_BIG44_model_p"] = {
        "independence": simulate_tickets(book["model"], 0.0, nsim, np.random.default_rng(SEED + 3),
                                         book["payouts"], book["stakes"]),
        "copula": simulate_tickets(book["model"], rho_hat, nsim, np.random.default_rng(SEED + 4),
                                   book["payouts"], book["stakes"]),
        "stakes": book["stakes"],
        "payouts": book["payouts"],
    }

    # 3. Two disjoint A14-clone stacks on the same 3 games (typical overlap, not nested)
    print("Sim two A14 clones...", flush=True)
    a_legs = book["ask"]["A14"]
    two = dict(A14=a_legs, A14b=clone_a14_disjoint(a_legs))
    stake = book["stakes"]["A14"]
    pay = book["payouts"]["A14"]
    stakes2 = dict(A14=stake, A14b=stake)
    pays2 = dict(A14=pay, A14b=pay)
    scenarios["two_disjoint_A14_clones_same_3_games"] = {
        "independence": simulate_tickets(two, 0.0, nsim, np.random.default_rng(SEED + 5), pays2, stakes2),
        "copula": simulate_tickets(two, rho_hat, nsim, np.random.default_rng(SEED + 6), pays2, stakes2),
        "stakes": stakes2,
        "payouts": pays2,
        "note": "Counterfactual: two $2.50 14-leg safe stacks with the same ask profile, disjoint legs, same 3 NBA games. Not nested.",
    }

    # 4. Three 80% singles, $1 each, same game (where 5th percentile can move)
    print("Sim three 80% same-game singles...", flush=True)
    t80, s80, p80 = high_p_same_game_singles(0.80, 3, 1.0, "GAME1")
    scenarios["three_80pct_singles_same_game"] = {
        "independence": simulate_tickets(t80, 0.0, nsim, np.random.default_rng(SEED + 7), p80, s80),
        "copula": simulate_tickets(t80, rho_hat, nsim, np.random.default_rng(SEED + 8), p80, s80),
        "stakes": s80,
        "payouts": p80,
        "note": "Illustration where the 5th-percentile day P&L can move: three $1 tickets, each p=0.80, all on one game, payout=$1.25 (ask-implied).",
    }

    # 5. Q5: one ticket, 12 games, 1 leg each. Clustering across tickets is impossible.
    q5 = json.loads(Q5_PATH.read_text())
    q5_games = sorted({L.get("event_ticker") for L in q5})
    scenarios["open_Q5COT2EIU"] = dict(
        n_open_tickets=1,
        n_legs=len(q5),
        n_distinct_games=len(q5_games),
        games=q5_games,
        p_some_game_kills_ge2_tickets=0.0,
        note="Only one ticket is open (Blaine's 12-leg NFL Q5). One leg per game, so per-game n=1 overdispersion does not apply inside the ticket. P(two tickets die on the same game)=0 until another ticket is placed on one of these games.",
    )

    # beta-binomial description numbers for a typical n=8 game at mean miss rate
    model_out = dict(
        updated_at_pt=now,
        seed=SEED,
        nsim=nsim,
        observed_D=round(d_obs, 4),
        miss_rate=round(target, 4),
        mean_n=round(mean_n, 3),
        fitted_gaussian_copula_latent_rho=rho_hat,
        fitted_copula_mean_D=round(d_at, 4),
        bernoulli_intraclass_rho=round(rho_bern, 4),
        beta_binomial=dict(
            interpretation="Exchangeable approximation: miss indicators in a game are Beta-Binomial, i.e. p~Beta(α,β) then Bernoullis. Intra-class correlation ρ=1/(α+β+1)=(D-1)/E[n-1].",
            rho=round(rho_bern, 4),
            alpha=None if math.isnan(alpha) else round(alpha, 4),
            beta=None if math.isnan(beta) else round(beta, 4),
            alpha_plus_beta=None if math.isnan(ab) else round(ab, 4),
            mean_miss=round(mu, 4),
        ),
        rho_fit_grid=fit_rows,
        caveat=(
            "A Gaussian copula (and a beta-binomial) with positive ρ fattens both the all-miss "
            "and the all-hit tails. In the sweep2 data, unique same-game all-hit rates are about "
            "in line with the product of asks (ratio ~0.99). The extra D comes from multi-miss "
            "blowups, not from extra clean sweeps. Using this copula is slightly generous to "
            "P(ticket hits) and is conservative for P(several disjoint groups miss together). "
            "Shared/nested legs (A14 subset of BIG44) already die together with no need for D."
        ),
        scenarios=scenarios,
    )
    (ROOT / "same_game_model_results.json").write_text(json.dumps(model_out, indent=2, default=str) + "\n")

    # compact print
    def brief(s):
        if "independence" not in s:
            return {k: s[k] for k in s if k in ("n_open_tickets", "n_distinct_games", "p_some_game_kills_ge2_tickets", "note")}
        out = {}
        for lab in ("independence", "copula"):
            r = s[lab]
            out[lab] = dict(p_all_lose=round(r["p_all_lose"], 4),
                            p_co_kill=round(r["p_some_game_kills_ge2"], 4),
                            p05=round(r["p05"], 4),
                            p_max_loss=round(r["p_max_loss"], 4),
                            e_pnl=round(r["e_pnl"], 4),
                            p_win={k: round(v, 4) for k, v in r["p_win"].items()},
                            p_game= {k: round(v, 4) for k, v in r["p_game_kills_ge2"].items()})
        return out

    print(json.dumps({
        "D": d_obs, "rho_latent": rho_hat, "rho_bern": rho_bern,
        "alpha": alpha, "beta": beta,
        "record_true": record["ticket_record_true_game"],
        "record_event": record["ticket_record_event_ticker_buggy"],
        "scenarios": {k: brief(v) for k, v in scenarios.items()},
    }, indent=2, default=str))


if __name__ == "__main__":
    main()
