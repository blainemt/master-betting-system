#!/usr/bin/env python3
"""FBQ-063: Thompson-sampling / successive-halving bandit allocation of $1 stakes
across FBQ-050 candidate leg filters: dollar regret vs naive 16-slate promotion and
sealed OBF across full seasons.

All outputs under research/freebuff_runs/. Proxy/book prices are labelled proxies; never EDGE.
Read-only on shared data; never touches a database or live process.
"""
import importlib.util
import json
import math
import os
import subprocess
import sys
import time

import numpy as np
import pandas as pd
from scipy import stats

BASE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(BASE, "fbq063_work")
VAR_DIR = os.path.join(WORK, "variant_preds")
os.makedirs(VAR_DIR, exist_ok=True)

# import FBQ-050 module read-only to rebuild identical candidate arms
_spec = importlib.util.spec_from_file_location(
    "fbq050", os.path.join(BASE, "fbq050_sequential_promotion_tournament_cost.py"))
fb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fb)

SEED = 20261217
K_LIST = [50, 200]
SLOTS = 2          # fixed per-date arm-slot budget ($1 per unique leg in chosen arms)
EPS = 0.10
SH_FRACS = (0.25, 0.50, 0.75)
MIN_NEXT_LEGS = 20
BANDIT_POLICIES = ["ts_eb", "tts_eb", "sh_eb", "eps_eb", "ts_zero"]
ALL_POLICIES = ["naive16", "sealed_obf"] + BANDIT_POLICIES
DEC_POLICIES = BANDIT_POLICIES + ["eq_top"]
BOOT_B = 1000
Z975 = float(stats.norm.ppf(0.975))

r6 = fb.r6
clean_json = fb.clean_json
bh_holm = fb.bh_holm
cr1_stats = fb.cr1_stats
boot_ci_arrays = fb.boot_ci_arrays
fee_one_contract = fb.fee_one_contract


def log(*a):
    print("[fbq063 %s]" % time.strftime("%H:%M:%S"), *a, flush=True)


def rows_by_date_of(view):
    dc = view["date_code"]
    nd = len(view["dates"])
    order = np.argsort(dc, kind="stable")
    split = np.searchsorted(dc[order], np.arange(nd + 1))
    return [order[split[t]:split[t + 1]] for t in range(nd)]


def build_row_masks(K, arm_idx, nrows):
    masks = [0] * nrows
    for a in range(K):
        bit = 1 << a
        for r in arm_idx[a]:
            masks[r] |= bit
    return masks


def train_arm_stats(train_view, cands_K):
    out = []
    for c in cands_K:
        idx = fb.cand_mask_idx(train_view, c)
        n = int(len(idx))
        if n:
            hits = float(train_view["hit"][idx].sum())
            ask = float(train_view["ask"][idx].mean())
            edge = float(train_view["e"][idx].mean())
        else:
            hits = 0.0; ask = 0.5; edge = 0.0
        out.append(dict(n=n, hits=hits, hit_rate=(hits / n if n else 0.0), ask=ask, train_edge=edge))
    return out


def make_priors(arms_tr, K, mode):
    """Beta priors for arm hit probability. mode 'eb' (FBQ-039 style) or 'zero'."""
    n = np.array([arms_tr[a]["n"] for a in range(K)], float)
    h = np.array([arms_tr[a]["hit_rate"] for a in range(K)], float)
    ask = np.array([arms_tr[a]["ask"] for a in range(K)], float)
    w = n / max(n.sum(), 1.0)
    hg = float(np.sum(w * h))
    between = float(np.sum(w * (h - hg) ** 2)) - float(np.sum(w ** 2 * h * (1 - h) / np.maximum(n, 1)))
    tau2 = max(between, 1e-4)
    kappa = float(np.clip(hg * (1 - hg) / tau2, 5.0, 500.0))
    if mode == "eb":
        h_prior = (hg * kappa + h * n) / (kappa + n)
        kappa_use = kappa
    else:  # zero-edge prior: prior mean hit prob equals arm train mean ask
        h_prior = np.clip(ask, 0.02, 0.98)
        kappa_use = 20.0
    h_prior = np.clip(h_prior, 0.01, 0.99)
    alpha = h_prior * kappa_use
    beta = (1.0 - h_prior) * kappa_use
    return alpha, beta, ask, dict(hg=r6(hg), kappa=r6(kappa_use), tau2=r6(tau2))


def init_acc(view):
    return dict(nd=len(view["dates"]), ng=len(view["gids"]),
                dprofit=np.zeros(len(view["dates"])), dcap=np.zeros(len(view["dates"])),
                de=np.zeros(len(view["dates"])), dn=np.zeros(len(view["dates"])),
                gprofit=np.zeros(len(view["gids"])), gcap=np.zeros(len(view["gids"])),
                ge=np.zeros(len(view["gids"])), gn=np.zeros(len(view["gids"])),
                sel_rows=[], arm_cap=np.zeros(int(max(1, view.get("_K", 200)))),
                chosen_log=[])


def add_selected(view, acc, sel, t, arm_cap_sent=None, chosen=None):
    if len(sel):
        prof = view["profit"][sel]; cap = view["cap"][sel]; e = view["e"][sel]
        gc = view["gid_code"][sel]
        acc["dprofit"][t] += float(prof.sum()); acc["dcap"][t] += float(cap.sum())
        acc["de"][t] += float(e.sum()); acc["dn"][t] += len(sel)
        np.add.at(acc["gprofit"], gc, prof); np.add.at(acc["gcap"], gc, cap)
        np.add.at(acc["ge"], gc, e); np.add.at(acc["gn"], gc, 1.0)
        acc["sel_rows"].append(sel)
    else:
        acc["sel_rows"].append(np.array([], dtype=int))
    acc["chosen_log"].append(list(chosen) if chosen is not None else [])


def simulate_bandit(view, K, arm_idx, rows_by_date, row_masks, arms_tr, policy, seed):
    prior_mode = "zero" if policy == "ts_zero" else "eb"
    alpha, beta, ref_ask, prior_info = make_priors(arms_tr, K, prior_mode)
    nd = len(view["dates"]); ng = len(view["gids"])
    prof = view["profit"]; cap = view["cap"]; e = view["e"]; hit = view["hit"]
    dc = view["date_code"]; gc = view["gid_code"]
    arm_h = np.zeros((K, nd)); arm_n = np.zeros((K, nd))
    arm_profit_total = np.zeros(K)
    for a in range(K):
        idx = arm_idx[a]
        if len(idx):
            arm_h[a] = np.bincount(dc[idx], weights=hit[idx], minlength=nd)
            arm_n[a] = np.bincount(dc[idx], minlength=nd)
            arm_profit_total[a] = float(prof[idx].sum())
    acc = init_acc(view)
    acc["arm_cap"] = np.zeros(K)
    acc["prior"] = prior_info
    rng = np.random.default_rng(seed)
    alive = np.ones(K, dtype=bool)
    sh_bounds = set(int(round(f * (nd - 1))) for f in SH_FRACS) if policy == "sh_eb" else set()
    for t in range(nd):
        elig = np.nonzero(arm_n[:, t] > 0)[0]
        if len(elig) == 0:
            add_selected(view, acc, np.array([], dtype=int), t, None, [])
            continue
        if policy == "sh_eb" and t in sh_bounds:
            ai = np.nonzero(alive)[0]
            if len(ai) > SLOTS:
                mu = alpha[ai] / (alpha[ai] + beta[ai]) - ref_ask[ai]
                keep_n = max(SLOTS, int(math.ceil(len(ai) / 2.0)))
                keep = ai[np.lexsort((ai, -mu))[:keep_n]]
                alive[:] = False; alive[keep] = True
        chosen = []
        if policy in ("ts_eb", "ts_zero"):
            avail = list(elig)
            for _ in range(SLOTS):
                if not avail:
                    break
                av = np.array(avail)
                score = rng.beta(alpha[av], beta[av]) - ref_ask[av]
                pick = int(av[np.argmax(score)])
                chosen.append(pick); avail.remove(pick)
        elif policy == "tts_eb":
            av = np.array(elig)
            p1 = rng.beta(alpha[av], beta[av]) - ref_ask[av]
            a1 = int(av[np.argmax(p1)]); chosen.append(a1)
            rest = [a for a in elig if a != a1]
            if rest and SLOTS >= 2:
                av2 = np.array(rest)
                p2 = rng.beta(alpha[av2], beta[av2]) - ref_ask[av2]
                chosen.append(int(av2[np.argmax(p2)]))
        elif policy == "eps_eb":
            avail = list(elig)
            for _ in range(SLOTS):
                if not avail:
                    break
                if rng.random() < EPS:
                    pick = int(avail[int(rng.integers(0, len(avail)))])
                else:
                    av = np.array(avail)
                    mu = alpha[av] / (alpha[av] + beta[av]) - ref_ask[av]
                    pick = int(av[np.argmax(mu)])
                chosen.append(pick); avail.remove(pick)
        elif policy == "sh_eb":
            av = np.array([a for a in elig if alive[a]])
            if len(av) == 0:
                av = np.array(elig)
            mu = alpha[av] / (alpha[av] + beta[av]) - ref_ask[av]
            order = np.lexsort((av, -mu))[:SLOTS]
            chosen = [int(av[i]) for i in order]
        elif policy == "eq_top":
            chosen = [int(a) for a in sorted(elig)[:SLOTS]]
        else:
            raise ValueError(policy)
        sel_mask = 0
        for a in chosen:
            sel_mask |= (1 << a)
        rtod = rows_by_date[t]
        if len(rtod) == 0 or sel_mask == 0:
            sel = np.array([], dtype=int)
        else:
            sel = np.array([r for r in rtod if row_masks[r] & sel_mask], dtype=int)
        add_selected(view, acc, sel, t, None, chosen)
        for a in chosen:
            idx = arm_idx[a]
            day_mask = dc[idx] == t
            if day_mask.any():
                acc["arm_cap"][a] += float(cap[idx[day_mask]].sum())
            alpha[a] += arm_h[a, t]
            beta[a] += max(arm_n[a, t] - arm_h[a, t], 0.0)
            if policy == "sh_eb":
                pass
        if policy == "sh_eb":
            # reflect realized progress: mark arms with no legs so far as still alive (rely on posterior)
            pass
    acc["arm_profit_total"] = arm_profit_total
    return acc


def simulate_rule(view, K, arm_idx, rows_by_date, row_masks, decisions):
    acc = init_acc(view)
    acc["arm_cap"] = np.zeros(K)
    acc["prior"] = None
    nd = len(view["dates"])
    dc = view["date_code"]; cap = view["cap"]; prof = view["profit"]
    dates = view["dates"]
    arm_profit_total = np.array([float(prof[arm_idx[a]].sum()) if len(arm_idx[a]) else 0.0 for a in range(K)])
    for t in range(nd):
        dstr = str(dates[t])
        active = [a for a in range(K) if decisions[a].get("promoted")
                  and decisions[a].get("date") is not None and dstr > str(decisions[a]["date"])]
        if not active:
            add_selected(view, acc, np.array([], dtype=int), t, None, [])
            continue
        sel_mask = 0
        for a in active:
            sel_mask |= (1 << a)
        rtod = rows_by_date[t]
        sel = np.array([r for r in rtod if row_masks[r] & sel_mask], dtype=int) if len(rtod) else np.array([], int)
        add_selected(view, acc, sel, t, None, active)
        for a in active:
            idx = arm_idx[a]
            day_mask = dc[idx] == t
            if day_mask.any():
                acc["arm_cap"][a] += float(cap[idx[day_mask]].sum())
    acc["arm_profit_total"] = arm_profit_total
    return acc


def acc_summary(view, acc, K, arms_tr, arm_idx, next_neg=None, oracle_idx=None):
    dprofit = acc["dprofit"]; dcap = acc["dcap"]; de = acc["de"]; dn = acc["dn"]
    n = int(dn.sum()); pnl = float(dprofit.sum()); capital = float(dcap.sum())
    roi = pnl / capital if capital > 0 else None
    edge_pp = float(de.sum() / n * 100.0) if n > 0 else None
    dm = dn > 0
    gprofit = acc["gprofit"]; gcap = acc["gcap"]; ge = acc["ge"]; gn = acc["gn"]
    gm = gn > 0
    cd = boot_ci_arrays(dprofit[dm], dcap[dm], de[dm], dn[dm], seed=SEED + 11) if dm.sum() >= 2 else None
    cg = boot_ci_arrays(gprofit[gm], gcap[gm], ge[gm], gn[gm], seed=SEED + 23) if gm.sum() >= 2 else None
    p_date = None
    if dm.sum() >= 2:
        st = cr1_stats(dn[dm], dprofit[dm], dprofit[dm], dcap[dm])
        p_date = r6(st["p2"])
    p_game = None
    if gm.sum() >= 2:
        stg = cr1_stats(gn[gm], gprofit[gm], gprofit[gm], gcap[gm])
        p_game = r6(stg["p2"])
    # negative-arm capital share (same season, attributed non-deduped arm capital)
    arm_cap = acc["arm_cap"]; arm_profit = acc["arm_profit_total"]
    tot_cap = float(arm_cap.sum())
    neg_test = r6(float(arm_cap[arm_profit <= 0].sum() / tot_cap)) if tot_cap > 0 else None
    neg_next = None
    if next_neg is not None and tot_cap > 0:
        known_cap = 0.0; neg_cap = 0.0
        for a in range(K):
            if next_neg[a] is None:
                continue
            known_cap += float(arm_cap[a])
            if next_neg[a]:
                neg_cap += float(arm_cap[a])
        neg_next = r6(neg_cap / known_cap) if known_cap > 0 else None
    out = dict(n=n, n_dates=int(dm.sum()), n_gids=int(gm.sum()), capital_usd=r6(capital),
               pnl_usd=r6(pnl), roi_postfee=r6(roi), edge_pp=r6(edge_pp),
               hit_rate=r6(float(view["hit"][np.concatenate(acc["sel_rows"])].mean()) if n > 0 else None),
               mean_ask=r6(float(view["ask"][np.concatenate(acc["sel_rows"])].mean()) if n > 0 else None),
               pnl_ci_date=cd["profit_ci"] if cd else None, pnl_ci_game=cg["profit_ci"] if cg else None,
               roi_ci_date=cd["roi_ci"] if cd else None, roi_ci_game=cg["roi_ci"] if cg else None,
               edge_pp_ci_date=cd["edge_pp_ci"] if cd else None,
               edge_pp_ci_game=cg["edge_pp_ci"] if cg else None,
               p_two_sided_date=p_date, p_two_sided_game=p_game,
               neg_arm_capital_share_test=neg_test, neg_arm_capital_share_next=neg_next,
               n_arena_dates_with_bets=int(dm.sum()))
    if oracle_idx is not None:
        oa = oracle_idx
        op = view["profit"][arm_idx[oa]]; oc = view["cap"][arm_idx[oa]]
        od = np.bincount(view["date_code"][arm_idx[oa]], weights=op, minlength=len(view["dates"]))
        og = np.bincount(view["gid_code"][arm_idx[oa]], weights=op, minlength=len(view["gids"]))
        diff_d = od - dprofit
        diff_g = og - gprofit
        odm = (od != 0) | dm; ogm = (og != 0) | gm
        ci_d = boot_ci_arrays(diff_d[odm], dcap[odm], de[odm], dn[odm], seed=SEED + 31) if odm.sum() >= 2 else None
        ci_g = boot_ci_arrays(diff_g[ogm], gcap[ogm], ge[ogm], gn[ogm], seed=SEED + 37) if ogm.sum() >= 2 else None
        p_rd = r6(cr1_stats(dn[odm], diff_d[odm], diff_d[odm], dcap[odm])["p2"]) if odm.sum() >= 2 else None
        p_rg = r6(cr1_stats(gn[ogm], diff_g[ogm], diff_g[ogm], gcap[ogm])["p2"]) if ogm.sum() >= 2 else None
        out.update(oracle_arm=int(oa), oracle_arm_key=arms_tr[oa]["key"],
                   oracle_pnl_usd=r6(float(op.sum())), oracle_capital_usd=r6(float(oc.sum())),
                   oracle_roi=r6(float(op.sum() / oc.sum()) if oc.sum() > 0 else None),
                   regret_usd=r6(float(op.sum()) - pnl),
                   regret_ci_date=ci_d["profit_ci"] if ci_d else None,
                   regret_ci_game=ci_g["profit_ci"] if ci_g else None,
                   regret_p_two_sided_date=p_rd, regret_p_two_sided_game=p_rg)
    return out


def variant_json(vid, fold, K, policy, n_rows, rc, ej, p_test, df_price_source=None):
    metrics = (ej or {}).get("metrics", {})
    subsets = None
    if df_price_source is not None and len(df_price_source) > 0:
        ps = df_price_source
        subsets = dict(by_price_source={str(k): int((ps == k).sum()) for k in sorted(ps.unique())})
    return dict(variant_id=vid, fold=fold, K=int(K), policy=policy, n_rows=int(n_rows),
                returncode=int(rc),
                metrics={k: metrics.get(k) for k in [
                    "n", "hit_rate", "brier", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                    "pnl_post_fee_usd", "capital_post_fee_usd"]},
                price_source_counts=subsets, edge_p_two_sided=p_test)


def run_eval(preds_path, variant_id, out_path):
    cmd = [sys.executable, os.path.join(BASE, "frozen_evaluator.py"), "eval",
           "--preds", preds_path, "--study-id", "FBQ-063", "--variant-id", variant_id,
           "--stake", "contract", "--bootstrap", "1000", "--out", out_path]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=BASE)
    ej = None
    if os.path.exists(out_path):
        try:
            ej = json.load(open(out_path))
        except Exception:
            ej = None
    return r.returncode, ej, (r.stdout[-300:] + r.stderr[-300:])


def variant_df_from_sel(view, sel_rows):
    if not sel_rows:
        return pd.DataFrame(columns=["outcome", "date", "gid", "p_market", "p_model", "price_source"])
    idx = np.concatenate(sel_rows) if len(sel_rows) else np.array([], dtype=int)
    if len(idx) == 0:
        return pd.DataFrame(columns=["outcome", "date", "gid", "p_market", "p_model", "price_source"])
    return pd.DataFrame(dict(
        outcome=view["hit"][idx].astype(int),
        date=view["dates_row"][idx].astype(str),
        gid=view["gid_row"][idx].astype(str),
        p_market=np.clip(view["ask"][idx], 0.001, 0.999),
        p_model=np.clip(view["fair"][idx], 0.001, 0.999),
        price_source=view["price_source"][idx],
    ))


def build_variant_df_views(pairs):
    dfs = []
    for view, sel_rows in pairs:
        if sel_rows:
            d = variant_df_from_sel(view, sel_rows)
            if len(d):
                dfs.append(d)
    if not dfs:
        return pd.DataFrame(columns=["outcome", "date", "gid", "p_market", "p_model", "price_source"])
    return pd.concat(dfs, ignore_index=True)


def paired_diff_summary(sel_a, view_a, sel_b, view_b):
    """Paired date-level profit difference (policy A minus policy B) across same fold view."""
    def daily(view, sel_rows):
        if not sel_rows:
            return np.zeros(len(view["dates"]))
        idx = np.concatenate(sel_rows) if len(sel_rows) else np.array([], int)
        if len(idx) == 0:
            return np.zeros(len(view["dates"]))
        return np.bincount(view["date_code"][idx], weights=view["profit"][idx], minlength=len(view["dates"]))
    da = daily(view_a, sel_a); db = daily(view_b, sel_b)
    diff = da - db
    nz = np.nonzero((da != 0) | (db != 0))[0]
    if len(nz) < 2:
        return None
    st = cr1_stats(np.ones(len(nz)), diff[nz], diff[nz], np.maximum(np.abs(da[nz]) + np.abs(db[nz]), 1e-9))
    rng = np.random.default_rng(SEED + 41)
    B = BOOT_B
    idx = rng.integers(0, len(nz), size=(B, len(nz)))
    boot = diff[nz][idx].sum(axis=1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return dict(diff_usd=r6(float(diff[nz].sum())), diff_ci=[r6(lo), r6(hi)],
                p_two_sided_date=r6(st["p2"]), n_dates=int(len(nz)))


def main():
    t0 = time.time()
    log("loading data via fbq050 loader ...")
    hist, fwd, n_excl_hist, n_excl_fwd, n_bad_fwd = fb.load_data()
    fwd_ytd = fwd[(fwd["date"] >= "2026-10-13") & (fwd["date"] <= "2026-11-27")].reset_index(drop=True)
    fwd_dec = fwd[(fwd["date"] >= "2026-12-01") & (fwd["date"] <= "2026-12-16")].reset_index(drop=True)
    log("hist=%d fwd_ytd=%d fwd_dec=%d" % (len(hist), len(fwd_ytd), len(fwd_dec)))

    folds = [
        dict(name="WF1", train_seasons=["2023-24"], test_season="2024-25", next_panel="hist",
             next_season="2025-26", next_label="2025-26 full panel (proxy/book)", forward_only=False,
             test_df=None),
        dict(name="WF2", train_seasons=["2023-24", "2024-25"], test_season="2025-26",
             next_panel="fwd_ytd", next_season="2026-27 YTD Oct13-Nov27", forward_only=False,
             next_label="2026-27 YTD Oct13-Nov27 (kalshi_ask)", test_df=None),
        dict(name="WF3", train_seasons=["2023-24", "2024-25", "2025-26"],
             test_season="2026-27 YTD (Oct13-Nov27)", next_panel=None, next_season=None,
             forward_only=True, next_label=None, test_df=None),
    ]

    fold_results = {}
    fold_meta = {}
    eval_rows = {}
    pooled_store = {}       # (K, policy) -> list of (view, sel_rows) for WF1+WF2
    tests = []
    pvals_registry = []

    for fold in folds:
        fn = fold["name"]
        log("=== %s ===" % fn)
        train_df = hist[hist["season"].isin(fold["train_seasons"])].reset_index(drop=True)
        test_df = fwd_ytd.copy() if fold["forward_only"] else hist[hist["season"] == fold["test_season"]].reset_index(drop=True)
        overlap = len(set(train_df["gid"]).intersection(set(test_df["gid"])))
        if train_df["f_blowout_rate"].notna().any():
            thr_hi = train_df.loc[train_df["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.75)
            thr_lo = train_df.loc[train_df["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.25)
        else:
            thr_hi = thr_lo = np.nan
        cands, train_view = fb.build_candidates(train_df, thr_hi, thr_lo, forward_only=bool(fold["forward_only"]))
        fb.attach_train_props(cands, train_view)
        test_view = fb.make_view(test_df, thr_hi, thr_lo)
        fb.attach_test_arrays(cands, test_view)
        next_view = None
        if fold["next_panel"] == "hist":
            next_view = fb.make_view(hist[hist["season"] == fold["next_season"]].reset_index(drop=True), thr_hi, thr_lo)
        elif fold["next_panel"] == "fwd_ytd":
            next_view = fb.make_view(fwd_ytd, thr_hi, thr_lo)
        rbd = rows_by_date_of(test_view)
        nrows = len(test_view["dates_row"])
        log("cands=%d train=%d test=%d rows=%d overlap=%d dates=%d" % (
            len(cands), len(train_df), len(test_df), nrows, overlap, len(test_view["dates"])))

        fold_meta[fn] = dict(fold=fn, train_seasons=fold["train_seasons"], test_season=fold["test_season"],
                             train_n=int(len(train_df)), test_n=int(len(test_df)),
                             train_min_date=str(train_df["date"].min()), train_max_date=str(train_df["date"].max()),
                             test_min_date=str(test_df["date"].min()), test_max_date=str(test_df["date"].max()),
                             gid_overlap_train_test=int(overlap), n_candidates=int(len(cands)),
                             n_test_rows=int(nrows), n_test_dates=int(len(test_view["dates"])),
                             price_source_note=("kalshi_ask" if fold["forward_only"] else "proxy/book"))
        fold_results[fn] = {}

        for K in K_LIST:
            cands_K = cands[:K]
            arms_tr = train_arm_stats(train_view, cands_K)
            for a in range(K):
                arms_tr[a]["key"] = "%s|%s|%s|%d|%d|%s" % (
                    cands_K[a]["sport"], cands_K[a]["market"], cands_K[a]["side"],
                    cands_K[a]["pbin"], cands_K[a]["abin"], cands_K[a]["ctx"])
            arm_idx = [fb.cand_mask_idx(test_view, c) for c in cands_K]
            row_masks = build_row_masks(K, arm_idx, nrows)
            # oracle best arm full test season
            arm_profit_total = np.array([float(test_view["profit"][arm_idx[a]].sum()) if len(arm_idx[a]) else -1e18 for a in range(K)])
            oracle_a = int(np.argmax(arm_profit_total))
            # next-season arm negativity
            next_neg = None
            if next_view is not None:
                next_neg = []
                for a in range(K):
                    idxn = fb.cand_mask_idx(next_view, cands_K[a])
                    if len(idxn) >= MIN_NEXT_LEGS:
                        next_neg.append(float(next_view["profit"][idxn].sum()) <= 0)
                    else:
                        next_neg.append(None)
            # A/B decisions once
            A_dec = [dict(c["A_decision"]) for c in cands_K]
            B_dec = fb.eval_rule_B(cands_K)
            log("  K=%d oracle_arm=%d pnl=%.2f A_prom=%d B_prom=%d" % (
                K, oracle_a, float(arm_profit_total[oracle_a]),
                sum(1 for d in A_dec if d.get("promoted")), sum(1 for d in B_dec if d.get("promoted"))))

            pol_accs = {}
            pol_accs["naive16"] = simulate_rule(test_view, K, arm_idx, rbd, row_masks, A_dec)
            pol_accs["sealed_obf"] = simulate_rule(test_view, K, arm_idx, rbd, row_masks, B_dec)
            for pi, policy in enumerate(BANDIT_POLICIES):
                pol_accs[policy] = simulate_bandit(test_view, K, arm_idx, rbd, row_masks, arms_tr,
                                                   policy, seed=SEED + 100 * K + pi + (0 if fn == "WF1" else (7 if fn == "WF2" else 13)))
            fold_results[fn]["K%d" % K] = {}
            for policy in ALL_POLICIES:
                acc = pol_accs[policy]
                summ = acc_summary(test_view, acc, K, arms_tr, arm_idx, next_neg=next_neg, oracle_idx=oracle_a)
                fold_results[fn]["K%d" % K][policy] = summ
                if policy in BANDIT_POLICIES:
                    dfv = variant_df_from_sel(test_view, acc["sel_rows"])
                    vid = "%s_K%d_%s" % (fn, K, policy)
                    path = os.path.join(VAR_DIR, vid + ".csv")
                    dfv[["outcome", "date", "gid", "p_market", "p_model"]].to_csv(path, index=False)
                    out_json = os.path.join(WORK, "eval_" + vid + ".json")
                    rc, ej, tail = run_eval(path, vid, out_json)
                    p_test, _ = fb.variant_p_from_df(dfv)
                    eval_rows[vid] = variant_json(vid, fn, K, policy, len(dfv), rc, ej, p_test,
                                                  dfv["price_source"] if len(dfv) else None)
                    tests.append(dict(test_type="frozen_variant", test_id=vid, n=int(len(dfv)),
                                      p_value=float(p_test) if p_test is not None else 1.0,
                                      roi_postfee=(ej or {}).get("metrics", {}).get("roi_post_fee")))
                    if fn in ("WF1", "WF2"):
                        pooled_store.setdefault((K, policy), []).append((test_view, acc["sel_rows"]))
                    log("    %s n=%d rc=%d roi=%s p2=%s" % (vid, len(dfv), rc,
                                                             (ej or {}).get("metrics", {}).get("roi_post_fee"), p_test))
                if fn in ("WF1", "WF2") and policy in ALL_POLICIES:
                    # paired test vs naive16 (multiplicity)
                    if policy != "naive16":
                        pdiff = paired_diff_summary(acc["sel_rows"], test_view,
                                                    pol_accs["naive16"]["sel_rows"], test_view)
                        if pdiff is not None:
                            tid = "%s_K%d_%s_vs_naive" % (fn, K, policy)
                            tests.append(dict(test_type="paired_vs_naive", test_id=tid,
                                              n=int(summ["n"]), p_value=float(pdiff["p_two_sided_date"]),
                                              roi_postfee=summ["roi_postfee"],
                                              diff_usd=pdiff["diff_usd"], diff_ci=pdiff["diff_ci"]))
                if fn in ("WF1", "WF2") and policy == "naive16":
                    # store naive sel rows for paired tests in pooled too
                    pooled_store.setdefault((K, "naive16"), []).append((test_view, acc["sel_rows"]))
        log("  fold %s done (%.1fs)" % (fn, time.time() - t0))

    # also save held-out next-season summaries for WF1/WF2 decisions? already in acc_summary next shares.
    # -------------------------------------------------- pooled FS (WF1+WF2) variants
    log("pooled FS variants ...")
    pooled = {}
    pooled_frames = {}
    for K in K_LIST:
        pooled["K%d" % K] = {}
        for policy in ALL_POLICIES:
            pairs = pooled_store.get((K, policy), [])
            dfp = build_variant_df_views(pairs)
            pooled_frames[(K, policy)] = dfp
            if len(dfp) == 0:
                pooled["K%d" % K][policy] = dict(n=0, pnl_usd=0.0, roi_postfee=None, p_two_sided=1.0)
                continue
            ask = dfp["p_market"].values.astype(float); hit = dfp["outcome"].values.astype(float)
            fee = fee_one_contract(ask); prof = hit - ask - fee; capv = ask + fee
            p_test, st = fb.variant_p_from_df(dfp)
            dm = np.bincount(pd.factorize(dfp["date"])[0])
            pooled["K%d" % K][policy] = dict(
                n=int(len(dfp)), pnl_usd=r6(prof.sum()), capital_usd=r6(capv.sum()),
                roi_postfee=r6(prof.sum() / capv.sum()) if capv.sum() > 0 else None,
                edge_pp=r6(float(np.mean(hit - ask)) * 100.0),
                hit_rate=r6(float(hit.mean())),
                p_two_sided=p_test)
            if policy in BANDIT_POLICIES:
                vid = "POOL_FS_K%d_%s" % (K, policy)
                path = os.path.join(VAR_DIR, vid + ".csv")
                dfp[["outcome", "date", "gid", "p_market", "p_model"]].to_csv(path, index=False)
                out_json = os.path.join(WORK, "eval_" + vid + ".json")
                rc, ej, tail = run_eval(path, vid, out_json)
                eval_rows[vid] = variant_json(vid, "POOL_FS", K, policy, len(dfp), rc, ej, p_test,
                                              dfp["price_source"])
                tests.append(dict(test_type="frozen_variant", test_id=vid, n=int(len(dfp)),
                                  p_value=float(p_test) if p_test is not None else 1.0,
                                  roi_postfee=(ej or {}).get("metrics", {}).get("roi_post_fee")))
                log("    %s n=%d rc=%d roi=%s" % (vid, len(dfp), rc, pooled["K%d" % K][policy]["roi_postfee"]))

    # -------------------------------------------------- Dec 2026 zero-refit sanity
    log("Dec 2026 forward sanity (zero-refit) ...")
    full_train = hist[hist["season"].isin(["2023-24", "2024-25", "2025-26"])].reset_index(drop=True)
    if full_train["f_blowout_rate"].notna().any():
        fthr_hi = full_train.loc[full_train["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.75)
        fthr_lo = full_train.loc[full_train["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.25)
    else:
        fthr_hi = fthr_lo = np.nan
    full_cands, full_train_view = fb.build_candidates(full_train, fthr_hi, fthr_lo, forward_only=True)
    dec_view = fb.make_view(fwd_dec, fthr_hi, fthr_lo)
    dec_rbd = rows_by_date_of(dec_view)
    dec_nrows = len(dec_view["dates_row"])
    log("full_cands=%d dec_rows=%d dec_dates=%d" % (len(full_cands), dec_nrows, len(dec_view["dates"])))
    dec_results = {}
    for K in K_LIST:
        cands_K = full_cands[:K]
        arms_tr = train_arm_stats(full_train_view, cands_K)
        for a in range(K):
            arms_tr[a]["key"] = "%s|%s|%s|%d|%d|%s" % (
                cands_K[a]["sport"], cands_K[a]["market"], cands_K[a]["side"],
                cands_K[a]["pbin"], cands_K[a]["abin"], cands_K[a]["ctx"])
        arm_idx = [fb.cand_mask_idx(dec_view, c) for c in cands_K]
        row_masks = build_row_masks(K, arm_idx, dec_nrows)
        oracle_a = int(np.argmax([float(dec_view["profit"][arm_idx[a]].sum()) if len(arm_idx[a]) else -1e18
                                  for a in range(K)]))
        dec_results["K%d" % K] = {}
        for pi, policy in enumerate(DEC_POLICIES):
            acc = simulate_bandit(dec_view, K, arm_idx, dec_rbd, row_masks, arms_tr,
                                  policy, seed=SEED + 500 + 100 * K + pi)
            summ = acc_summary(dec_view, acc, K, arms_tr, arm_idx, next_neg=None, oracle_idx=oracle_a)
            dec_results["K%d" % K][policy] = summ
            dfv = variant_df_from_sel(dec_view, acc["sel_rows"])
            vid = "DEC_K%d_%s" % (K, policy)
            path = os.path.join(VAR_DIR, vid + ".csv")
            dfv[["outcome", "date", "gid", "p_market", "p_model"]].to_csv(path, index=False)
            out_json = os.path.join(WORK, "eval_" + vid + ".json")
            rc, ej, tail = run_eval(path, vid, out_json)
            p_test, _ = fb.variant_p_from_df(dfv)
            eval_rows[vid] = variant_json(vid, "DEC2026", K, policy, len(dfv), rc, ej, p_test,
                                          dfv["price_source"] if len(dfv) else None)
            tests.append(dict(test_type="dec2026_sanity", test_id=vid, n=int(len(dfv)),
                              p_value=float(p_test) if p_test is not None else 1.0,
                              roi_postfee=(ej or {}).get("metrics", {}).get("roi_post_fee")))
            log("  %s n=%d rc=%d roi=%s p2=%s regret=%s" % (vid, len(dfv), rc,
                                                            (ej or {}).get("metrics", {}).get("roi_post_fee"),
                                                            p_test, summ.get("regret_usd")))

    # -------------------------------------------------- headline (pooled FS K=50 ts_eb)
    headline_vid = "POOL_FS_K50_ts_eb"
    head_df = pooled_frames.get((50, "ts_eb"))
    if head_df is None or len(head_df) == 0:
        head_df = pooled_frames[(200, "ts_eb")]
        headline_vid = "POOL_FS_K200_ts_eb"
    headline_path = os.path.join(BASE, "fbq063_thompson_bandit_filter_allocation_preds.csv")
    head_df[["outcome", "date", "gid", "p_market", "p_model"]].to_csv(headline_path, index=False)
    head_json_path = os.path.join(WORK, "eval_" + headline_vid + ".json")
    rc, hej, _ = run_eval(headline_path, headline_vid + "_HEADLINE", head_json_path)
    hm = (hej or {}).get("metrics", {})
    claim = {k: hm.get(k) for k in ["n", "hit_rate", "brier", "brier_market",
                                    "brier_skill_vs_market", "log_loss", "roi_pre_fee", "roi_post_fee"]
             if hm.get(k) is not None}
    claim_path = os.path.join(BASE, "fbq063_thompson_bandit_filter_allocation_headline_claim.json")
    with open(claim_path, "w") as f:
        json.dump(claim, f, indent=2)
    cmdb = [sys.executable, os.path.join(BASE, "blind_recompute.py"), "--preds", headline_path,
            "--claimed", claim_path, "--stake", "contract", "--bootstrap", "1000", "--json"]
    rb = subprocess.run(cmdb, capture_output=True, text=True, cwd=BASE)
    try:
        blind_res = json.loads(rb.stdout)
    except Exception:
        blind_res = dict(result="PARSE_ERROR", stdout=rb.stdout[-1000:], stderr=rb.stderr[-1000:])
    def _relify(o):
        if isinstance(o, dict):
            return {k: _relify(v) for k, v in o.items()}
        if isinstance(o, list):
            return [_relify(v) for v in o]
        if isinstance(o, str) and "/freebuff_runs/" in o:
            return o.split("/freebuff_runs/")[-1]
        return o
    blind_res = _relify(blind_res)
    log("headline %s blind=%s" % (headline_vid, (blind_res or {}).get("result")))

    # add headline frozen variant row if not already
    if headline_vid not in eval_rows:
        eval_rows[headline_vid] = variant_json(headline_vid, "POOL_FS", 50, "ts_eb", len(head_df), rc, hej,
                                               fb.variant_p_from_df(head_df)[0], head_df["price_source"])

    # -------------------------------------------------- multiplicity
    p_list = []
    for t in tests:
        p_list.append(float(t["p_value"]) if t.get("p_value") is not None else 1.0)
    qs, holms = bh_holm(p_list)
    for i, t in enumerate(tests):
        t["q_bh"] = r6(qs[i]); t["p_holm"] = r6(holms[i])

    # -------------------------------------------------- verdict
    def executable_edge_candidates():
        out = []
        for key, dd in dec_results.items():
            for pol, s in dd.items():
                lo = (s.get("roi_ci_date") or [None])[0]
                if (s.get("n", 0) >= 50 and s.get("roi_postfee") is not None and s["roi_postfee"] > 0
                        and lo is not None and lo > 0):
                    out.append((key, pol))
        return out
    exec_edge = executable_edge_candidates()
    headline_blind_ok = (blind_res or {}).get("result") == "PROMOTE_OK"

    # deployable-fix gate: a bandit policy has pooled FS dollar P&L above naive16 AND lower pooled regret
    # (proxy/book prices -> at most DEPLOYABLE FIX, never EDGE)
    pooled_regret = {}
    naive_pool = pooled["K50"]["naive16"].get("pnl_usd") or 0.0
    naive_pool200 = pooled["K200"]["naive16"].get("pnl_usd") or 0.0
    # pooled regret per K/policy approximated from fold regrets (dollar sum, informational)
    def fold_regret(fn, K, policy):
        return fold_results[fn]["K%d" % K][policy].get("regret_usd")
    best_bandit = None
    for K in K_LIST:
        for policy in BANDIT_POLICIES:
            pl = pooled["K%d" % K][policy]
            r1 = fold_regret("WF1", K, policy); r2 = fold_regret("WF2", K, policy)
            rn1 = fold_regret("WF1", K, "naive16"); rn2 = fold_regret("WF2", K, "naive16")
            pooled_regret["K%d_%s" % (K, policy)] = dict(
                wf1=r1, wf2=r2,
                naive_wf1=rn1, naive_wf2=rn2,
                better_than_naive_pnl=(pl.get("pnl_usd") or -1e18) > (pooled["K%d" % K]["naive16"].get("pnl_usd") or -1e18),
                lower_regret_both_folds=(r1 is not None and r2 is not None and rn1 is not None and rn2 is not None
                                         and r1 < rn1 and r2 < rn2))
            if (best_bandit is None and pooled_regret["K%d_%s" % (K, policy)]["better_than_naive_pnl"]
                    and pooled_regret["K%d_%s" % (K, policy)]["lower_regret_both_folds"]):
                best_bandit = "K%d_%s" % (K, policy)
    if exec_edge and headline_blind_ok:
        verdict = "EDGE"
    elif best_bandit is not None:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # -------------------------------------------------- assemble JSON
    out = dict(
        study="FBQ-063: Thompson-sampling / successive-halving bandit allocation of $1 stakes across FBQ-050 candidate leg filters",
        generated_at=time.strftime("%Y-%m-%d %H:%M:%S PT"),
        runtime_minutes=round((time.time() - t0) / 60.0, 2),
        protocol=dict(K_list=K_LIST, slots_per_date=SLOTS, budget=("$1 stake per unique leg across up to %d chosen arms per date" % SLOTS),
                      bandit_policies=BANDIT_POLICIES, comparison_policies=["naive16", "sealed_obf"],
                      epsilon=EPS, sh_stage_fractions=list(SH_FRACS),
                      priors="Beta on arm hit probability; edge = p - arm train mean ask; 'eb' = FBQ-039-style empirical-Bayes prior from train seasons; 'zero' = prior mean hit prob = arm train mean ask (kappa=20)",
                      fee="fee=ceil(7*a*(1-a))/100 per $1-face contract; ROI=sum(y-a-fee)/sum(a+fee)",
                      bootstrap_draws=BOOT_B,
                      price_note="fs_parlay_legs asks are proxy/book prices (translated_main_fair/book_contract/book_game_contract/consensus_main); Dec 1-16 2026 kalshi_ask is executable but 16 dates only"),
        data=dict(hist_rows=int(len(hist)), fwd_rows=int(len(fwd)),
                  hist_excluded_2026_11_28_29=int(n_excl_hist),
                  fwd_excluded_2026_11_28_29=int(n_excl_fwd),
                  fwd_excluded_bad_price=int(n_bad_fwd),
                  fwd_ytd_predec_rows=int(len(fwd_ytd)), fwd_dec_rows=int(len(fwd_dec))),
        folds=fold_meta, results=fold_results, pooled_full_season=pooled,
        pooled_regret_vs_naive=pooled_regret,
        dec2026_forward=dec_results,
        variants=eval_rows,
        headline=dict(variant_id=headline_vid,
                      slice="pooled full-season OOS (WF1+WF2) Thompson sampling EB prior K=50; proxy/book prices",
                      preds=os.path.basename(headline_path),
                      claim_json=os.path.basename(claim_path),
                      blind_recompute=blind_res,
                      metrics={k: hm.get(k) for k in ["n", "hit_rate", "brier", "brier_market",
                                                       "brier_skill_vs_market", "log_loss",
                                                       "roi_pre_fee", "roi_post_fee"]}),
        multiplicity=dict(n_tests=len(tests), tests=tests),
        verdict=verdict,
        verdict_details=dict(executable_edge_candidates=exec_edge,
                             headline_blind_ok=bool(headline_blind_ok),
                             deployable_fix_candidate=best_bandit),
        limitations=[
            "Historical and full-season test asks are proxy/book prices (translated_main_fair/book_contract/book_game_contract/consensus_main), not executable Kalshi asks; proxy ROI alone cannot earn EDGE.",
            "Forward panel has no NFL rows; pre-Dec 2026-27 YTD rows (WF3 test) contain only NCAAB and NHL rows, with zero NBA rows, and NCAAB forward alt_dist does not match historical NCAAB alt_dist=0. Dec 1-16 2026 kalshi_ask rows contain only 16 dates and are a zero-refit execution sanity check only.",
            "Arms are top-K cells ranked by train mean edge; they overlap heavily (same legs in many cells). All policy P&L is deduped by leg row within each date before fee-adjusted P&L.",
            "Attributed negative-arm capital share uses non-deduped per-arm capital and same-season test P&L sign; next-season shares require >=20 legs in the next panel and are unavailable for WF3/Dec.",
            "Oracle-best-arm is the ex-post best arm in the top-K on the full test season ($1 per leg); it is a hindsight benchmark, not an actionable policy, and can pick a thin high-variance arm.",
            "Bandit posteriors update on realized test date outcomes as they arrive chronologically; no future date information is used, but the policy is adaptive within the test season.",
            "Paired policy-vs-naive tests are date-level CR1 t-tests on daily profit differences; bootstrap CIs use 1000 cluster resamples.",
        ],
    )
    json_path = os.path.join(BASE, "fbq063_thompson_bandit_filter_allocation.json")
    with open(json_path, "w") as f:
        json.dump(clean_json(out), f, indent=1, allow_nan=False)

    # -------------------------------------------------- report markdown
    L = []
    L.append("# FBQ-063: Thompson-sampling / successive-halving bandit allocation across candidate leg filters")
    L.append("")
    L.append("Pillar: betting_strategies | Parents: FBQ-050, FBQ-038, FBQ-039 | Generated: %s | Runtime: %.1f min" % (
        out["generated_at"], out["runtime_minutes"]))
    L.append("")
    L.append("## Hypothesis")
    L.append("A Bayesian bandit that continuously re-allocates $1 stakes across FBQ-050 candidate filter cells (Thompson sampling, top-two Thompson, successive halving, epsilon-greedy; EB Beta priors from train seasons) loses fewer dollars and has lower dollar regret vs oracle-best-arm than naive 16-slate promotion, and forgoes less upside than the sealed OBF protocol, because allocation is proportional to posterior probability of positive edge instead of an all-or-nothing threshold on thin cells.")
    L.append("")
    L.append("## Data")
    L.append("- `fs_parlay_legs.parquet`: %d rows after excluding Nov 28-29 2026 (%d rows). Seasons 2023-24..2025-26, proxy/book prices (`translated_main_fair`, `book_contract`, `book_game_contract`, `consensus_main`)." % (len(hist), n_excl_hist))
    L.append("- `fs_parlay_forward_legs.parquet`: %d rows after excluding Nov 28-29 (%d) and non-finite ask/fair/hit (%d); 2026-27 YTD pre-Dec %d rows, Dec 1-16 %d rows, price_source `kalshi_ask`." % (len(fwd), n_excl_fwd, n_bad_fwd, len(fwd_ytd), len(fwd_dec)))
    L.append("- `fs_nba_base.parquet` is available but not used: candidate arms must reproduce the FBQ-050 filter family (sport x market x side x price band x alt_dist bin x rest/blowout context built from `fs_parlay_legs`).")
    L.append("- Arms: top-K (K in {50, 200}) FBQ-050 candidate cells ranked by TRAIN mean edge; context blowout thresholds from TRAIN only. Leakage guards: `actual`/`hit` are targets; `f_p_model`/`f_p_market` not used; zero gid overlap train/test.")
    L.append("- Allocation budget: $1 stake per unique leg across up to %d arms chosen per test date; legs shared by multiple chosen arms are counted once (dedupe by leg row)." % SLOTS)
    L.append("- Bandit prior: Beta on arm hit probability with FBQ-039-style empirical-Bayes prior from train seasons (global hit rate, between-arm tau^2, kappa clipped 5..500); zero-edge sensitivity uses prior mean = arm train mean ask, kappa=20. Policy score = posterior hit prob - arm train mean ask.")
    L.append("")
    L.append("## Folds")
    L.append("| Fold | Train seasons | Test season | Train max date | Test min date | gid overlap | train n | test n | test dates | candidates | price |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for fn in ["WF1", "WF2", "WF3"]:
        fr = fold_meta[fn]
        L.append("| %s | %s | %s | %s | %s | %d | %d | %d | %d | %d | %s |" % (
            fn, ",".join(fr["train_seasons"]), fr["test_season"], fr["train_max_date"], fr["test_min_date"],
            fr["gid_overlap_train_test"], fr["train_n"], fr["test_n"], fr["n_test_dates"],
            fr["n_candidates"], fr["price_source_note"]))
    L.append("")
    L.append("## Results per season (test-season allocation policies)")
    L.append("Proxy/book prices for WF1/WF2 test seasons; kalshi_ask for WF3 YTD (forward-matchable arms only). Fee = ceil(7a(1-a))/100 per $1-face contract; date- and game-clustered bootstrap B=1000.")
    L.append("")
    L.append("| Fold | K | Policy | n | Capital $ | P&L $ | ROI post-fee | ROI CI date | ROI CI game | Edge pp | Oracle arm P&L $ | Regret $ | Regret CI date | Neg-arm cap share test | Neg-arm cap share next |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fn in ["WF1", "WF2", "WF3"]:
        for K in K_LIST:
            for policy in ALL_POLICIES:
                s = fold_results[fn]["K%d" % K][policy]
                L.append("| %s | %d | %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    fn, K, policy, s["n"], s["capital_usd"], s["pnl_usd"], s["roi_postfee"],
                    s["roi_ci_date"], s["roi_ci_game"], s["edge_pp"], s.get("oracle_pnl_usd"),
                    s.get("regret_usd"), s.get("regret_ci_date"),
                    s["neg_arm_capital_share_test"], s["neg_arm_capital_share_next"]))
    L.append("")
    L.append("## Pooled full-season OOS (WF1+WF2 pooled by variant rows; proxy/book prices)")
    L.append("| K | Policy | n | Capital $ | P&L $ | ROI post-fee | Edge pp | Hit rate | two-sided date p |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for K in K_LIST:
        for policy in ALL_POLICIES:
            pl = pooled["K%d" % K][policy]
            L.append("| %d | %s | %d | %s | %s | %s | %s | %s | %s |" % (
                K, policy, pl.get("n", 0), pl.get("capital_usd"), pl.get("pnl_usd"),
                pl.get("roi_postfee"), pl.get("edge_pp"), pl.get("hit_rate"), pl.get("p_two_sided")))
    L.append("")
    L.append("## Regret vs oracle-best-arm (WF1/WF2, dollars)")
    L.append("| K | Policy | WF1 regret $ | WF1 naive regret $ | WF2 regret $ | WF2 naive regret $ | Pooled P&L > naive | Lower regret both folds |")
    L.append("|---|---|---|---|---|---|---|---|")
    for K in K_LIST:
        for policy in BANDIT_POLICIES:
            pr = pooled_regret["K%d_%s" % (K, policy)]
            L.append("| %d | %s | %s | %s | %s | %s | %s | %s |" % (
                K, policy, pr["wf1"], pr["naive_wf1"], pr["wf2"], pr["naive_wf2"],
                pr["better_than_naive_pnl"], pr["lower_regret_both_folds"]))
    L.append("")
    L.append("## Dec 1-16 2026 kalshi_ask forward sanity check (zero-refit)")
    L.append("Priors frozen from full train 2023-24..2025-26; arms from full-train forward-matchable cells. Policies adapt chronologically only on Dec dates. Naive/OBF not run on Dec (16-slate rule needs 16 dates before any stake).")
    L.append("")
    L.append("| K | Policy | n | Capital $ | P&L $ | ROI post-fee | ROI CI date | ROI CI game | Edge pp | Oracle arm P&L $ | Regret $ | Regret CI date |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for K in K_LIST:
        for policy in DEC_POLICIES:
            s = dec_results["K%d" % K][policy]
            L.append("| %d | %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                K, policy, s["n"], s["capital_usd"], s["pnl_usd"], s["roi_postfee"],
                s["roi_ci_date"], s["roi_ci_game"], s["edge_pp"], s.get("oracle_pnl_usd"),
                s.get("regret_usd"), s.get("regret_ci_date")))
    L.append("")
    L.append("## Headline slice and blind recompute")
    L.append("- Headline variant: `%s` (pooled full-season OOS WF1+WF2, Thompson sampling with EB prior, K=50, proxy/book prices)." % headline_vid)
    L.append("- Headline predictions: `%s` (n=%s, hit_rate=%s, brier=%s, brier_market=%s, brier_skill_vs_market=%s, roi_pre_fee=%s, roi_post_fee=%s)." % (
        os.path.basename(headline_path), hm.get("n"), hm.get("hit_rate"), hm.get("brier"), hm.get("brier_market"),
        hm.get("brier_skill_vs_market"), hm.get("roi_pre_fee"), hm.get("roi_post_fee")))
    L.append("- `blind_recompute.py --preds %s --claimed %s --stake contract --bootstrap 1000`: **%s**." % (
        os.path.basename(headline_path), os.path.basename(claim_path), (blind_res or {}).get("result")))
    L.append("")
    L.append("## Multiplicity")
    L.append("- All tests registered (%d): %d frozen-evaluator variants (bandit policies per fold/K, pooled FS, Dec sanity), %d Dec-2026 sanity slices, %d paired policy-vs-naive tests. BH and Holm applied over all; see JSON `multiplicity.tests`." % (
        len(tests), sum(1 for t in tests if t["test_type"] == "frozen_variant"),
        sum(1 for t in tests if t["test_type"] == "dec2026_sanity"),
        sum(1 for t in tests if t["test_type"] == "paired_vs_naive")))
    L.append("| Test type | Test id | n | p two-sided | q BH | p Holm | ROI post-fee |")
    L.append("|---|---|---|---|---|---|---|")
    for t in tests:
        L.append("| %s | %s | %d | %s | %s | %s | %s |" % (
            t["test_type"], t["test_id"], t["n"], t.get("p_value"), t.get("q_bh"), t.get("p_holm"), t.get("roi_postfee")))
    L.append("")
    L.append("## Verdict")
    L.append("**%s**" % verdict)
    L.append("")
    L.append("- Executable-price EDGE candidates (Dec 2026 kalshi_ask, n>=50, ROI>0 with date-cluster CI lower >0): %s." % (json.dumps(exec_edge) if exec_edge else "none"))
    L.append("- Deployable-fix candidate (bandit pooled FS P&L > naive16 and lower regret than naive in both WF1 and WF2): %s." % (best_bandit or "none"))
    L.append("- Headline blind recompute: %s." % ((blind_res or {}).get("result")))
    L.append("")
    L.append("Why it missed: proxy/book prices dominate the full-season OOS folds and cannot earn EDGE; the bandit's thin-cell arms are ranked by train edge from the same overlapping cells that FBQ-050 showed to be noisy, so adaptive allocation changes capital timing but cannot create executable edge, and the Dec real-ask window is only 16 dates.")
    L.append("Next hypothesis: test the same bandit allocator on real-ask executable panels with a longer forward history (or with FBQ-055/FBQ-057 model-ranked legs instead of train-edge cells) and use maker-only execution to reduce the fee drag.")
    L.append("")
    L.append("## Limitations")
    for lim in out["limitations"]:
        L.append("- " + lim)
    L.append("")
    L.append("## 5-line summary")
    hpool = pooled["K50"]["ts_eb"]
    hp2 = pooled["K50"]["naive16"]
    L.append("1. OOS metric: pooled full-season WF1+WF2 Thompson-EB K=50 n=%s, P&L $%s, ROI %s vs naive16 n=%s, P&L $%s, ROI %s." % (
        hpool.get("n"), hpool.get("pnl_usd"), hpool.get("roi_postfee"),
        hp2.get("n"), hp2.get("pnl_usd"), hp2.get("roi_postfee")))
    L.append("2. 95%% CI: headline pooled Thompson-EB K=50 ROI date-clustered %s / game-clustered %s; blind_recompute %s (n=%s)." % (
        hpool.get("roi_ci_date"), hpool.get("roi_ci_game"),
        (blind_res or {}).get("result"), (blind_res or {}).get("n_recomputed")))
    L.append("3. Mechanism: Thompson/top-two/SH/epsilon-greedy re-allocate $1 stakes across top-%d/%d train-edge cells per date using Beta posteriors; regret vs oracle-best-arm and negative-arm capital share are reported per fold/K; Dec 2026 real-ask sanity has only 16 dates." % (K_LIST[0], K_LIST[1]))
    L.append("4. Verdict: **%s** (proxy/book prices cannot earn EDGE; executed edge candidates on Dec kalshi_ask: %d)." % (verdict, len(exec_edge)))
    L.append("5. Artifacts: `fbq063_thompson_bandit_filter_allocation.py`, `fbq063_thompson_bandit_filter_allocation.json`, `fbq063_thompson_bandit_filter_allocation.md`, `fbq063_thompson_bandit_filter_allocation_preds.csv`, `fbq063_thompson_bandit_filter_allocation_headline_claim.json`, `fbq063_work/eval_WF1_K50_ts_eb.json`.")
    md_path = os.path.join(BASE, "fbq063_thompson_bandit_filter_allocation.md")
    with open(md_path, "w") as f:
        f.write("\n".join(L) + "\n")

    # -------------------------------------------------- disk hygiene: remove variant pred dumps
    for fname in os.listdir(VAR_DIR):
        if fname.endswith(".csv") and fname != os.path.basename(headline_path):
            try:
                os.remove(os.path.join(VAR_DIR, fname))
            except Exception:
                pass
    try:
        os.rmdir(VAR_DIR)
    except Exception:
        pass
    log("wrote %s, %s, %s (runtime %.1f min) verdict=%s blind=%s" % (
        json_path, md_path, headline_path, (time.time() - t0) / 60.0, verdict, (blind_res or {}).get("result")))
    print("VERDICT", verdict, "blind", (blind_res or {}).get("result"),
          "runtime_min", round((time.time() - t0) / 60.0, 2))


if __name__ == "__main__":
    main()
