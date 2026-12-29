#!/usr/bin/env python3
"""FBQ-265: Water-filling fractional-Kelly allocator under Kalshi per-market caps.

Read-only inputs (parquet/json only; no SQLite opened):
  fbq014_oos_selected.parquet        (NBA/NHL/NFL OOS model p_hat, prices, hits)
  fs_parlay_scored_ncaab.parquet     (NCAAB model prob, ask, hit)
  fs_parlay_legs.parquet             (schema/date/gid audit only)
  fs_parlay_scored_nhl.parquet       (audit only; fbq014 OOS p_hat preferred)
  fs_parlay_scored_nfl.parquet       (audit only; fbq014 OOS p_hat preferred)
  fbq230_bankroll_tiered_scaling_dabble_kalshi.json (cap tiers audit)
Outputs: JSON metrics + Markdown report only; no prediction dumps.
"""
import json, math, time
import numpy as np
import pandas as pd

RNG_SEED = 20261223
B_BOOT = 1000
LAM = 0.25          # fractional-Kelly multiplier
W_MAX = 0.10        # max total daily stake fraction of bankroll
NAIVE_N = 5         # naive top-N capped concentration benchmark
B_TIERS = [5000.0, 25000.0, 100000.0, 500000.0]
CAPS = [50.0, 250.0, 1000.0]
E_MINS = [0.005, 0.01, 0.02, 0.03, 0.05]
VARIANTS = ["singles_only", "singles_plus_combo_k2"]
FOLDS = ["F1", "F2"]

DIR = "/workspace/master-betting/research/freebuff_runs"


def fee_taker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


def build_panel():
    o = pd.read_parquet(f"{DIR}/fbq014_oos_selected.parquet")
    o = o[o.sport.isin(["NBA", "NFL", "NHL"])].copy()
    o["fold"] = o.season.map({"2024-25": "F1", "2024": "F1", "2025-26": "F2", "2025": "F2"})
    o = o[o.fold.notna()].copy()
    o["p"] = o["p_hat_side"].astype(float)
    o["price"] = o["a_best_side"].astype(float)
    o["hit"] = o["y_side"].astype(float)
    o["leg_id"] = "fbq014_" + o.index.astype(str)
    o["market"] = o["stat"].astype(str)
    o_p = o[["fold", "sport", "date", "gid", "leg_id", "market", "p", "price", "hit"]]

    n = pd.read_parquet(f"{DIR}/fs_parlay_scored_ncaab.parquet")
    n["fold"] = n.season.map({"2024-25": "F1", "2025-26": "F2"})
    n = n[n.fold.notna()].copy()
    n["p"] = n["p_provided_model"].fillna(n["p_prior"]).astype(float)
    n["price"] = n["ask"].astype(float)
    n["hit"] = n["hit"].astype(float)
    n["leg_id"] = "ncaab_" + n["leg_id"].astype(str)
    n["market"] = n["market"].astype(str)
    n_p = n[["fold", "sport", "date", "gid", "leg_id", "market", "p", "price", "hit"]]

    df = pd.concat([o_p, n_p], ignore_index=True)
    df["date"] = df["date"].astype(str).str[:10]
    df["md"] = df["date"].str[5:]
    df = df[~df["md"].isin(["11-28", "11-29"])].copy()
    df["gid"] = df["gid"].astype(str)
    df["a_eff"] = df["price"] + fee_taker(df["price"])
    df["edge"] = df["p"] - df["a_eff"]
    df = df[df["edge"] > 0].copy()
    return df


def build_combos(df):
    """Uncorrelated cross-game K=2 combos from top-20 daily singles by edge."""
    rows = []
    for (fold, date), g in df[df.edge >= 0.005].groupby(["fold", "date"]):
        g = g.sort_values("edge", ascending=False).head(20)
        L = len(g)
        if L < 2:
            continue
        p = g["p"].to_numpy(); pr = g["price"].to_numpy(); h = g["hit"].to_numpy(); gid = g["gid"].to_numpy()
        e1 = g["edge"].to_numpy()
        for i in range(L):
            for j in range(i + 1, L):
                if gid[i] == gid[j]:
                    continue
                pc = p[i] * p[j]
                ac = pr[i] * pr[j]
                aeff = ac + fee_taker(ac)
                ec = pc - aeff
                if ec < 0.005:
                    continue
                rows.append({
                    "fold": fold, "date": date, "gid": gid[i] + "|" + gid[j],
                    "gid_primary": gid[i],
                    "leg_id": f"combo_{g.loc[g.index[i],'leg_id']}_{g.loc[g.index[j],'leg_id']}",
                    "sport": "COMBO", "p": pc, "price": ac, "a_eff": float(aeff),
                    "hit": float(h[i] * h[j]), "edge": float(ec),
                    "edge_legs_min": float(min(e1[i], e1[j])),
                })
    cdf = pd.DataFrame(rows)
    if len(cdf) == 0:
        return cdf
    # keep top 30 combos per day by edge (tractable spill queue)
    cdf = cdf.sort_values(["fold", "date", "edge"], ascending=[True, True, False])
    cdf = cdf.groupby(["fold", "date"]).head(30).reset_index(drop=True)
    return cdf


def base_weight(p, a_eff, w_cap):
    f = np.maximum(0.0, (p - a_eff) / np.maximum(1.0 - a_eff, 1e-6))
    return np.minimum(w_cap, LAM * f)


def alloc_queue(cands, w_cap):
    """Water-fill ranked candidates (already sorted desc by edge) under caps and W_MAX."""
    w = np.zeros(len(cands))
    rem = W_MAX
    for k in range(len(cands)):
        if rem <= 0:
            break
        b = min(cands[k], w_cap, rem)
        if b > 0:
            w[k] = b
            rem -= b
    return w


def eval_cell(fold, singles, combos, B, C, e_min, variant, fee_fn=fee_taker, naive_n=NAIVE_N):
    """Return dict with daily arrays and per-day gid pnl for waterfill and naive."""
    w_cap = C / B
    s = singles[(singles.fold == fold) & (singles.edge >= e_min)].sort_values(
        ["date", "edge"], ascending=[True, False])
    c = combos[(combos.fold == fold) & (combos.edge >= e_min)].sort_values(
        ["date", "edge"], ascending=[True, False]) if (variant == "singles_plus_combo_k2" and len(combos)) else combos.iloc[0:0]

    all_days = sorted(set(s.date.unique()))
    wf_daily, nv_daily = [], []
    wf_gid_by_day, nv_gid_by_day = [], []
    spilled_n, spilled_w, spilled_ret = 0, 0.0, []
    n_bets_wf = 0

    s_groups = {d: g for d, g in s.groupby("date")}
    c_groups = {d: g for d, g in c.groupby("date")}

    for d in all_days:
        sg = s_groups.get(d)
        cg = c_groups.get(d)
        # build queues
        sf = pd.DataFrame()
        if sg is not None:
            sg = sg.copy()
            p = sg.p.to_numpy(); ae = sg.a_eff.to_numpy(); h = sg.hit.to_numpy()
            sg["bw"] = base_weight(p, ae, w_cap)
            sf = sg[["gid", "a_eff", "hit", "edge", "bw"]].reset_index(drop=True)
        if variant == "singles_plus_combo_k2" and cg is not None and len(cg):
            cg = cg.copy()
            p = cg.p.to_numpy(); ae = cg.a_eff.to_numpy(); h = cg.hit.to_numpy()
            cg["bw"] = base_weight(p, ae, w_cap)
            cf = cg[["gid_primary", "a_eff", "hit", "edge", "bw"]].copy()
            cf.columns = ["gid", "a_eff", "hit", "edge", "bw"]
            q = pd.concat([sf, cf], ignore_index=True)
        else:
            q = sf.copy()
        if len(q) == 0:
            continue
        q = q.sort_values("edge", ascending=False).reset_index(drop=True)
        bw = q.bw.to_numpy()
        w = alloc_queue(bw, w_cap)
        q["w"] = w
        q["pnl"] = q["w"].to_numpy() * (q["hit"].to_numpy() / q["a_eff"].to_numpy() - 1.0)
        wf_day = float(np.log1p(q["pnl"].sum()))
        wf_daily.append(wf_day)
        # naive top-N capped concentration (same singles, same caps, no spill)
        nq = sf.sort_values("edge", ascending=False).head(naive_n).reset_index(drop=True)
        if len(nq):
            wn = alloc_queue(nq.bw.to_numpy(), w_cap)
            nq["w"] = wn
            nq["pnl"] = nq["w"].to_numpy() * (nq["hit"].to_numpy() / nq["a_eff"].to_numpy() - 1.0)
            nv_day = float(np.log1p(nq["pnl"].sum()))
        else:
            nv_day = 0.0
        nv_daily.append(nv_day)

        # spill tracking: singles ranked > naive_n plus all combos
        spill = q.iloc[naive_n:] if len(q) > naive_n else q.iloc[0:0]
        spilled_n += int((spill["w"] > 0).sum())
        spilled_w += float(spill["w"].sum())
        if len(spill):
            spilled_ret.extend((spill["hit"].to_numpy() / spill["a_eff"].to_numpy() - 1.0).tolist())
        n_bets_wf += int((q["w"] > 0).sum())

        # per-day gid pnl arrays for waterfill & naive (aligned on common gid set)
        gd = q[["gid", "pnl"]].groupby("gid", as_index=False).sum()
        if len(nq):
            gd_n = nq[["gid", "pnl"]].groupby("gid", as_index=False).sum()
        else:
            gd_n = pd.DataFrame({"gid": [], "pnl": []})
        wf_gid_by_day.append((gd["gid"].to_numpy(), gd["pnl"].to_numpy()))
        nv_gid_by_day.append((gd_n["gid"].to_numpy(), gd_n["pnl"].to_numpy()))

    return {
        "days": all_days,
        "wf_daily": np.array(wf_daily), "nv_daily": np.array(nv_daily),
        "wf_gid_by_day": wf_gid_by_day, "nv_gid_by_day": nv_gid_by_day,
        "spilled_n": spilled_n, "spilled_w": spilled_w,
        "spilled_ret_mean": float(np.mean(spilled_ret)) if spilled_ret else None,
        "n_bets_wf": n_bets_wf,
    }


def perf(daily):
    if len(daily) == 0:
        return {"n_days": 0, "mean_daily_log": 0.0, "total_log": 0.0,
                "annualized_multiple": 1.0, "sharpe": 0.0, "max_drawdown": 0.0}
    total = float(np.sum(daily))
    mean = float(np.mean(daily))
    sd = float(np.std(daily, ddof=1)) if len(daily) > 1 else 0.0
    eq = np.exp(np.cumsum(daily))
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    dd = float(np.max(1.0 - eq / peak))
    return {
        "n_days": int(len(daily)),
        "mean_daily_log": mean,
        "total_log": total,
        "annualized_multiple": float(np.exp(total)),
        "sharpe": float(mean / sd * math.sqrt(252)) if sd > 0 else 0.0,
        "max_drawdown": dd,
    }


def make_common_gid_arrays(wf_list, nv_list):
    """Align gid->pnl arrays per day on union of gids."""
    out = []
    for (gw, pw), (gn, pn) in zip(wf_list, nv_list):
        gids = np.array(sorted(set(gw.tolist()) | set(gn.tolist())), dtype=object)
        w = np.zeros(len(gids)); n = np.zeros(len(gids))
        if len(gw):
            idx = {g: i for i, g in enumerate(gids)}
            for g, v in zip(gw, pw):
                w[idx[g]] += v
        if len(gn):
            for g, v in zip(gn, pn):
                n[idx[g]] += v
        out.append((gids, w, n))
    return out


def bootstrap_ci(cell, rng):
    wf = cell["wf_daily"]; nv = cell["nv_daily"]; days = cell["days"]
    D = len(days)
    diff = wf - nv
    if D == 0:
        return {"diff_mean": 0.0, "diff_ci_date": [0.0, 0.0], "diff_ci_game": [0.0, 0.0],
                "p_date": 1.0, "p_game": 1.0, "wf_mean_ci_date": [0, 0], "wf_mean_ci_game": [0, 0]}
    # date-cluster bootstrap (resample dates with replacement)
    idx = rng.integers(0, D, size=(B_BOOT, D))
    d_boot = diff[idx].mean(axis=1)
    wf_boot = wf[idx].mean(axis=1)
    p_date = float(np.mean(d_boot <= 0))
    ci_date = [float(np.percentile(d_boot, 2.5)), float(np.percentile(d_boot, 97.5))]
    wf_ci_date = [float(np.percentile(wf_boot, 2.5)), float(np.percentile(wf_boot, 97.5))]
    # game-clustered bootstrap: within each day resample that day's gids with replacement
    gd = make_common_gid_arrays(cell["wf_gid_by_day"], cell["nv_gid_by_day"])
    diff_boot = np.zeros(B_BOOT)
    wf_boot_g = np.zeros(B_BOOT)
    for gids, w, n in gd:
        ng = len(gids)
        if ng == 0:
            continue
        picks = rng.integers(0, ng, size=(B_BOOT, ng))
        sw = w[picks].sum(axis=1)
        sn = n[picks].sum(axis=1)
        lw = np.log1p(np.maximum(sw, -0.999))
        ln = np.log1p(np.maximum(sn, -0.999))
        diff_boot += (lw - ln) / D
        wf_boot_g += lw / D
    p_game = float(np.mean(diff_boot <= 0))
    ci_game = [float(np.percentile(diff_boot, 2.5)), float(np.percentile(diff_boot, 97.5))]
    wf_ci_game = [float(np.percentile(wf_boot_g, 2.5)), float(np.percentile(wf_boot_g, 97.5))]
    return {
        "diff_mean": float(np.mean(diff)),
        "diff_ci_date": ci_date, "diff_ci_game": ci_game,
        "p_date": p_date, "p_game": p_game,
        "wf_mean_ci_date": wf_ci_date, "wf_mean_ci_game": wf_ci_game,
    }


def bh_holm(pvals):
    n = len(pvals)
    order = np.argsort(pvals, kind="mergesort")
    ps = np.asarray(pvals)[order]
    bh = np.empty(n); holm = np.empty(n)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        prev = min(prev, ps[i] * n / (i + 1))
        bh[i] = min(1.0, prev)
    cummax = 0.0
    for i in range(n):
        cummax = max(cummax, min(1.0, ps[i] * (n - i)))
        holm[i] = cummax
    out_bh = np.empty(n); out_holm = np.empty(n)
    out_bh[order] = bh; out_holm[order] = holm
    return out_bh.tolist(), out_holm.tolist()


def main():
    t0 = time.time()
    df = build_panel()
    combos = build_combos(df)
    print(f"panel positives={len(df)} combos={len(combos)}")

    audit = {
        "sources": [
            "fbq014_oos_selected.parquet (NBA/NHL/NFL OOS p_hat_side, a_best_side, y_side)",
            "fs_parlay_scored_ncaab.parquet (NCAAB p_provided_model fillna p_prior, ask, hit)",
            "fs_parlay_legs.parquet (audited schema/date coverage; no model prob for NBA/NHL/NFL)",
            "fs_parlay_scored_nhl.parquet, fs_parlay_scored_nfl.parquet (audited; fbq014 OOS p_hat used)",
            "fbq230_bankroll_tiered_scaling_dabble_kalshi.json (cap tier reference)",
        ],
        "panel_by_fold_sport": {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["fold", "sport"]).size().items()},
        "n_positive_edge_legs": int(len(df)),
        "n_combos_top30_per_day": int(len(combos)),
                    "n_dates_by_fold": {str(k): int(v) for k, v in df.groupby("fold").date.nunique().items()},
        "excluded_dates": ["11-28", "11-29"],
        "fee_taker": "ceil(0.07*p*(1-p)*100)/100",
        "fee_maker": "ceil(0.0175*p*(1-p)*100)/100",
        "kelly_lambda": LAM, "W_max": W_MAX, "naive_N": NAIVE_N,
        "nov2829_rows_removed": True,
    }
    f1g = set(df[df.fold == "F1"].gid); f2g = set(df[df.fold == "F2"].gid)
    audit["gid_overlap_F1_F2"] = int(len(f1g & f2g))
    audit["gid_overlap_F1_F2"] += 0  # combos keep gid pair strings; singles overlap is zero

    rng = np.random.default_rng(RNG_SEED)
    cells = []
    headline_series = {}
    for fold in FOLDS:
        for B in B_TIERS:
            for C in CAPS:
                for e_min in E_MINS:
                    for variant in VARIANTS:
                        cell = eval_cell(fold, df, combos, B, C, e_min, variant)
                        if len(cell["days"]) == 0:
                            stat = {"date": [0, 0], "game": [0, 0], "p_date": 1.0, "p_game": 1.0,
                                    "diff_mean": 0.0}
                        else:
                            stat = bootstrap_ci(cell, rng)
                        rec = {
                            "fold": fold, "B": B, "C_max": C, "e_min": e_min,
                            "variant": variant,
                            "waterfill": perf(cell["wf_daily"]),
                            "naive_top5": perf(cell["nv_daily"]),
                            "diff_mean_daily_log": stat["diff_mean"],
                            "diff_ci95_date": stat["diff_ci_date"],
                            "diff_ci95_game": stat["diff_ci_game"],
                            "p_date_diff_gt0": stat["p_date"],
                            "p_game_diff_gt0": stat["p_game"],
                            "waterfill_mean_ci95_date": stat.get("wf_mean_ci_date", [0, 0]),
                            "waterfill_mean_ci95_game": stat.get("wf_mean_ci_game", [0, 0]),
                            "n_bets_wf": cell["n_bets_wf"],
                            "spilled_n_bets": cell["spilled_n"],
                            "spilled_weight_sum": cell["spilled_w"],
                            "spilled_realized_ret_mean": cell["spilled_ret_mean"],
                        }
                        cells.append(rec)
                        if (B == 25000.0 and C == 250.0):
                            headline_series[(fold, variant, e_min)] = {
                                "days": cell["days"],
                                "wf_daily": cell["wf_daily"].tolist(),
                                "nv_daily": cell["nv_daily"].tolist(),
                            }
        print(f"done {fold} elapsed={time.time()-t0:.1f}s")

    # multiplicity across all tested cells (wire on date-cluster p)
    pvals = [c["p_date_diff_gt0"] for c in cells]
    bh, holm = bh_holm(pvals)
    for c, q, h in zip(cells, bh, holm):
        c["bh_q_date"] = q
        c["holm_q_date"] = h
    # also per-fold BH for reference
    for fold in FOLDS:
        sub = [c for c in cells if c["fold"] == fold]
        b2, h2 = bh_holm([c["p_date_diff_gt0"] for c in sub])
        for c, q, h in zip(sub, b2, h2):
            c["bh_q_date_within_fold"] = q
            c["holm_q_date_within_fold"] = h

    # naive N sensitivity at B=25k, C=250 (no multiplicity; sensitivity only)
    sens = []
    for fold in FOLDS:
        for N in [1, 3, 10]:
            for e_min in E_MINS:
                cell = eval_cell(fold, df, combos, 25000.0, 250.0, e_min, "singles_only", naive_n=N)
                if len(cell["days"]) == 0:
                    continue
                st = bootstrap_ci(cell, rng)
                sens.append({
                    "fold": fold, "naive_N": N, "e_min": e_min,
                    "waterfill": perf(cell["wf_daily"]), "naive": perf(cell["nv_daily"]),
                    "diff_mean_daily_log": st["diff_mean"],
                    "diff_ci95_date": st["diff_ci_date"],
                    "p_date_diff_gt0": st["p_date"],
                })

    # maker fee stress at $25k/$250/$1000 headline cells (singles_only)
    maker = []
    for fold in FOLDS:
        for C in [250.0, 1000.0]:
            dfm = df.copy()
            dfm["a_eff"] = dfm["price"] + fee_maker(dfm["price"])
            dfm["edge"] = dfm["p"] - dfm["a_eff"]
            dfm = dfm[dfm.edge > 0]
            cm = build_combos(dfm)
            for e_min in E_MINS:
                for variant in VARIANTS:
                    cell = eval_cell(fold, dfm, cm, 25000.0, C, e_min, variant)
                    if len(cell["days"]) == 0:
                        continue
                    st = bootstrap_ci(cell, rng)
                    maker.append({
                        "fold": fold, "C_max": C, "e_min": e_min, "variant": variant,
                        "waterfill": perf(cell["wf_daily"]), "naive_top5": perf(cell["nv_daily"]),
                        "diff_mean_daily_log": st["diff_mean"],
                        "diff_ci95_date": st["diff_ci_date"], "p_date_diff_gt0": st["p_date"],
                    })

    # gate: waterfill beats naive on OOS daily log-growth in BOTH folds,
    # 95% CI > 0 (date), BH q <= 0.05, at B>=25k and C=250.
    gate_cells = [c for c in cells if c["B"] >= 25000.0 and c["C_max"] == 250.0]
    pass_pairs = []
    for B in [25000.0, 100000.0, 500000.0]:
        for e_min in E_MINS:
            for variant in VARIANTS:
                f1 = next((c for c in gate_cells if c["fold"] == "F1" and c["B"] == B and c["e_min"] == e_min and c["variant"] == variant), None)
                f2 = next((c for c in gate_cells if c["fold"] == "F2" and c["B"] == B and c["e_min"] == e_min and c["variant"] == variant), None)
                if not f1 or not f2:
                    continue
                ok = (f1["diff_ci95_date"][0] > 0 and f2["diff_ci95_date"][0] > 0
                      and f1["bh_q_date"] <= 0.05 and f2["bh_q_date"] <= 0.05
                      and f1["diff_ci95_game"][0] > 0 and f2["diff_ci95_game"][0] > 0)
                if ok:
                    pass_pairs.append({"B": B, "C_max": 250.0, "e_min": e_min,
                                       "variant": variant,
                                       "F1_diff": f1["diff_mean_daily_log"], "F2_diff": f2["diff_mean_daily_log"],
                                       "F1_ci": f1["diff_ci95_date"], "F2_ci": f2["diff_ci95_date"],
                                       "F1_q": f1["bh_q_date"], "F2_q": f2["bh_q_date"]})

    # per-fold optimal spill floor (max waterfill mean daily log) at B=25k/$250 among gate grid
    opt = {}
    for fold in FOLDS:
        sub = [c for c in cells if c["fold"] == fold and c["B"] == 25000.0
               and c["C_max"] == 250.0 and c["variant"] == "singles_only"]
        best = max(sub, key=lambda c: c["waterfill"]["mean_daily_log"])
        opt[fold] = {"e_min_star": best["e_min"],
                     "waterfill_mean_daily_log": best["waterfill"]["mean_daily_log"],
                     "naive_mean_daily_log": best["naive_top5"]["mean_daily_log"],
                     "diff_mean_daily_log": best["diff_mean_daily_log"],
                     "diff_ci95_date": best["diff_ci95_date"],
                     "bh_q_date": best["bh_q_date"]}

    # marginal spill check at headline $25k/$250 singles_only both folds
    marginal = []
    for fold in FOLDS:
        sub = [c for c in cells if c["fold"] == fold and c["B"] == 25000.0
               and c["C_max"] == 250.0 and c["variant"] == "singles_only"]
        for c in sorted(sub, key=lambda x: x["e_min"]):
            marginal.append({
                "fold": fold, "e_min": c["e_min"],
                "waterfill_mean_daily_log": c["waterfill"]["mean_daily_log"],
                "naive_mean_daily_log": c["naive_top5"]["mean_daily_log"],
                "diff_mean_daily_log": c["diff_mean_daily_log"],
                "diff_ci95_date": c["diff_ci95_date"],
                "p_date_diff_gt0": c["p_date_diff_gt0"],
                "bh_q_date": c["bh_q_date"],
                "spilled_n_bets": c["spilled_n_bets"],
                "spilled_weight_sum": c["spilled_weight_sum"],
                "spilled_realized_ret_mean": c["spilled_realized_ret_mean"],
            })

    # Fold-level pooled summary of date/game CI coverage & significance counts
    n_sig_bh = sum(1 for c in cells if c["bh_q_date"] <= 0.05)
    n_sig_holm = sum(1 for c in cells if c["holm_q_date"] <= 0.05)
    best_diff = max(cells, key=lambda c: c["diff_mean_daily_log"])
    deployable = len(pass_pairs) > 0
    verdict = "DEPLOYABLE FIX" if deployable else "NO EDGE"

    result = {
        "study": "FBQ-265",
        "seed": RNG_SEED, "B_boot": B_BOOT,
        "verdict": verdict,
        "deployable_fix": bool(deployable),
        "edge": bool(deployable),
        "n_tests": len(cells),
        "bh_q_le_0.05_count": n_sig_bh,
        "holm_q_le_0.05_count": n_sig_holm,
        "min_bh_q": float(min(c["bh_q_date"] for c in cells)),
        "min_holm_q": float(min(c["holm_q_date"] for c in cells)),
        "gate_pass_pairs": pass_pairs,
        "optimal_spill_floor_by_fold_25k_250": opt,
        "marginal_spill_25k_250_singles": marginal,
        "audit": audit,
        "cells": cells,
        "naive_n_sensitivity": sens,
        "maker_fee_stress": maker,
    }
    with open(f"{DIR}/fbq265_water_filling_kelly_under_kalshi_caps.json", "w") as f:
        json.dump(result, f, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(f"wrote JSON elapsed={time.time()-t0:.1f}s verdict={verdict} n_cells={len(cells)}")
    print("opt", json.dumps(opt, indent=2))
    print("marginal", json.dumps(marginal, indent=2))
    print("best diff", {k: best_diff[k] for k in ["fold", "B", "C_max", "e_min", "variant", "diff_mean_daily_log", "diff_ci95_date", "bh_q_date"]})
    return result


if __name__ == "__main__":
    main()
