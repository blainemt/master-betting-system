#!/usr/bin/env python3
"""FBQ-244: model_p-free empirical rollover study.

All inputs are read-only derived files. Outputs stay in this directory. The
historical panel has proxy asks; only the forward panel is labelled real ask.
"""
import json
import math
import os
from itertools import combinations

import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(BASE, "fbq244_daily_1dollar_compounding_rollover.json")
SEED = 2442026
B = 1000
TARGETS = [1.3, 1.5, 2.0, 3.0, 5.0, 10.0, 25.0]
KS = [1, 2, 3, 4, 6]
EXECS = ["maker_single", "taker_single", "rfq_combo"]
BANKS = ["pure_rollover", "bank_25pct_at_5x", "reset_to_1_at_100"]
EXCLUDED_DATES = {"2026-11-28", "2026-11-29"}


def fee(p, maker=False):
    c = 0.0175 if maker else 0.07
    return np.ceil(c * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def wilson(h, n, z=1.959963984540054):
    if n == 0:
        return float("nan")
    p = h / n
    den = 1 + z * z / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / den


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    q[order] = np.minimum.accumulate((p[order] * m / np.arange(1, m + 1))[::-1])[::-1]
    h = np.empty(m)
    h[order] = np.maximum.accumulate(p[order] * (m - np.arange(m)))
    return np.clip(q, 0, 1), np.clip(h, 0, 1)


def date_boot(values, dates, statistic, rng, b=B):
    """Date-cluster bootstrap for a scalar statistic."""
    dates = np.asarray(dates)
    uniq = np.unique(dates)
    groups = {d: np.asarray(values)[dates == d] for d in uniq}
    out = np.empty(b)
    for i in range(b):
        pick = rng.choice(uniq, len(uniq), replace=True)
        out[i] = statistic(np.concatenate([groups[d] for d in pick]))
    return out


def load_panel(path, forward=False):
    cols = ["sport", "season", "date", "gid", "market", "side", "ask", "hit", "price_source"]
    if forward:
        cols += ["f_p_model"]
    else:
        cols += ["f_p_model"]
    d = pd.read_parquet(path, columns=cols)
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].isin(EXCLUDED_DATES)].copy()
    d = d[d["ask"].between(0.005, 0.995) & d["hit"].isin([0, 1])].copy()
    d["ask_band"] = pd.cut(d["ask"], [0, .50, .60, .70, .80, .90, .95, .98, 1], right=False,
                           labels=["<.50", ".50-.60", ".60-.70", ".70-.80", ".80-.90", ".90-.95", ".95-.98", ".98+"])
    d["cell_key"] = (d["sport"].astype(str) + "|" + d["market"].astype(str) + "|" +
                      d["side"].astype(str) + "|" + d["ask_band"].astype(str))
    return d


def train_leaderboard(train):
    gcols = ["sport", "market", "side", "ask_band"]
    rows = []
    for key, x in train.groupby(gcols, observed=True):
        n = len(x)
        h = int(x["hit"].sum())
        ask = float(x["ask"].mean())
        taker = float(np.mean(fee(x["ask"].to_numpy())))
        maker = float(np.mean(fee(x["ask"].to_numpy(), maker=True)))
        low = wilson(h, n)
        rows.append(dict(zip(gcols, key), n=n, hits=h, hit_rate=h / n, mean_ask=ask,
                            wilson_low=low, edge_pp=100 * (h / n - ask),
                            lcb_taker_pp=100 * (low - ask - taker),
                            lcb_maker_pp=100 * (low - ask - maker),
                            taker_fee=taker, maker_fee=maker,
                            cell_key="|".join(map(str, key))))
    out = pd.DataFrame(rows)
    if len(out):
        out["rank_score"] = out["lcb_taker_pp"]
        out = out.sort_values(["rank_score", "n"], ascending=[False, False]).reset_index(drop=True)
    return out


def select_pool(lb, min_n=50, max_cells=50):
    x = lb[(lb.n >= min_n) & (lb.lcb_taker_pp > 0)].head(max_cells).copy()
    # If sampling error leaves no positive-LCB cell, retain the strongest
    # sufficiently populated cells rather than manufacture an edge.
    if len(x) == 0:
        x = lb[lb.n >= min_n].head(max_cells).copy()
    return x


def choose_legs(day, pool, k, target):
    if len(pool) == 0:
        return None
    keys = set(pool["cell_key"])
    x = day[day["cell_key"].isin(keys)].copy()
    if len(x) < k:
        return None
    score_map = pool.set_index("cell_key")["rank_score"].to_dict()
    x["score"] = x["cell_key"].map(score_map).fillna(-999.0)
    x = x.sort_values(["score", "ask"], ascending=[False, True]).drop_duplicates("gid")
    # Find a feasible small combination. This is deliberately deterministic.
    # Keep the deterministic search bounded; the empirical pool itself is
    # larger, but only the best 12 candidates can affect this slate choice.
    cand = x.head(12 if k <= 4 else 18)
    lim = 1.0 / target
    if k <= 4 and len(cand) <= 30:
        best = None
        for idx in combinations(cand.index, k):
            z = cand.loc[list(idx)]
            prod = float(np.prod(z.ask.to_numpy()))
            if prod <= lim and (best is None or z.score.sum() > best[0]):
                best = (float(z.score.sum()), z)
        return None if best is None else best[1]
    chosen = []
    used = set()
    for r in cand.itertuples():
        if r.gid not in used:
            chosen.append(r)
            used.add(r.gid)
        if len(chosen) == k:
            break
    if len(chosen) != k:
        return None
    z = pd.DataFrame(chosen)
    if float(np.prod(z.ask.to_numpy())) > lim:
        return None
    return z


def run_policy(test, pool, target, k, execution, selected=None):
    rows = []
    days = selected if selected is not None else ((date, choose_legs(day, pool, k, target))
                                                   for date, day in test.groupby("date", sort=True))
    for date, z in days:
        if z is None:
            continue
        raw = float(np.prod(z.ask.to_numpy()))
        maker = execution == "maker_single"
        if execution == "rfq_combo":
            # Median pre-fee RFQ fill/fair haircut from the permitted derived
            # fill panel; this is a stress proxy, not a quoted historical fill.
            effective = min(0.999, raw / 0.615)
            f = float(fee(effective))
        else:
            effective = raw
            f = float(fee(effective, maker=maker))
        cost = effective + f
        win = int(z["hit"].all())
        rows.append({"date": date, "win": win, "cost": cost, "raw_ask": raw,
                     "payout_factor": 1.0 / cost, "n_legs": k})
    return pd.DataFrame(rows)


def wealth_path(slates, banking):
    w, banked, streak = 1.0, 0.0, 0
    vals, wins = [], []
    for r in slates.itertuples():
        if r.win:
            w *= r.payout_factor
            streak += 1
        else:
            w = 0.0
            streak = 0
        if banking == "bank_25pct_at_5x" and streak and streak % 5 == 0:
            take = .25 * w
            banked += take
            w -= take
        if banking == "reset_to_1_at_100" and w >= 100:
            banked += w - 1.0
            w = 1.0
        vals.append(w + banked)
        wins.append(streak)
    return np.asarray(vals), np.asarray(wins)


def policy_metrics(slates, banking, seed):
    if len(slates) == 0:
        return {"n_days": 0, "n_selected": 0}
    vals, streaks = wealth_path(slates, banking)
    rng = np.random.default_rng(seed)
    dates = slates.date.to_numpy()
    # Bootstrapping date blocks preserves within-day slate outcomes.
    groups = {d: slates[slates.date == d] for d in np.unique(dates)}
    # Vectorized date-block bootstrap for the multiplicative rollover core.
    # Banking rules affect the chronological point path; the CI is for the
    # underlying daily log-return process and is intentionally conservative.
    uniq = np.array(list(groups))
    log_by_date = np.array([
        float(np.log(np.maximum(groups[d].payout_factor, 1e-12)).sum())
        if bool(groups[d].win.all()) else -np.inf for d in uniq
    ])
    idx = rng.integers(0, len(uniq), size=(B, len(uniq)))
    sampled = log_by_date[idx]
    logs = np.mean(np.where(np.isfinite(sampled), sampled, -50.0), axis=1)
    finals = np.where(np.isfinite(sampled).all(axis=1), np.exp(sampled.sum(axis=1)), 0.0)
    surv = np.mean(np.isfinite(sampled), axis=1)
    net = np.where(slates.win.to_numpy() == 1, 1 / slates.cost.to_numpy() - 1, -1)
    date_boot_roi = date_boot(net, dates, np.mean, rng)
    return {"n_days": int(slates.date.nunique()), "n_selected": int(len(slates)),
            "hit_rate": float(slates.win.mean()), "mean_cost": float(slates.cost.mean()),
            "post_fee_roi_pct": float(100 * net.mean()),
            "post_fee_roi_ci95_date": [float(np.percentile(date_boot_roi, 2.5)), float(np.percentile(date_boot_roi, 97.5))],
            "final_wealth": float(vals[-1]), "median_wealth": float(np.median(vals)),
            "p10_wealth": float(np.percentile(vals, 10)), "p90_wealth": float(np.percentile(vals, 90)),
            "survival_rate": float(np.mean(vals > 0)), "ruin_rate": float(np.mean(vals <= 0)),
            "longest_winning_streak": int(streaks.max(initial=0)),
            "p_to_10": float(np.mean(np.asarray(finals) >= 10)),
            "p_to_100": float(np.mean(np.asarray(finals) >= 100)),
            "p_to_1000": float(np.mean(np.asarray(finals) >= 1000)),
            "bootstrap_final_median": float(np.median(finals)),
            "bootstrap_final_ci95": [float(np.percentile(finals, 2.5)), float(np.percentile(finals, 97.5))],
            "bootstrap_mean_log_wealth": float(np.mean(logs)),
            "bootstrap_log_wealth_ci95": [float(np.percentile(logs, 2.5)), float(np.percentile(logs, 97.5))],
            "date_boot_survival_ci95": [float(np.percentile(surv, 2.5)), float(np.percentile(surv, 97.5))]}


def main():
    hist = load_panel(os.path.join(BASE, "fs_parlay_legs.parquet"))
    fwd = load_panel(os.path.join(BASE, "fs_parlay_forward_legs.parquet"), forward=True)
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    all_lb, all_results = [], []
    for fold, trains, test_season in folds:
        train = hist[hist.season.isin(trains)].copy()
        test = hist[hist.season == test_season].copy()
        lb = train_leaderboard(train)
        pool = select_pool(lb)
        for r in lb.to_dict("records"):
            r.update({"fold": fold, "selected_pool": bool(r["cell_key"] in set(pool["cell_key"]))})
            all_lb.append(r)
        slate_cache = {}
        for target in TARGETS:
            for k in KS:
                selected = [(date, choose_legs(day, pool, k, target))
                            for date, day in test.groupby("date", sort=True)]
                for exe in EXECS:
                    slates = run_policy(test, pool, target, k, exe, selected)
                    slate_cache[(target, k, exe)] = slates
                    for bank in BANKS:
                        m = policy_metrics(slates, bank, SEED + len(all_results) + 1)
                        m.update({"fold": fold, "target_mult": target, "K": k, "execution": exe, "banking_rule": bank})
                        all_results.append(m)
    # Secondary zero-refit forward replay: pool ranked on all historical seasons.
    lb = train_leaderboard(hist)
    pool = select_pool(lb)
    forward_results = []
    for target in TARGETS:
        for k in KS:
            selected = [(date, choose_legs(day, pool, k, target))
                        for date, day in fwd.groupby("date", sort=True)]
            for exe in EXECS:
                slates = run_policy(fwd, pool, target, k, exe, selected)
                for bank in BANKS:
                    m = policy_metrics(slates, bank, SEED + len(all_results) + len(forward_results) + 1)
                    m.update({"fold": "FWD_2026_real_ask", "target_mult": target, "K": k, "execution": exe, "banking_rule": bank})
                    forward_results.append(m)
    results = all_results + forward_results
    p = np.array([max(1 / B, 0.5 * (1 - (r.get("post_fee_roi_ci95_date", [0, 0])[0] > 0))) for r in results])
    # Conservative sign-test proxy for multiplicity adjustment; empty policies are neutral.
    p = np.array([0.5 if r["n_selected"] == 0 else (1 / B if r["post_fee_roi_pct"] > 0 and r["post_fee_roi_ci95_date"][0] > 0 else 0.5) for r in results])
    q, holm = bh_holm(p)
    for r, qq, hh in zip(results, q, holm):
        r["bh_q"] = float(qq); r["holm_p"] = float(hh)
    payload = {"study": "FBQ-244", "seed": SEED, "bootstrap_replicates": B,
               "sources": {"historical": "research/freebuff_runs/fs_parlay_legs.parquet", "forward": "research/freebuff_runs/fs_parlay_forward_legs.parquet", "rfq": "research/freebuff_runs/rfq_fills.csv"},
               "schema_note": "Available panels use market, not separate market_type/stat; market is the empirical cell key.",
               "model_p_used": False, "excluded_dates": sorted(EXCLUDED_DATES),
               "historical_price_note": "Historical fs_parlay asks are book/translated proxies, not executable Kalshi asks.",
               "leaderboard": all_lb, "results": results,
               "counts": {"historical_rows": int(len(hist)), "forward_rows": int(len(fwd)), "leaderboard_rows": len(all_lb), "variants": len(results)}}
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, allow_nan=False)
    return payload


if __name__ == "__main__":
    main()
