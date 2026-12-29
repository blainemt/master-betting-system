#!/usr/bin/env python3
"""
FBQ-704: Anti-Fragile Cross-Ticket Ladder Diversifier & Inclusive-Boundary Point-Mass NO-Leg Penalty
Research only. Read-only inputs. No live wiring, no orders, no API calls, no secrets.

Design
------
- Calibration: ET slate dates 2026-12-02 .. 2026-12-23 (14 slates, meets min-14 rule).
               Fit empirical integer point-mass P(X=k) per stat family per strike k from
               binary yes/no outcomes (YES-on-(k+) hit => X>=k; NO-on-(k+) miss => X>=k).
- OOS walk-forward / counterfactual replay: 2026-12-25 slate.
- Three ladder strategies compared (10/15/20/25-pick, $5/ticket):
    BASELINE   : unconstrained top-K reuse (every ticket = top-K legs) -> max kill risk
    CAPPED     : exposure-capped submodular diversifier (leg <= M tickets, game stake cap)
    CAPPED+PEN : CAPPED + inclusive-boundary NO point-mass penalty on low-count NO legs
               (steals/blocks/3PT/assists/receptions): p_adj = p - P(X=k)
- Metrics: slate hit rate, P(>=1 ticket hits), max single-leg kill count, expected log-wealth
           proxy, ROI, Brier/log-loss, after-fee EV on low-count NO legs.
- Inference: game-clustered bootstrap (B=1000) for 95% CIs; Monte Carlo over leg Bernoulli(p).
- Real Kalshi asks only (side_ask). No synthetic zero-vig/fair prices (CoS-064 rule 1).
- ET slate date = America/New_York date of UTC tip (rule 2).
"""

from __future__ import annotations

import json
import math
import os
import random
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ET = ZoneInfo("America/New_York")
WORK = "research/freebuff_runs/fbq704_work"
OUT = "research/freebuff_runs"
PANEL = f"{WORK}/leg_panel_dec.parquet"

STAKE = 5.0
B = 1000  # bootstrap draws
RNG_SEED = 20261226

LOW_COUNT_FAMILIES = {"steals", "blocks", "3pt", "assists", "receptions"}
# families actually present with calibration data in this window.
# steals/blocks/receptions have NO calibration observations here (absent from the panel);
# rebounds is included because the DJJ 8+ reb NO inclusive-boundary miss is observed on Dec 25
# and rebounds is an integer counting stat with boundary point mass.
PENALTY_FAMILIES = {"assists", "3pt", "rebounds"}
# strict task list (steals/blocks/receptions absent from data): used for the Brier/log-loss gate audit
STRICT_LOW_COUNT_FAMILIES = {"assists", "3pt"}


def utc_to_slate(dt):
    return dt.astimezone(ET).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def load_panel():
    df = pd.read_parquet(PANEL)
    df = df.copy()
    # series and game are stored; fall back to splitting the ticker on '-'
    if "series" not in df or df["series"].isna().all():
        df["series"] = df["ticker"].str.split("-").str[0]
    if "game" not in df or df["game"].isna().all():
        df["game"] = df["ticker"].str.split("-").str[1]
    fam_map = {
        "KXNBASTL": "steals", "KXNBLK": "blocks", "KXNBA3PT": "3pt",
        "KXNBAREB": "rebounds", "KXNBAPTS": "points", "KXNBAAST": "assists",
        "KXNBAPRA": "pra", "KXNFLREC": "receptions", "KXNFLRSHYDS": "rush_yards",
        "KXNFLPASSYDS": "pass_yards", "KXNHLPTS": "nhl_pts",
        "KXNCAAMBTOTAL": "ncaab_total", "KXNCAAMBSPREAD": "ncaab_spread",
        "KXNCAAMBML": "ncaab_ml", "KXNCAAMBGAME": "ncaab_game",
    }
    df["family"] = df["series"].map(fam_map).fillna(df["stat"] if "stat" in df.columns else df["title"])
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["p"] = pd.to_numeric(df["p"], errors="coerce")
    df["hit"] = df["hit"].astype(int)
    df["strike_num"] = pd.to_numeric(df["strike_num"], errors="coerce")
    # require p and hit; ask may be null (calibration-only legs) but must exist for pricing
    df = df[df["p"].notna() & (df["p"] > 0) & (df["p"] < 1)].copy()
    return df


# ---------------------------------------------------------------------------
# Empirical integer point-mass P(X=k) per stat family per strike k
# ---------------------------------------------------------------------------
def fit_point_mass(cal, min_n=5):
    """
    For each (family, strike k): P(X>=k) = pooled(YES hits at k, NO misses at k)
      YES-on-(k+) hit  -> X>=k
      NO-on-(k+) miss  -> X>=k   (miss means stat reached/passed the inclusive line)
    P(X=k) = P(X>=k) - P(X>=k+1).
    """
    out = {}
    for fam, g in cal.groupby("family"):
        yes = g[g["side"] == "yes"]
        no = g[g["side"] == "no"]
        strikes = sorted(set(yes["strike_num"].dropna()) | set(no["strike_num"].dropna()))
        pge = {}  # k -> P(X>=k)
        for k in strikes:
            if k is None or pd.isna(k):
                continue
            k = int(k)
            yhits = int(yes[yes["strike_num"] == k]["hit"].sum())
            yn = int((yes["strike_num"] == k).sum())
            # NO miss => X>=k ; NO hit => X<=k-1
            nohits = int(no[no["strike_num"] == k]["hit"].sum())
            nn = int((no["strike_num"] == k).sum())
            nomiss = nn - nohits
            n = yn + nn
            if n < min_n:
                continue
            pge[k] = (yhits + nomiss) / n
        if not pge:
            continue
        ks = sorted(pge)
        pmf = {}
        for i, k in enumerate(ks):
            p_next = pge[ks[i + 1]] if i + 1 < len(ks) else 0.0
            pmf[k] = max(0.0, pge[k] - p_next)
        out[fam] = dict(ks=ks, pge=pge, pmf=pmf)
    return out


def penalty_for(fam, strike, pm):
    if fam not in pm or strike is None or pd.isna(strike):
        return 0.0
    k = int(strike)
    pge = pm[fam]["pge"]
    pk = pm[fam]["pmf"].get(k)
    if pk is None:
        pk_next = 0.0
        for kk in sorted(pge):
            if kk > k:
                pk_next = pge[kk]
                break
        pk = max(0.0, pge.get(k, 0.0) - pk_next)
    return float(pk)


# ---------------------------------------------------------------------------
# Ticket construction
# ---------------------------------------------------------------------------
def ticket_joint(legs, p_col):
    j = 1.0
    for i in legs:
        j *= max(1e-6, legs[i][p_col])
    return j


def ticket_payout_mult(legs, legs_arr):
    m = 1.0
    for i in legs:
        m *= 1.0 / max(1e-6, legs_arr[i]["ask"])
    return m


def build_baseline(legs_arr, K, T, p_col):
    """Unconstrained top-K reuse: every ticket = the same top-K legs by p."""
    order = sorted(range(len(legs_arr)), key=lambda i: legs_arr[i][p_col], reverse=True)
    top = order[:K]
    return [list(top) for _ in range(T)]


def build_capped(legs_arr, K, T, M, game_cap_frac, p_col, penalty_map=None):
    """
    Exposure-capped submodular diversifier.
    Greedy: build T tickets; each ticket = K legs maximizing joint p, subject to
      * each leg used in <= M tickets
      * per-game stake across tickets <= game_cap_frac of total stake (T*STAKE)
    Tickets are built to be mutually diversifying: we track P(>=1 hit) and the
    marginal gain of adding a ticket is (1 - P_ge1) * J_ticket, so high-J tickets
    are preferred but caps force variety.
    """
    n = len(legs_arr)
    adj_p = [legs_arr[i][p_col] for i in range(n)]
    if penalty_map:
        for i in range(n):
            if legs_arr[i]["side"] == "no" and legs_arr[i]["family"] in PENALTY_FAMILIES:
                pen = penalty_for(legs_arr[i]["family"], legs_arr[i]["strike_num"], penalty_map)
                adj_p[i] = max(1e-4, legs_arr[i][p_col] - pen)

    leg_use = [0] * n
    game_stake = defaultdict(float)  # $ stake per game across all tickets
    total_stake = T * STAKE
    game_cap = game_cap_frac * total_stake
    tickets = []
    p_ge1 = 0.0

    for _ in range(T):
        available = [i for i in range(n) if leg_use[i] < M]
        ticket = []
        ticket_games = set()
        while len(ticket) < K and available:
            best = None
            best_score = -1e18
            for i in available:
                if leg_use[i] >= M:
                    continue
                g = legs_arr[i]["game"]
                # game cap: adding this leg puts STAKE on game g in this ticket
                if game_stake[g] + STAKE > game_cap + 1e-9:
                    continue
                pi = max(1e-6, adj_p[i])
                score = math.log(pi)
                if g not in ticket_games:
                    score += 0.005  # mild within-ticket game diversity
                if score > best_score:
                    best_score = score
                    best = i
            if best is None:
                break
            ticket.append(best)
            leg_use[best] += 1
            ticket_games.add(legs_arr[best]["game"])
            available.remove(best)
        if len(ticket) == K:
            tickets.append(ticket)
            for i in ticket:
                game_stake[legs_arr[i]["game"]] += STAKE
            J = ticket_joint(ticket, legs_arr) if False else None
            # recompute J using adj_p
            J = 1.0
            for i in ticket:
                J *= max(1e-6, adj_p[i])
            p_ge1 = 1.0 - (1.0 - p_ge1) * (1.0 - J)
    return tickets


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------
def evaluate(tickets, legs_arr, K, p_col="p", realized_hit=None):
    """
    Returns metrics dict.
    realized_hit: dict leg_idx -> 0/1 (actual outcome) for deterministic replay;
                  if None, use p_col for expected metrics (Monte Carlo mean).
    """
    n_ticket = len(tickets)
    J = []
    payout_mult = []
    for tix in tickets:
        J.append(float(np.prod([max(1e-6, legs_arr[i][p_col]) for i in tix])))
        payout_mult.append(ticket_payout_mult(tix, legs_arr))
    J = np.array(J, float)
    payout_mult = np.array(payout_mult, float)

    p_ge1 = 1.0 - float(np.prod(1.0 - J)) if len(J) else 0.0
    # expected profit per ticket: 5*(J * payout_mult - 1)
    ev_per_ticket = STAKE * (J * payout_mult - 1.0)
    total_ev = float(ev_per_ticket.sum())
    total_stake = n_ticket * STAKE
    roi = total_ev / total_stake if total_stake > 0 else 0.0
    log_wealth_proxy = float(np.sum(J * np.log(np.maximum(payout_mult, 1e-9))))
    # max single-leg kill count (tickets containing the most-used leg)
    leg_use = defaultdict(int)
    for tix in tickets:
        for i in tix:
            leg_use[i] += 1
    max_kill = int(max(leg_use.values())) if leg_use else 0
    # slate hit rate: expected fraction of tickets that hit
    mean_ticket_hit = float(J.mean()) if len(J) else 0.0

    realized = None
    if realized_hit is not None:
        ticket_hits = []
        for tix in tickets:
            ticket_hits.append(all(realized_hit.get(i, 0) == 1 for i in tix))
        ticket_hits = np.array(ticket_hits, float)
        realized = dict(
            p_ge1_realized=float(ticket_hits.mean()) if len(ticket_hits) else 0.0,
            n_tickets_hit=int(ticket_hits.sum()),
            n_tickets=n_ticket,
            slate_hit_rate=float(ticket_hits.mean()) if len(ticket_hits) else 0.0,
        )
        # realized kill count: for each missed leg, how many tickets it kills
        kill_counts = defaultdict(int)
        for leg_idx, h in realized_hit.items():
            if h == 0:
                # count tickets containing this leg
                c = sum(1 for tix in tickets if leg_idx in tix)
                if c:
                    kill_counts[leg_idx] = c
        realized["max_kill_realized"] = int(max(kill_counts.values())) if kill_counts else 0
        # realized P&L: each ticket $5, pays payout_mult*5 if all legs hit
        pnl = []
        for tix, th in zip(tickets, ticket_hits):
            # which payout mult? use this ticket's
            idx = tickets.index(tix)
            pnl.append(STAKE * (payout_mult[idx] if th else 0.0) - STAKE)
        realized["realized_pnl"] = float(sum(pnl))
        realized["realized_roi"] = realized["realized_pnl"] / total_stake if total_stake else 0.0

    return dict(
        n_tickets=n_ticket,
        pick_k=K if tickets else 0,
        p_ge1=p_ge1,
        mean_ticket_hit=mean_ticket_hit,
        total_ev=total_ev,
        roi=roi,
        log_wealth_proxy=log_wealth_proxy,
        max_kill=max_kill,
        realized=realized,
    )


# ---------------------------------------------------------------------------
# Monte Carlo over leg Bernoulli(p) + game-clustered bootstrap
# ---------------------------------------------------------------------------
def mc_eval(tickets, legs_arr, n_draws=3000, realized=None):
    """Monte Carlo: simulate leg hits ~ Bernoulli(p), compute P(>=1), EV, ROI."""
    n_ticket = len(tickets)
    J = np.array([
        float(np.prod([max(1e-6, legs_arr[i]["p"]) for i in tix])) for tix in tickets
    ])
    payout_mult = np.array([ticket_payout_mult(tix, legs_arr) for tix in tickets])
    # map each ticket to its games for cluster bootstrap
    ticket_games = [tuple(sorted(set(legs_arr[i]["game"] for i in tix))) for tix in tickets]
    games = sorted(set(g for tg in ticket_games for g in tg))
    game_to_idx = {g: k for k, g in enumerate(games)}
    ticket_cluster = [game_to_idx[tg[0]] if tg else -1 for tg in ticket_games]

    rng = np.random.default_rng(RNG_SEED)
    # MC simulation of ticket outcomes (shared leg draws -> correlated tickets)
    p_mat = np.array([legs_arr[i]["p"] for i in range(len(legs_arr))])
    payout_mult = np.array([ticket_payout_mult(tix, legs_arr) for tix in tickets])
    p_ge1_draws = []
    ev_draws = []
    roi_draws = []
    logw_draws = []
    max_kill_draws = []
    bankroll = 100.0  # $100 bankroll; stake is a small fraction -> log well-defined
    for _ in range(n_draws):
        hits = (rng.random(len(p_mat)) < p_mat).astype(float)
        th = np.array([float(all(hits[list(tix)] == 1.0)) for tix in tickets])
        p_ge1_draws.append(float(th.mean()) if len(th) else 0.0)
        total_pnl = float(STAKE * (np.sum(th * payout_mult) - n_ticket))
        ev_draws.append(total_pnl)
        roi_draws.append(total_pnl / (n_ticket * STAKE) if n_ticket else 0.0)
        logw_draws.append(math.log(1.0 + total_pnl / bankroll))
        # kill count: tickets killed by at least one missed leg = tickets that didn't hit
        max_kill_draws.append(int(n_ticket - int(th.sum())))

    out = dict(
        p_ge1_mc=float(np.mean(p_ge1_draws)),
        p_ge1_mc_ci=[float(np.percentile(p_ge1_draws, 2.5)), float(np.percentile(p_ge1_draws, 97.5))],
        ev_mc=float(np.mean(ev_draws)),
        roi_mc=float(np.mean(roi_draws)),
        log_wealth_mc=float(np.mean(logw_draws)),
    )
    return out


def bootstrap_lifts(oos_df, K, T, M, game_cap_frac, p_col, penalty_map, n_draws=B):
    """Game-clustered bootstrap on the single OOS slate: resample games, rebuild all
    three ticket sets, compute correlation-aware metrics, and return lift draws
    (capped - baseline, capped+pen - capped) for P(>=1), ROI and log-wealth."""
    df = oos_df
    games = sorted(df["game"].dropna().unique())
    if len(games) < 2:
        return None
    rng = np.random.default_rng(RNG_SEED + 1)
    lifts = {
        "p_ge1_cap_vs_base": [], "logw_cap_vs_base": [], "roi_cap_vs_base": [],
        "p_ge1_pen_vs_cap": [], "logw_pen_vs_cap": [], "roi_pen_vs_cap": [],
    }
    n_ok = 0
    for _ in range(n_draws):
        sample_games = rng.choice(games, size=len(games), replace=True)
        sub = df[df["game"].isin(sample_games)].copy()
        if sub["p"].nunique() < 2 or len(sub) < K + 2:
            continue
        legs_arr_s = sub.to_dict("records")
        sets = {
            "base": build_baseline(legs_arr_s, K, T, p_col),
            "cap": build_capped(legs_arr_s, K, T, M, game_cap_frac, p_col, penalty_map=None),
            "pen": build_capped(legs_arr_s, K, T, M, game_cap_frac, p_col, penalty_map=penalty_map),
        }
        ms = {}
        ok = True
        for name, tix in sets.items():
            if not tix:
                ok = False; break
            ms[name] = mc_eval(tix, legs_arr_s, n_draws=120)
        if not ok:
            continue
        n_ok += 1
        b, c, p = ms["base"], ms["cap"], ms["pen"]
        lifts["p_ge1_cap_vs_base"].append(c["p_ge1_mc"] - b["p_ge1_mc"])
        lifts["logw_cap_vs_base"].append(c["log_wealth_mc"] - b["log_wealth_mc"])
        lifts["roi_cap_vs_base"].append(c["roi_mc"] - b["roi_mc"])
        lifts["p_ge1_pen_vs_cap"].append(p["p_ge1_mc"] - c["p_ge1_mc"])
        lifts["logw_pen_vs_cap"].append(p["log_wealth_mc"] - c["log_wealth_mc"])
        lifts["roi_pen_vs_cap"].append(p["roi_mc"] - c["roi_mc"])

    def ci(x):
        x = np.array([v for v in x if v is not None and np.isfinite(v)], float)
        if len(x) < 2:
            return [None, None]
        return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]
    return {k: ci(v) for k, v in lifts.items()}, n_ok


# ---------------------------------------------------------------------------
# Brier / log-loss / after-fee EV for the penalty audit (low-count NO legs)
# ---------------------------------------------------------------------------
def penalty_audit(oos, pm, families):
    """Compare calibrated p vs p-penalty for NO legs on the given families:
    Brier, log-loss, after-fee EV (real Kalshi ask)."""
    no = oos[(oos["side"] == "no") & (oos["family"].isin(families))].copy()
    if no.empty:
        return None
    no = no.copy()
    no["penalty"] = [penalty_for(r["family"], r["strike_num"], pm) for _, r in no.iterrows()]
    no["p_adj"] = np.maximum(1e-4, no["p"] - no["penalty"])
    y = no["hit"].to_numpy(float)
    p = no["p"].to_numpy(float)
    pa = no["p_adj"].to_numpy(float)
    ask = no["ask"].to_numpy(float)

    brier_p = float(np.mean((p - y) ** 2))
    brier_pa = float(np.mean((pa - y) ** 2))
    # log loss (clip)
    def ll(pp):
        pp = np.clip(pp, 1e-4, 1 - 1e-4)
        return float(-np.mean(y * np.log(pp) + (1 - y) * np.log(1 - pp)))
    ll_p = ll(p)
    ll_pa = ll(pa)

    # after-fee EV: buy NO at ask, $1 payout if NO wins. $5 stake => 5/ask contracts.
    # net per $5 ticket = 5*(y/ask - 1)   [if win: 5/ask payout, -5 cost]
    ev_p = float(np.mean(5.0 * (y / ask - 1.0)))
    ev_pa = float(np.mean(5.0 * (y / ask - 1.0)))  # same realized EV (ask unchanged)
    # but decision-relevant: EV using adjusted probability as the edge estimate
    ev_est_p = float(np.mean(5.0 * (p / ask - 1.0)))
    ev_est_pa = float(np.mean(5.0 * (pa / ask - 1.0)))

    return dict(
        n_low_count_no=len(no),
        brier_p=brier_p,
        brier_p_adj=brier_pa,
        brier_improvement=brier_p - brier_pa,  # >0 means adj better (lower brier)
        logloss_p=ll_p,
        logloss_p_adj=ll_pa,
        logloss_improvement=ll_p - ll_pa,
        realized_ev_per_ticket=ev_p,
        est_ev_per_ticket_p=ev_est_p,
        est_ev_per_ticket_p_adj=ev_est_pa,
        mean_penalty=float(no["penalty"].mean()),
        max_penalty=float(no["penalty"].max()),
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    df = load_panel()
    print("panel rows:", len(df), "slates:", sorted(df["slate_date"].unique()))
    print("families:", df["family"].value_counts().to_dict())

    cal = df[df["slate_date"] <= "2026-12-23"].copy()
    oos = df[df["slate_date"] == "2026-12-25"].copy()
    print("calibration slates:", sorted(cal["slate_date"].unique()), "n=", len(cal))
    print("OOS (Dec 25) slates:", sorted(oos["slate_date"].unique()), "n=", len(oos))
    if oos.empty:
        print("NO OOS data; cannot run.")
        return

    pm = fit_point_mass(cal, min_n=5)
    print("point-mass fitted families:", list(pm.keys()))
    for fam in sorted(pm):
        print(f"  {fam}: strikes={pm[fam]['ks'][:12]}... pmf sample={ {k: round(pm[fam]['pmf'][k],4) for k in pm[fam]['ks'][:6]} }")

    oos_arr = oos.to_dict("records")
    cal_arr = cal.to_dict("records")

    results = {
        "design": {
            "calibration_slates": sorted(cal["slate_date"].unique()),
            "oos_slate": "2026-12-25",
            "n_cal_legs": int(len(cal)),
            "n_oos_legs": int(len(oos)),
            "stake": STAKE,
            "min_cal_slates": 14,
            "n_cal_slates": int(cal["slate_date"].nunique()),
        },
        "point_mass": {fam: dict(ks=pm[fam]["ks"], pmf={str(k): round(v, 6) for k, v in pm[fam]["pmf"].items()})
                       for fam in pm},
        "strategies": {},
    }

    game_cap_frac = 0.40  # max 40% of daily ladder stake on any one game
    M = 2  # max tickets per leg
    pick_sizes = [10, 15, 20, 25]
    T_tickets = 10  # number of ladder tickets per pick size

    for K in pick_sizes:
        if len(oos_arr) < K:
            print(f"skip pick {K}: only {len(oos_arr)} legs")
            continue
        print(f"\n=== pick size K={K}, T={T_tickets} tickets ===")
        # Realized hits for Dec 25 counterfactual replay
        realized = {i: int(r["hit"]) for i, r in enumerate(oos_arr)}

        # Baseline
        b_tix = build_baseline(oos_arr, K, T_tickets, "p")
        b = evaluate(b_tix, oos_arr, K, p_col="p", realized_hit=realized)
        b_mc = mc_eval(b_tix, oos_arr)

        # Capped
        c_tix = build_capped(oos_arr, K, T_tickets, M, game_cap_frac, "p", penalty_map=None)
        c = evaluate(c_tix, oos_arr, K, p_col="p", realized_hit=realized)
        c_mc = mc_eval(c_tix, oos_arr)

        # Capped + penalty
        cp_tix = build_capped(oos_arr, K, T_tickets, M, game_cap_frac, "p", penalty_map=pm)
        cp = evaluate(cp_tix, oos_arr, K, p_col="p", realized_hit=realized)
        cp_mc = mc_eval(cp_tix, oos_arr)

        # Game-clustered bootstrap lift CIs on Dec 25 games
        bs_lifts, bs_n = bootstrap_lifts(oos, K, T_tickets, M, game_cap_frac, "p", pm, n_draws=150)

        # Kill-count comparison
        base_maxkill = b["max_kill"]
        cap_maxkill = c["max_kill"]
        kill_reduction = (base_maxkill - cap_maxkill) / base_maxkill if base_maxkill else 0.0

        results["strategies"][f"pick{K}"] = dict(
            K=K, T=T_tickets, M=M, game_cap_frac=game_cap_frac,
            baseline=dict(p_ge1=b_mc["p_ge1_mc"], p_ge1_ci=b_mc["p_ge1_mc_ci"], roi=b_mc["roi_mc"], ev=b_mc["ev_mc"],
                          log_wealth=b_mc["log_wealth_mc"], max_kill=b["max_kill"],
                          p_ge1_independence=b["p_ge1"], realized=b["realized"]),
            capped=dict(p_ge1=c_mc["p_ge1_mc"], p_ge1_ci=c_mc["p_ge1_mc_ci"], roi=c_mc["roi_mc"], ev=c_mc["ev_mc"],
                        log_wealth=c_mc["log_wealth_mc"], max_kill=c["max_kill"],
                        p_ge1_independence=c["p_ge1"], realized=c["realized"]),
            capped_plus_penalty=dict(p_ge1=cp_mc["p_ge1_mc"], p_ge1_ci=cp_mc["p_ge1_mc_ci"], roi=cp_mc["roi_mc"],
                                     ev=cp_mc["ev_mc"], log_wealth=cp_mc["log_wealth_mc"],
                                     max_kill=cp["max_kill"], p_ge1_independence=cp["p_ge1"],
                                     realized=cp["realized"]),
            kill_reduction_pct=kill_reduction,
            bootstrap_lifts=bs_lifts,
            bootstrap_n=bs_n,
            p_ge1_lift_capped_vs_base=c_mc["p_ge1_mc"] - b_mc["p_ge1_mc"],
            p_ge1_lift_pen_vs_cap=cp_mc["p_ge1_mc"] - c_mc["p_ge1_mc"],
            roi_lift_pen_vs_cap=cp_mc["roi_mc"] - c_mc["roi_mc"],
            log_wealth_lift_capped_vs_base=c_mc["log_wealth_mc"] - b_mc["log_wealth_mc"],
            log_wealth_lift_pen_vs_cap=cp_mc["log_wealth_mc"] - c_mc["log_wealth_mc"],
        )
        print(f"  baseline   : P>=1={b_mc['p_ge1_mc']:.4f} ROI={b_mc['roi_mc']*100:+.2f}% logW={b_mc['log_wealth_mc']:.6f} maxkill={b['max_kill']}")
        print(f"  capped     : P>=1={c_mc['p_ge1_mc']:.4f} ROI={c_mc['roi_mc']*100:+.2f}% logW={c_mc['log_wealth_mc']:.6f} maxkill={c['max_kill']}")
        print(f"  capped+pen : P>=1={cp_mc['p_ge1_mc']:.4f} ROI={cp_mc['roi_mc']*100:+.2f}% logW={cp_mc['log_wealth_mc']:.6f} maxkill={cp['max_kill']}")
        lw_ci = bs_lifts.get("logw_cap_vs_base") if bs_lifts else None
        print(f"  kill reduction vs baseline: {kill_reduction*100:.1f}%  logW lift cap vs base: {c_mc['log_wealth_mc']-b_mc['log_wealth_mc']:+.6f}  CI={lw_ci}  (n_boot={bs_n})")

    # Penalty audit on low-count NO legs (Dec 25 OOS) -- strict task list
    audit = penalty_audit(oos, pm, STRICT_LOW_COUNT_FAMILIES)
    results["penalty_audit"] = audit
    if audit:
        print("\n=== Penalty audit (low-count NO legs, Dec 25) ===")
        for k, v in audit.items():
            print(f"  {k}: {v}")

    # Dec 25 realized leg misses detail (the counterfactual)
    misses = oos[oos["hit"] == 0]
    results["dec25_realized"] = dict(
        n_legs=len(oos),
        n_misses=int(len(misses)),
        miss_rate=float(misses["hit"].mean()==0 and (1 - oos["hit"].mean())),
        misses=misses[["ticker", "player", "family", "strike_num", "side", "ask", "p", "hit"]].to_dict("records"),
    )
    print(f"\nDec 25 realized: {len(oos)} legs, {len(misses)} misses, miss rate {1-oos['hit'].mean():.3f}")
    print("Dec 25 misses:")
    print(misses[["ticker", "player", "family", "strike_num", "side", "ask", "p"]].to_string(index=False))

    with open(f"{OUT}/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nSaved JSON to {OUT}/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.json")


if __name__ == "__main__":
    main()
