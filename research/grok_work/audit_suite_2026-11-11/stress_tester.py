"""8. Performance Stress Tester — Rusty_Bill method 8.

Game-clustered bootstrap of the complete historical selection record:
real Kalshi tickets, Dabble ticket_log, paper-trial tickets, and graded
pregame pick_log / locked-panel legs for log-loss vs the market.

Estimates uncertainty around ROI and log-loss-vs-market, maximum drawdown,
and the probability that observed results are due to variance. States the
sample that would be needed to claim a durable edge.

Read-only. Does not modify the model or place bets.
"""
from __future__ import annotations

import gzip
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Optional

import numpy as np

from common import (
    LOCKED_PANEL,
    PAPER_TRIAL,
    RESULTS,
    as_pt,
    as_utc,
    clamp_p,
    event_starts,
    load_json,
    log_loss,
    master,
    write_json,
)
from ev_inspector import load_dabble, load_paper_tickets, load_real_kalshi

SEED = 20261111
N_BOOT = 4000
Z80 = 0.841621233572914  # Φ^{-1}(0.80)
Z95 = 1.959963984540054


def _games_from_kalshi(ticket: dict, raw: Optional[dict] = None) -> list[str]:
    games = []
    legs = (raw or {}).get("legs") or []
    for lg in legs:
        gid = lg.get("event_id") or lg.get("event") or lg.get("game") or lg.get("game_code")
        if gid:
            games.append(str(gid))
    return games


def collect_ticket_records() -> list[dict]:
    """Settled tickets with stake, realized net, games, timestamp."""
    records = []

    # Real Kalshi from ticket_log (authoritative realized PnL) plus receipts for game lists
    receipts_by_oid = {t["id"]: t for t in load_real_kalshi()}
    con = master()
    try:
        for r in con.execute(
            """
            SELECT id, shown_at, venue, mode, size, stake, payout, result,
                   p_joint, ev, legs_keys_json, rules_json
            FROM ticket_log
            WHERE result IS NOT NULL AND result != 'invalid_import_superseded'
              AND stake IS NOT NULL AND stake > 0
            """
        ):
            rules = json.loads(r["rules_json"] or "{}")
            keys = json.loads(r["legs_keys_json"] or "[]")
            games = []
            for k in keys:
                # formats: "nba:401909841:Player:PROP:...:over:17.5" or "real:kalshi:TICKER:..."
                parts = str(k).split(":")
                if len(parts) >= 2 and parts[0] in {"nba", "nhl", "nfl", "cbb", "cfb", "ncaab"}:
                    games.append(parts[1])
                elif "event" in str(k):
                    games.append(str(k))
            oid = rules.get("order_id")
            if not games and oid and oid in receipts_by_oid:
                # receipt may not have games in the summarized ticket; leave empty
                pass
            # also parse event ids from rules.legs if present
            for lg in rules.get("legs") or []:
                if isinstance(lg, dict):
                    gid = lg.get("event_id") or lg.get("event") or lg.get("game")
                    if gid:
                        games.append(str(gid))
            games = sorted(set(g for g in games if g))
            stake = float(r["stake"])
            payout = float(r["payout"] or 0)
            net = payout - stake
            dt = as_utc(r["shown_at"])
            records.append({
                "id": f"{r['venue']}:{r['id']}",
                "family": "real_kalshi" if r["venue"] == "Kalshi" else (
                    "dabble_ticket_log" if r["venue"] == "Dabble" else f"ticket_log:{r['venue']}"
                ),
                "venue": r["venue"],
                "date": as_pt(dt).date().isoformat() if dt else None,
                "ts": dt.isoformat() if dt else None,
                "stake": stake,
                "net": net,
                "roi": net / stake,
                "result": r["result"],
                "n_legs": r["size"],
                "games": games or [f"ticket:{r['venue']}:{r['id']}"],
                "in_game": "live" in str(r["mode"] or "").lower() or "live" in str(rules.get("note") or "").lower(),
                "p_joint": clamp_p(r["p_joint"]),
            })
    finally:
        con.close()

    # Paper trial settled tickets (illustrative, no executable quote)
    for t in load_paper_tickets():
        if not t.get("settled"):
            continue
        # reload legs for games
        day = t["date"]
        tag = t["id"].split(":", 1)[-1]
        blob = load_json(PAPER_TRIAL / "days" / day / "tickets.json")
        legs = []
        for x in blob.get("tickets") or []:
            if x.get("tag") == tag:
                legs = x.get("legs") or []
                break
        games = sorted({str(lg.get("event_id") or lg.get("game")) for lg in legs if lg.get("event_id") or lg.get("game")})
        stake = float(t["stake"] or 0)
        pnl = t.get("realized_pnl")
        if pnl is None or stake <= 0:
            continue
        records.append({
            "id": t["id"],
            "family": "paper_trial",
            "venue": "Kalshi-paper",
            "date": t["date"],
            "ts": None,
            "stake": stake,
            "net": float(pnl),
            "roi": float(pnl) / stake,
            "result": t.get("grade"),
            "n_legs": t.get("n_legs"),
            "games": games or [t["id"]],
            "in_game": False,
            "p_joint": t.get("model_joint"),
            "illustrative": True,
        })
    # stable order
    records.sort(key=lambda r: (r.get("ts") or "", r["id"]))
    return records


def collect_leg_scores() -> list[dict]:
    """Graded pregame legs with model p, market p, outcome, game id — for log-loss."""
    rows = []
    con = master()
    try:
        for r in con.execute(
            """
            SELECT event_id, league, player, market, selection, line,
                   model_prob, market_nv, fair_prob, cal_p, result, shown_at, start_utc,
                   ranking_source, freeze_slot
            FROM pick_log
            WHERE ranking_source='scheduled_pregame'
              AND model_prob IS NOT NULL
              AND shown_at IS NOT NULL AND start_utc IS NOT NULL
              AND shown_at < start_utc
              AND result IN ('win','loss')
              AND (market_nv IS NOT NULL OR fair_prob IS NOT NULL)
            """
        ):
            y = 1 if r["result"] == "win" else 0
            p = clamp_p(r["model_prob"])
            m = clamp_p(r["market_nv"] if r["market_nv"] is not None else r["fair_prob"])
            if p is None or m is None:
                continue
            rows.append({
                "game": str(r["event_id"]),
                "league": r["league"],
                "p": p, "m": m, "y": y,
                "source": "scheduled_pregame",
                "date": as_pt(r["start_utc"]).date().isoformat() if as_utc(r["start_utc"]) else None,
            })
    finally:
        con.close()
    # paper trial candidate grades if present (selected ticket legs already in tickets)
    for day_dir in sorted((PAPER_TRIAL / "days").iterdir()):
        # look for a candidate-level grade file
        for name in ("leg_grades_20261110T1105PT.json.gz", "grades_v2_20261110T1105PT.json"):
            path = day_dir / name
            if not path.exists():
                continue
            if name.endswith(".gz"):
                import gzip as _gz
                try:
                    data = json.loads(_gz.open(path, "rt").read())
                except Exception:
                    continue
                # unknown structure — skip if not a list of legs
                legs = data if isinstance(data, list) else data.get("legs") or data.get("rows") or []
                for lg in legs:
                    if not isinstance(lg, dict):
                        continue
                    res = str(lg.get("grade") or lg.get("result") or "").lower()
                    if res not in {"win", "loss"}:
                        continue
                    p = clamp_p(lg.get("model_p") or lg.get("model_prob"))
                    m = clamp_p(lg.get("ask") or lg.get("market_nv") or lg.get("fair"))
                    if p is None or m is None:
                        continue
                    rows.append({
                        "game": str(lg.get("event_id") or lg.get("game")),
                        "league": lg.get("league"),
                        "p": p, "m": m, "y": 1 if res == "win" else 0,
                        "source": "paper_trial_legs",
                        "date": day_dir.name,
                    })
    return rows


def max_drawdown(records: list[dict]) -> dict:
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    peak_i = 0
    dd_end = 0
    path = []
    for i, r in enumerate(records):
        equity += r["net"]
        path.append(equity)
        if equity > peak:
            peak = equity
            peak_i = i
        dd = peak - equity
        if dd > max_dd:
            max_dd = dd
            dd_end = i
    stake = sum(r["stake"] for r in records)
    return {
        "max_drawdown_usd": max_dd,
        "max_drawdown_on_stake": (max_dd / stake) if stake else None,
        "trough_index": dd_end,
        "peak_index": peak_i,
        "ending_net": equity,
        "n": len(records),
        "total_stake": stake,
        "roi": (equity / stake) if stake else None,
        "wins": sum(1 for r in records if r["net"] > 0),
        "losses": sum(1 for r in records if r["net"] < 0),
        "pushes_or_return": sum(1 for r in records if r["net"] == 0),
    }


def _game_clusters(records: list[dict]) -> dict[str, list[int]]:
    clusters = defaultdict(list)
    for i, r in enumerate(records):
        games = r.get("games") or [r["id"]]
        for g in games:
            clusters[str(g)].append(i)
    return dict(clusters)


def bootstrap_tickets(records: list[dict], n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    """Resample games with replacement. A ticket is included k = min multiplicity
    of its games (0 if any of its games is missing). Same-game legs stay together.
    """
    if not records:
        return {"n": 0}
    clusters = _game_clusters(records)
    games = list(clusters)
    rng = np.random.default_rng(seed)
    stake = np.array([r["stake"] for r in records], dtype=float)
    net = np.array([r["net"] for r in records], dtype=float)
    game_index = {g: i for i, g in enumerate(games)}
    # incidence: ticket t -> list of game indices
    ticket_games = []
    for r in records:
        gs = [game_index[str(g)] for g in (r.get("games") or [r["id"]]) if str(g) in game_index]
        ticket_games.append(np.array(gs, dtype=int) if gs else np.array([], dtype=int))

    roi_s = np.empty(n_boot)
    net_s = np.empty(n_boot)
    dd_s = np.empty(n_boot)
    n_incl = np.empty(n_boot)
    for b in range(n_boot):
        drawn = rng.integers(0, len(games), size=len(games))
        counts = np.bincount(drawn, minlength=len(games))
        w = np.zeros(len(records), dtype=float)
        for t, gs in enumerate(ticket_games):
            if gs.size == 0:
                continue
            w[t] = float(np.min(counts[gs]))
        tot_stake = float(np.dot(w, stake))
        tot_net = float(np.dot(w, net))
        roi_s[b] = (tot_net / tot_stake) if tot_stake > 0 else 0.0
        net_s[b] = tot_net
        n_incl[b] = float(w.sum())
        # drawdown on a weighted replay is not well-ordered; use date-cluster equity
        # approximated by repeating each ticket's net w times in original order
        eq = 0.0
        peak = 0.0
        dd = 0.0
        for t in range(len(records)):
            if w[t] <= 0:
                continue
            eq += records[t]["net"] * w[t]
            if eq > peak:
                peak = eq
            d = peak - eq
            if d > dd:
                dd = d
        dd_s[b] = dd

    obs_stake = float(stake.sum())
    obs_net = float(net.sum())
    obs_roi = obs_net / obs_stake if obs_stake else None
    obs_dd = max_drawdown(records)["max_drawdown_usd"]

    def pct(a, q):
        return float(np.quantile(a, q))

    # probability observed profitability due to variance:
    # 1) bootstrap P(ROI <= 0) given the observed record (true ROI may be <= 0)
    # 2) fair-odds null: each ticket wins with p = 1/(1+implied) approximated by
    #    reshuffling? Better: under EV=0, net is a mean-zero resample of (net - ev).
    #    We don't have ev for every ticket. Use a sign-flip / reduce-to-fair:
    #    replace net with a demeaned version at the GAME cluster level and see
    #    P(ROI_null >= ROI_obs). Also a simple coin: game-cluster residuals.
    # Game-level nets under a mean-zero null (subtract cluster-mean? that's conservative).
    # Cleaner fair null: for each ticket, simulate a win with probability implied by
    # payout/stake if we had payout_if_win. We often have only realized payout.
    # Use a permutation/sign test at the GAME level: for each game, flip the sign of
    # the total net of tickets touching only that game... multi-game parlays break this.
    # We'll report:
    #   P_boot(ROI > 0), 95% CI for ROI, P_boot(ROI >= obs) ≡ 0.5 by construction almost
    #   and a game-level mean-zero null: subtract the observed mean ROI from every
    #   game's contribution, resample, P(ROI_null >= ROI_obs).

    # Game contributions: assign each ticket's net equally across its games for the null.
    contrib = np.zeros(len(games))
    stake_g = np.zeros(len(games))
    for t, r in enumerate(records):
        gs = ticket_games[t]
        if gs.size == 0:
            continue
        contrib[gs] += r["net"] / gs.size
        stake_g[gs] += r["stake"] / gs.size
    # mean-zero game nets (centered)
    if contrib.size:
        centered = contrib - (obs_roi * stake_g if obs_roi is not None else contrib.mean())
    else:
        centered = contrib
    null_roi = np.empty(n_boot)
    for b in range(n_boot):
        drawn = rng.integers(0, len(games), size=len(games))
        tot_net = float(centered[drawn].sum())
        tot_stake = float(stake_g[drawn].sum())
        null_roi[b] = (tot_net / tot_stake) if tot_stake > 0 else 0.0
    p_var = float(np.mean(null_roi >= (obs_roi or 0))) if obs_roi is not None else None

    return {
        "n_tickets": len(records),
        "n_games": len(games),
        "n_boot": n_boot,
        "observed_stake": obs_stake,
        "observed_net": obs_net,
        "observed_roi": obs_roi,
        "observed_max_drawdown_usd": obs_dd,
        "roi_mean_boot": float(roi_s.mean()),
        "roi_ci95": [pct(roi_s, 0.025), pct(roi_s, 0.975)],
        "roi_ci80": [pct(roi_s, 0.10), pct(roi_s, 0.90)],
        "p_boot_roi_positive": float(np.mean(roi_s > 0)),
        "p_boot_roi_ge_observed": float(np.mean(roi_s >= (obs_roi or 0))),
        "p_variance_explains_observed_or_better": p_var,
        "null_description": (
            "Game-clustered, mean-zero null: each game's contribution is centered "
            "so the expected ROI is 0, then games are resampled. The reported p is "
            "P(ROI_null >= ROI_observed). A large p means the observed record is "
            "typical of variance around no edge."
        ),
        "drawdown_ci95": [pct(dd_s, 0.025), pct(dd_s, 0.975)],
        "drawdown_mean_boot": float(dd_s.mean()),
        "mean_tickets_included": float(n_incl.mean()),
    }


def bootstrap_logloss(legs: list[dict], n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    if not legs:
        return {"n": 0}
    games = sorted({r["game"] for r in legs})
    by = defaultdict(list)
    for i, r in enumerate(legs):
        by[r["game"]].append(i)
    rng = np.random.default_rng(seed + 1)
    p = np.array([r["p"] for r in legs])
    m = np.array([r["m"] for r in legs])
    y = np.array([r["y"] for r in legs], dtype=int)
    ll_p = np.array([log_loss(a, b) for a, b in zip(p, y)])
    ll_m = np.array([log_loss(a, b) for a, b in zip(m, y)])
    delta = ll_p - ll_m  # >0 means model worse than market
    obs_p = float(ll_p.mean())
    obs_m = float(ll_m.mean())
    obs_d = float(delta.mean())

    # cluster sums
    g_delta = []
    g_n = []
    for g in games:
        idx = np.array(by[g], dtype=int)
        g_delta.append(float(delta[idx].sum()))
        g_n.append(len(idx))
    g_delta = np.array(g_delta)
    g_n = np.array(g_n, dtype=float)

    d_s = np.empty(n_boot)
    for b in range(n_boot):
        drawn = rng.integers(0, len(games), size=len(games))
        d_s[b] = float(g_delta[drawn].sum() / g_n[drawn].sum())

    def pct(a, q):
        return float(np.quantile(a, q))

    # mean-zero null on game deltas
    centered = g_delta - obs_d * g_n
    null_d = np.empty(n_boot)
    for b in range(n_boot):
        drawn = rng.integers(0, len(games), size=len(games))
        null_d[b] = float(centered[drawn].sum() / g_n[drawn].sum())
    # If obs_d < 0, model beats market; p = P(null <= obs) for a "better than market" claim
    if obs_d < 0:
        p_var = float(np.mean(null_d <= obs_d))
    else:
        p_var = float(np.mean(null_d >= obs_d))

    return {
        "n_legs": len(legs),
        "n_games": len(games),
        "n_boot": n_boot,
        "mean_logloss_model": obs_p,
        "mean_logloss_market": obs_m,
        "delta_model_minus_market": obs_d,
        "model_beats_market": obs_d < 0,
        "delta_ci95": [pct(d_s, 0.025), pct(d_s, 0.975)],
        "p_boot_model_better": float(np.mean(d_s < 0)),
        "p_variance_explains_delta": p_var,
        "hit_rate": float(y.mean()),
        "mean_model_p": float(p.mean()),
        "mean_market_p": float(m.mean()),
        "overconfidence_pts": float(p.mean() - y.mean()) * 100,
    }


def sample_needed(sd: Optional[float], edge: Optional[float], n_current: int,
                  alpha_z: float = Z95, power_z: float = Z80) -> dict:
    """Games needed so a CI excludes 0, and for 80% power, given cluster sd of the metric."""
    out = {"n_games_current": n_current, "sd": sd, "edge_used": edge}
    if not sd or sd <= 0 or edge is None or edge == 0:
        out["note"] = "Need a non-zero edge and a positive cluster sd."
        return out
    # n for 95% CI half-width < |edge|
    n_ci = (alpha_z * sd / abs(edge)) ** 2
    n_pow = ((alpha_z + power_z) * sd / abs(edge)) ** 2
    out["n_games_for_95ci_excluding_zero"] = int(math.ceil(n_ci))
    out["n_games_for_80pct_power"] = int(math.ceil(n_pow))
    out["additional_games_for_ci"] = max(0, int(math.ceil(n_ci)) - n_current)
    out["additional_games_for_power"] = max(0, int(math.ceil(n_pow)) - n_current)
    return out


def game_level_sd(records: list[dict], metric: str = "roi") -> tuple[float, int]:
    """SD of per-game metric for sample-size math."""
    if not records:
        return 0.0, 0
    by = defaultdict(list)
    for r in records:
        for g in (r.get("games") or [r["id"]]):
            # split ticket across games for a conservative per-game stake/net
            k = len(r.get("games") or [r["id"]])
            by[str(g)].append((r["net"] / k, r["stake"] / k))
    rois = []
    for g, pairs in by.items():
        net = sum(n for n, s in pairs)
        stake = sum(s for n, s in pairs)
        if stake > 0:
            rois.append(net / stake)
    if len(rois) < 2:
        return 0.0, len(rois)
    return float(np.std(rois, ddof=1)), len(rois)


def run() -> dict:
    RESULTS.mkdir(parents=True, exist_ok=True)
    tickets = collect_ticket_records()
    real = [t for t in tickets if t["family"] in {"real_kalshi", "dabble_ticket_log"}]
    real_pre = [t for t in real if not t.get("in_game")]
    paper = [t for t in tickets if t["family"] == "paper_trial"]
    legs = collect_leg_scores()

    kalshi = [t for t in tickets if t["family"] == "real_kalshi"]
    kalshi_pre = [t for t in kalshi if not t.get("in_game")]
    dabble = [t for t in tickets if t["family"] == "dabble_ticket_log"]
    blocks = {
        "real_money_all": real,
        "real_money_pregame": real_pre,
        "real_kalshi": kalshi,
        "real_kalshi_pregame": kalshi_pre,
        "dabble_ticket_log": dabble,
        "paper_trial": paper,
        "all_settled_tickets": tickets,
    }
    out_blocks = {}
    for name, recs in blocks.items():
        dd = max_drawdown(recs) if recs else {"n": 0}
        boot = bootstrap_tickets(recs) if recs else {"n_tickets": 0}
        sd, n_g = game_level_sd(recs)
        # For sample size: if observed edge is negative, also report games needed
        # to confirm a hypothetical +5% ROI given this variance.
        edge = boot.get("observed_roi")
        needed_obs = sample_needed(sd, edge, n_g)
        needed_5 = sample_needed(sd, 0.05, n_g)
        out_blocks[name] = {
            "drawdown": dd,
            "bootstrap": boot,
            "game_roi_sd": sd,
            "sample_needed_at_observed_edge": needed_obs,
            "sample_needed_to_confirm_5pct_roi": needed_5,
        }

    ll = bootstrap_logloss(legs)
    # sample for log-loss delta
    if legs:
        games = sorted({r["game"] for r in legs})
        by = defaultdict(list)
        for r in legs:
            by[r["game"]].append(log_loss(r["p"], r["y"]) - log_loss(r["m"], r["y"]))
        game_d = [float(np.mean(v)) for v in by.values()]
        sd_d = float(np.std(game_d, ddof=1)) if len(game_d) > 1 else 0.0
        ll["game_delta_sd"] = sd_d
        ll["sample_needed_at_observed_delta"] = sample_needed(sd_d, ll.get("delta_model_minus_market"), len(games))
        # to confirm a 0.01 log-loss improvement vs market
        ll["sample_needed_to_confirm_0.01_improvement"] = sample_needed(sd_d, -0.01, len(games))

    payload = {
        "schema": "audit_suite_stress_v1",
        "source_thread": "https://x.com/Rusty_Bill/status/2120266999851049379",
        "method": "8. The Performance Stress Tester",
        "model_modified": False,
        "bootstrap": {
            "n_boot": N_BOOT,
            "seed": SEED,
            "cluster": "game (ticket weight = min multiplicity of its games)",
        },
        "blocks": out_blocks,
        "logloss_vs_market": ll,
        "durable_edge_statement": _edge_statement(out_blocks, ll),
    }
    write_json(RESULTS / "stress.json", payload)
    return payload


def _edge_statement(blocks: dict, ll: dict) -> str:
    real = blocks.get("real_kalshi_pregame") or blocks.get("real_money_pregame") or {}
    boot = real.get("bootstrap") or {}
    combined = blocks.get("real_money_pregame") or {}
    roi = boot.get("observed_roi")
    ci = boot.get("roi_ci95") or [None, None]
    pvar = boot.get("p_variance_explains_observed_or_better")
    n_g = (real.get("sample_needed_at_observed_edge") or {}).get("n_games_current")
    need5 = real.get("sample_needed_to_confirm_5pct_roi") or {}
    parts = []
    if roi is None:
        parts.append("No settled pregame real-money tickets were available.")
    else:
        sign = "profit" if roi > 0 else "loss"
        label = "Pregame real Kalshi"
        parts.append(
            (f"{label} ROI is {roi:.1%} ({sign}) across {boot.get('n_tickets')} tickets "
             f"and {boot.get('n_games')} games. The game-clustered 95% bootstrap interval is "
             f"[{ci[0]:.1%}, {ci[1]:.1%}].") if ci[0] is not None else
            f"{label} ROI is {roi:.1%}."
        )
        cboot = combined.get("bootstrap") or {}
        if cboot.get("n_tickets") and cboot.get("n_tickets") != boot.get("n_tickets"):
            cci = cboot.get("roi_ci95") or [None, None]
            parts.append(
                f"Including Dabble ticket_log as well, pregame real-money ROI is "
                f"{cboot.get('observed_roi'):.1%} on {cboot.get('n_tickets')} tickets "
                f"({cboot.get('n_games')} games), 95% CI "
                f"[{cci[0]:.1%}, {cci[1]:.1%}]."
            )
        p_pos = boot.get("p_boot_roi_positive")
        if ci[0] is not None and ci[1] is not None and ci[1] < 0:
            parts.append(
                f"That interval is entirely below zero, and {p_pos:.0%} of game-clustered "
                "bootstrap samples are profitable, so this pregame Kalshi combo record is a "
                "loss that is unlikely to be a small-sample fluke around a positive edge."
            )
        elif ci[0] is not None and ci[1] is not None and ci[0] <= 0 <= ci[1]:
            parts.append(
                "That interval includes zero, so the combined record is still consistent with "
                "no edge; parlays are heavy-tailed."
            )
        if p_pos is not None and not (ci[0] is not None and ci[1] is not None and ci[1] < 0):
            parts.append(
                f"{p_pos:.0%} of game-clustered bootstrap samples have a positive ROI."
            )
        if need5.get("n_games_for_80pct_power"):
            parts.append(
                f"Given the current per-game ROI standard deviation "
                f"({real.get('game_roi_sd'):.2f}), about {need5['n_games_for_80pct_power']} games "
                f"would be needed for 80% power to detect a durable +5% ROI, and about "
                f"{need5['n_games_for_95ci_excluding_zero']} games for a 95% interval to exclude "
                f"zero at that edge. The current sample is {n_g} games."
            )
    if ll.get("n_legs"):
        d = ll["delta_model_minus_market"]
        better = "beats" if d < 0 else "loses to"
        ci = ll.get("delta_ci95") or [None, None]
        parts.append(
            f"On {ll['n_legs']} graded scheduled-pregame legs in {ll['n_games']} games, "
            f"the model {better} the no-vig / fair market on log loss "
            f"(Δ={d:+.4f}, 95% cluster CI [{ci[0]:.4f}, {ci[1]:.4f}]). "
            f"Hit rate {ll['hit_rate']:.1%} vs mean model p {ll['mean_model_p']:.1%} "
            f"(overconfidence {ll['overconfidence_pts']:+.1f} pt)."
        )
        need = ll.get("sample_needed_to_confirm_0.01_improvement") or {}
        if need.get("n_games_for_80pct_power"):
            parts.append(
                f"About {need['n_games_for_80pct_power']} games would be needed for 80% power "
                "to confirm a 0.01 log-loss improvement versus the market."
            )
    parts.append(
        "A durable edge should not be claimed until a prospective, pregame, execution-priced "
        "record has a game-clustered interval that excludes zero and has been stable across "
        "more than one slate period. Losing tickets must stay in the denominator."
    )
    return " ".join(parts)


if __name__ == "__main__":
    payload = run()
    print("Stress tester written to", RESULTS / "stress.json")
    for name, block in payload["blocks"].items():
        b = block["bootstrap"]
        d = block["drawdown"]
        print(f"  {name}: n={d.get('n')} stake={d.get('total_stake')} net={d.get('ending_net')} "
              f"roi={d.get('roi')} dd={d.get('max_drawdown_usd')} "
              f"ci={b.get('roi_ci95')} p_var={b.get('p_variance_explains_observed_or_better')}")
    ll = payload["logloss_vs_market"]
    print(f"  logloss: n={ll.get('n_legs')} games={ll.get('n_games')} "
          f"model={ll.get('mean_logloss_model')} mkt={ll.get('mean_logloss_market')} "
          f"d={ll.get('delta_model_minus_market')} ci={ll.get('delta_ci95')}")
    print(payload["durable_edge_statement"][:1500])
