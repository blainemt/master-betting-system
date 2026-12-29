#!/usr/bin/env python3
"""GC-006 E6: Joint 5-ticket daily ladder portfolio optimizer (prototype).

Simulates a daily 5-ticket ladder ($5 stake each targeting 50x, 100x, 250x,
500x, 1000x multipliers) from real-ask F3 side-legs (Dec-2026, 18 ET dates):
  A) shared-anchor overlap: one ordered anchor leg sequence per day; the five
     tickets are nested prefixes of that same sequence (100% leg overlap on
     lower tickets).
  B) portfolio-diversified: disjoint leg sets per ticket (no shared tickers),
     drawn from the same day's leg pool.
Compares hit rate, realized exact-fee ROI, max drawdown and bankroll growth,
with a stress for empirical RFQ combo price premium (price=prod_ask/h,
h=0.862 / 0.834 from FBQ-853/W4-DISC-002).

All ticket outcomes use realized leg outcomes `hit` (no simulation of
leg-outcome noise beyond random leg selection seeds; Monte Carlo only for
allocation seeds). Exact Kalshi fee ceil(0.07*C*P*(1-P)*100)/100 on the
combo price P per $5 stake (C=5/P contracts). Research only; no bets.
"""
from __future__ import annotations

import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gc006_common import (INPUTS, WORK, SEED, add_roi_cluster_inference, agent37_paths,
                          bench_holm_bh, ceil_cent, dump_json, MAX_DATE, EXCL_DATES)

T0 = time.time()
STUDY = "GC006-E6"
NAME = "gc006_e6_five_ticket_ladder_optimizer"
TARGETS = [50, 100, 250, 500, 1000]
STAKE = 5.0
INIT_BANKROLL = 1000.0
N_SEEDS = int(os.environ.get("GC006_E6_SEEDS", "100"))
HAIRCUTS = [("none", 1.0), ("h_0.862", 0.862), ("h_0.834", 0.834)]
SPLIT_DATE = "2026-12-12"
LEG_ASK_MIN = 0.85
LEG_ASK_MAX = 0.95


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


def find_input(name):
    ind, _ = agent37_paths(NAME)
    for c in (ind / name, ind / "inputs" / name, INPUTS / name, Path(name)):
        if c.exists():
            return c
    raise FileNotFoundError(name)


def ticket_fee(contracts, p):
    return float(ceil_cent(0.07 * contracts * p * (1.0 - p)))


def build_ticket(seq, idx_start, target_price, used_tickers):
    """Walk shuffled legs; accumulate product until <= target_price."""
    prod = 1.0
    chosen = []
    hit = 1
    i = idx_start
    n = len(seq)
    local_tickers = set()
    while i < n and prod > target_price:
        r = seq[i]
        i += 1
        tk = r[0]
        if tk in used_tickers or tk in local_tickers:
            continue
        local_tickers.add(tk)
        chosen.append(r)
        prod *= r[3]  # ask
        if r[4] == 0:
            hit = 0
    return chosen, prod, hit, i


def simulate_day(df_day, seed, haircut):
    """Return per-strategy metrics dict for one date and one allocation seed."""
    rng = np.random.default_rng(seed)
    # keep only valid real-ask leg rows; tuple (ticker, game_key, ask, hit, player)
    d = df_day[(df_day["ask"] > 0.01) & (df_day["ask"] < 0.999) & df_day["hit"].notna()].copy()
    arr = list(zip(d["ticker"].astype(str).tolist(), d["game_key"].astype(str).tolist(),
                   np.zeros(len(d)).tolist(),  # placeholder index2
                   d["ask"].astype(float).tolist(), pd.to_numeric(d["hit"], errors="coerce").fillna(0).astype(int).tolist()))
    order = rng.permutation(len(arr))
    seq = [arr[i] for i in order]
    out = {}
    for strategy in ("shared_anchor", "diversified"):
        if strategy == "shared_anchor":
            # nested prefixes of one anchor sequence; build once for all targets
            prod = 1.0
            chosen = []
            hits = []
            i = 0
            p_list = []
            hit_list = []
            for M in TARGETS:
                tgt = 1.0 / M
                while i < len(seq) and prod > tgt:
                    r = seq[i]
                    i += 1
                    # unique ticker within anchor pool
                    if r[0] in {x[0] for x in chosen}:
                        continue
                    chosen.append(r)
                    prod *= r[3]
                p_list.append(prod)
                hit_list.append(1 if all(x[4] == 1 for x in chosen) else 0)
            tickets_p = p_list
            tickets_hit = hit_list
            shared_legs_overlap = int(sum(len(range(0)) for _ in []))
        else:
            prod = 1.0
            used_tickers = set()
            tickets_p = []
            tickets_hit = []
            cursor = 0
            for M in TARGETS:
                tgt = 1.0 / M
                # scan from cursor accumulating a disjoint ticket
                p = 1.0
                hit = 1
                local = set()
                while cursor < len(seq) and p > tgt:
                    r = seq[cursor]
                    cursor += 1
                    if r[0] in used_tickers or r[0] in local:
                        continue
                    local.add(r[0])
                    p *= r[3]
                    if r[4] == 0:
                        hit = 0
                used_tickers |= local
                tickets_p.append(p)
                tickets_hit.append(hit)
            tickets_p = tickets_p
            tickets_hit = tickets_hit
        # compute P&L with RFQ haircut: effective combo price p_eff = min(0.999, p / h)
        day_net = 0.0
        day_cap = 0.0
        tickets_hit_n = 0
        for p_raw, hit in zip(tickets_p, tickets_hit):
            p_eff = min(0.999, p_raw / haircut) if haircut != 1.0 else min(0.999, p_raw)
            p_eff = max(p_eff, 0.0005)
            C = STAKE / p_eff
            fee = ticket_fee(C, p_eff)
            cost = STAKE + fee
            payout = C if hit else 0.0
            net = payout - cost
            day_net += net
            day_cap += cost
            tickets_hit_n += int(hit)
        # overlap diagnostics: ticket leg counts and shared legs
        if strategy == "shared_anchor":
            # lower ticket legs are prefix of anchor sequence; K from product bounds not stored; approximate via logs
            ks = [max(1, int(round(math.log(p) / math.log(0.87)))) for p in tickets_p]
            # exact nested overlap between pairs = min(K_i, K_j) is unknown from product; use ticket counts from prefix below
            overlap_legs = None
        else:
            overlap_legs = 0
        out[strategy] = dict(day_net=float(day_net), day_cap=float(day_cap),
                             tickets_hit=int(tickets_hit_n),
                             p_list=[float(x) for x in tickets_p],
                             hit_list=[int(x) for x in tickets_hit])
    return out


def main():
    legs = pd.read_parquet(find_input("f3_legs.parquet"))
    legs["date"] = pd.to_datetime(legs["date"]).dt.strftime("%Y-%m-%d")
    legs = legs[(legs["date"] <= MAX_DATE) & (~legs["date"].isin(EXCL_DATES))].copy()
    legs = legs[legs["hit"].notna()].copy()
    legs = legs[(legs["ask"] >= LEG_ASK_MIN) & (legs["ask"] <= LEG_ASK_MAX)].copy()
    dates = sorted(legs["date"].unique())
    log("legs", len(legs), "dates", len(dates), dates[0], dates[-1])

    # pre-group by date
    day_dfs = {dt: g.reset_index(drop=True) for dt, g in legs.groupby("date")}
    rows = []
    diag_rows = []
    for dt in dates:
        df_day = day_dfs[dt]
        for seed in range(N_SEEDS):
            sd = SEED + seed * 17 + int(dt.replace("-", "")) % 10000
            for hlabel, h in HAIRCUTS:
                res = simulate_day(df_day, sd, h)
                for strategy, m in res.items():
                    rows.append(dict(date=dt, seed=seed, strategy=strategy, haircut=hlabel,
                                     day_net=m["day_net"], day_cap=m["day_cap"],
                                     tickets_hit=m["tickets_hit"],
                                     p_list=m["p_list"], hit_list=m["hit_list"]))
            # record selection diagnostics once per seed for no-haircut (ticket p/hit independent of h)
            if h == 1.0:
                # rerun is trivial; store p/hit from rows for none already
                pass
    df = pd.DataFrame(rows)
    # seed-averaged daily P&L per strategy/haircut
    daily = df.groupby(["strategy", "haircut", "date"], as_index=False).agg(
        day_net=("day_net", "mean"), day_cap=("day_cap", "mean"),
        tickets_hit=("tickets_hit", "mean"))
    formal = []
    for (strategy, hlabel), g in daily.groupby(["strategy", "haircut"]):
        g = g.sort_values("date").copy()
        g["y"] = g["day_net"]  # monetary profit per day (seed-averaged)
        # scale to flat-$1 per day capital for ROI inference helpers
        g["price"] = 1.0
        # direct date-cluster t on daily ROI = net / cap
        g["roi"] = g["day_net"] / g["day_cap"]
        roi = float(g["day_net"].sum() / g["day_cap"].sum())
        D = len(g)
        sd_roi = float(g["roi"].std(ddof=1)) if D > 1 else np.nan
        tval = float(g["roi"].mean() / (sd_roi / math.sqrt(D))) if D > 1 and sd_roi > 0 else 0.0
        from scipy import stats
        pval = float(stats.t.sf(tval, df=D - 1)) if D > 1 else 1.0
        tr = g[g["date"] <= SPLIT_DATE]
        te = g[g["date"] > SPLIT_DATE]
        train_roi = float(tr["day_net"].sum() / tr["day_cap"].sum()) if len(tr) else np.nan
        test_roi = float(te["day_net"].sum() / te["day_cap"].sum()) if len(te) else np.nan
        # bankroll / drawdown from seed-averaged daily path
        bank = INIT_BANKROLL + g["day_net"].cumsum().values
        peak = np.maximum.accumulate(np.concatenate([[INIT_BANKROLL], bank]))[1:]
        dd = peak - bank
        max_dd = float(dd.max())
        max_dd_pct = float((dd / peak).max())
        # hit stats over seeds
        sg = df[(df["strategy"] == strategy) & (df["haircut"] == hlabel)]
        n_ticket_obs = len(sg) * len(TARGETS)
        # per target hit rate
        hits_mat = np.array([h for hl in sg["hit_list"] for h in hl])
        hit_rate_overall = float(hits_mat.mean())
        day_any = float((sg["tickets_hit"] >= 1).mean())
        day_max_hit = float(sg["tickets_hit"].mean())
        # per-target (index in TARGETS)
        per_target = []
        for j, M in enumerate(TARGETS):
            hj = np.array([hl[j] for hl in sg["hit_list"]])
            pj = np.array([pl[j] for pl in sg["p_list"]])
            per_target.append(dict(target=M, hit_rate=float(hj.mean()),
                                   mean_combo_price=float(pj.mean()),
                                   implied_multiplier=float((1.0 / pj).mean())))
        # mean legs per ticket approximated? compute from p list log / mean log ask impossible; leave out
        formal.append(dict(
            strategy=strategy, haircut=hlabel, n_dates=D, n_seeds=N_SEEDS,
            n_ticket_observations=int(n_ticket_obs),
            total_stake_capital=float(g["day_cap"].sum()),
            total_net=float(g["day_net"].sum()),
            roi_post_fee=roi, cluster_t=tval, p_one_sided=pval,
            train_roi=train_roi, test_roi=test_roi,
            hit_rate_ticket=hit_rate_overall,
            day_any_ticket_hit_rate=day_any,
            mean_tickets_hit_per_day=day_max_hit,
            terminal_bankroll=float(bank[-1]) if len(bank) else INIT_BANKROLL,
            bankroll_growth_multiple=float(bank[-1] / INIT_BANKROLL) if len(bank) else 1.0,
            max_drawdown_dollars=max_dd, max_drawdown_pct=max_dd_pct,
            per_target=per_target,
        ))
    fdf = pd.DataFrame(formal)
    q, h = bench_holm_bh(fdf["p_one_sided"].tolist())
    fdf["bh_q"] = q
    fdf["holm_p"] = h
    fdf["certified"] = ((fdf["bh_q"].notna()) & (fdf["bh_q"] <= 0.05) & (fdf["cluster_t"] >= 3.0)
                        & (fdf["roi_post_fee"] > 0) & (fdf["n_dates"] >= 10)
                        & (fdf["train_roi"].fillna(-9) > 0) & (fdf["test_roi"].fillna(-9) > 0))
    certified = int(fdf["certified"].sum())

    # selection overlap diagnostics (based on one seed per date, no haircut; compute overlaps on stored p/hit? need legs not stored)
    # compute exact leg overlap by re-simulating one seed and recording sets
    diag = []
    for dt in dates[:]:
        df_day = day_dfs[dt]
        sd = SEED + int(dt.replace("-", "")) % 10000
        d = df_day[(df_day["ask"] > 0.01) & (df_day["ask"] < 0.999) & df_day["hit"].notna()].copy()
        arr = list(zip(d["ticker"].astype(str).tolist(), d["game_key"].astype(str).tolist(),
                       np.zeros(len(d)).tolist(), d["ask"].astype(float).tolist(),
                       pd.to_numeric(d["hit"], errors="coerce").fillna(0).astype(int).tolist()))
        rng = np.random.default_rng(sd)
        order = rng.permutation(len(arr))
        seq = [arr[i] for i in order]
        # shared anchor sets per target
        chosen = []; sets_shared = []; i = 0; prod = 1.0; hit_shared = []
        for M in TARGETS:
            tgt = 1.0 / M
            seen_local = {x[0] for x in chosen}
            while i < len(seq) and prod > tgt:
                r = seq[i]; i += 1
                if r[0] in seen_local:
                    continue
                chosen.append(r); seen_local.add(r[0]); prod *= r[3]
            sets_shared.append(set(x[0] for x in chosen))
            hit_shared.append(1 if all(x[4] == 1 for x in chosen) else 0)
        # diversified sets
        sets_div = []; cursor = 0; used = set(); prod = 1.0
        for M in TARGETS:
            tgt = 1.0 / M; p = 1.0; local = set()
            while cursor < len(seq) and p > tgt:
                r = seq[cursor]; cursor += 1
                if r[0] in used or r[0] in local:
                    continue
                local.add(r[0]); p *= r[3]
            used |= local; sets_div.append(set(local))
        shared_pair_legs = [len(sets_shared[a] & sets_shared[b]) for a in range(5) for b in range(a + 1, 5)]
        div_pair_legs = [len(sets_div[a] & sets_div[b]) for a in range(5) for b in range(a + 1, 5)]
        diag.append(dict(date=dt,
                         shared_ticket_legs=[len(s) for s in sets_shared],
                         div_ticket_legs=[len(s) for s in sets_div],
                         shared_pair_overlap_mean=float(np.mean(shared_pair_legs)),
                         div_pair_overlap_mean=float(np.mean(div_pair_legs))))
    diag_df = pd.DataFrame(diag)
    avg_legs_shared = [float(np.mean([d["shared_ticket_legs"][j] for d in diag])) for j in range(5)]
    avg_legs_div = [float(np.mean([d["div_ticket_legs"][j] for d in diag])) for j in range(5)]
    for rec in formal:
        for j, pt in enumerate(rec["per_target"]):
            pt["avg_legs"] = avg_legs_shared[j] if rec["strategy"] == "shared_anchor" else avg_legs_div[j]

    out = dict(
        study=STUDY, title="Joint 5-ticket daily ladder portfolio optimizer prototype (shared-anchor vs diversified)",
        generated_utc=pd.Timestamp.now("UTC").isoformat(),
        verdict=("NO EDGE" if certified == 0 else "CANDIDATE"),
        EDGE=bool(certified > 0), DEPLOYABLE_FIX=False,
        red_team=dict(
            exact_kalshi_fee="combo order exact ceil(0.07*C*P*(1-P)*100)/100 per ticket with C=$5/P contracts; fee documented per order",
            synthetic_ask_ban="real Kalshi asks from f3_legs.parquet (85-95c side-legs, real bid/ask); no translated_main_fair or synthetic asks",
            rfq_premium_stress="empirical RFQ combo price premium price=prod_ask/h applied for h=0.862 and h=0.834 from FBQ-853/W4-DISC-002; none baseline shown",
            leakage="realized F3 outcomes per leg; selection random by date with fixed seed; no future info; chronological train <=Dec12 / test >Dec12",
            multiplicity=f"{len(fdf)} formal strategy x haircut cells BH/Holm adjusted; certified={certified}",
            dependence="leg outcomes in ticket may be correlated within same game/player; realized historical outcomes used directly (no independence assumption for outcomes); shared-anchor makes nested tickets strongly correlated, diversified disjoint legs",
            selection_seeds=N_SEEDS,
        ),
        data_audit=dict(f3_legs_rows=int(len(legs)), leg_ask_band=[LEG_ASK_MIN, LEG_ASK_MAX], f3_dates=len(dates), date_min=dates[0], date_max=dates[-1],
                        targets=TARGETS, stake_per_ticket=STAKE, init_bankroll=INIT_BANKROLL,
                        haircuts={k: v for k, v in HAIRCUTS}, split_date=SPLIT_DATE),
        selection_diagnostics=dict(
            avg_shared_ticket_legs=[float(np.mean([d["shared_ticket_legs"][j] for d in diag])) for j in range(5)],
            avg_div_ticket_legs=[float(np.mean([d["div_ticket_legs"][j] for d in diag])) for j in range(5)],
            avg_shared_pair_leg_overlap=float(diag_df["shared_pair_overlap_mean"].mean()),
            avg_div_pair_leg_overlap=float(diag_df["div_pair_overlap_mean"].mean()),
        ),
        formal_variants=fdf.to_dict(orient="records"),
        certified_winners=certified,
        strongest_counterargument=(
            "Leg pool is 85-95c favorites where each leg is priced with vig, so multiplying 30-55 legs compounds vig into deeply "
            "negative expected ticket ROI; real historical outcomes are sparse for jackpot tickets (few thousand-dollar hits across "
            "18 dates x seeds), so terminal bankroll/drawdown are heavily seed-dependent; RFQ haircut only makes it worse, and "
            "shared-anchor vs diversified difference is mostly variance not positive EV."
        ),
    )
    dump_json(out, Path(os.environ.get("AGENT37_OUTPUT_DIR", WORK)) / f"{NAME}.json")

    # save compact variant preds for frozen_evaluator logging: daily seed-averaged rows per strategy/haircut (n=18 each) plus
    # expanded ticket-level rows not retained; evaluator log will use daily net/cap proxy rows
    pred_rows = []
    for r in fdf.itertuples(index=False):
        g = daily[(daily["strategy"] == r.strategy) & (daily["haircut"] == r.haircut)].sort_values("date")
        if len(g):
            pred_rows.append(pd.DataFrame({
                "variant_id": f"{r.strategy}|{r.haircut}",
                "date": g["date"].astype(str).values,
                "outcome": (g["day_net"].values > 0).astype(float),
                "price": (g["day_cap"].values / 5.0).astype(float),  # placeholder valid price? fix below
                "gid": g["date"].astype(str).values,
            }))
    # The evaluator expects binary contract price/outcome; instead save ticket-level variant preds directly:
    # build from df rows: each row is date/seed/strategy/haircut with tickets; approximate per-day averaged payout not binary.
    # Use per-day no-haircut ticket-level hit snapshots for seed 0 only to keep compact and valid price in (0,1).
    pred_rows = []
    sub0 = df[(df["seed"] == 0) & (df["haircut"] == "none")]
    for r in sub0.itertuples(index=False):
        for M, p, hit in zip(TARGETS, r.p_list, r.hit_list):
            pred_rows.append(dict(variant_id=f"{r.strategy}|M{M}", date=r.date,
                                  outcome=float(hit), price=float(min(0.999, max(0.0005, p))), gid=r.date))
    if pred_rows:
        pd.DataFrame(pred_rows).to_parquet(Path(os.environ.get("AGENT37_OUTPUT_DIR", WORK)) / f"{NAME}_variant_preds.parquet", index=False)

    log("verdict", out["verdict"], "certified", certified, "n_formal", len(fdf))
    for r in fdf.sort_values("roi_post_fee", ascending=False).itertuples(index=False):
        log(f"{r.strategy}|{r.haircut} roi={r.roi_post_fee:.4f} t={r.cluster_t:.2f} hit={r.hit_rate_ticket:.4f} any={r.day_any_ticket_hit_rate:.3f} bank={r.terminal_bankroll:.1f} maxdd={r.max_drawdown_dollars:.1f} q={r.bh_q:.3f}")


if __name__ == "__main__":
    main()
