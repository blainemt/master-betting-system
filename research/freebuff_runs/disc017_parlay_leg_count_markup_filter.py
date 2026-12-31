#!/usr/bin/env python3
"""DISC-017: Leg-count markup on realized Kalshi combo fills as a walk-forward ticket filter.

Research only. Read-only derived inputs; no SQLite, no APIs, no bets, no live files.
Outputs: JSON summary + Markdown-ready metrics in research/freebuff_runs/.
"""
import json, math, os
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
FR = f"{ROOT}/research/freebuff_runs"
WORK = f"{FR}/disc017_work"
PANEL = f"{WORK}/disc017_panel.parquet"
LEGS = f"{WORK}/disc017_legs.parquet"
FSLEGS = f"{FR}/fs_parlay_legs.parquet"
F3 = f"{FR}/disc016_work/f3_selected.parquet"
OUT_JSON = f"{FR}/disc017_parlay_leg_count_markup_filter.json"
OUT_MD = f"{FR}/disc017_parlay_leg_count_markup_filter.md"
B_BOOT = 2000
SEED = 20261230
NO_FIT_DATES = {"2026-11-28", "2026-11-29"}
CANDIDATE_CAPS = [2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 18, 20, 25, 30, 35, 40, 50, 60, 75, 100, 150, 250]
BINS_SHORT = [(2, 3, "2-3"), (4, 6, "4-6"), (7, 10, "7-10"), (11, 10**6, "11+")]
BINS_EXT = [(2, 3, "2-3"), (4, 6, "4-6"), (7, 10, "7-10"), (11, 20, "11-20"),
            (21, 30, "21-30"), (31, 40, "31-40"), (41, 50, "41-50"), (51, 10**6, "51+")]


def r4(x):
    try:
        x = float(x)
    except Exception:
        return None
    return round(x, 4) if np.isfinite(x) else None


def r6(x):
    try:
        x = float(x)
    except Exception:
        return None
    return round(x, 6) if np.isfinite(x) else None


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(ranked, 0.0, 1.0)
    return out


def holm_adj(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    adj = np.empty(m)
    running = 0.0
    for i, idx in enumerate(order):
        val = min(1.0, (m - i) * p[idx])
        running = max(running, val)
        adj[idx] = running
    return adj


def ols_cluster(y, X, clusters):
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    cl = pd.Series(list(clusters)).astype(str).values
    uniq = pd.unique(cl)
    G = len(uniq)
    meat = np.zeros((k, k))
    for g in uniq:
        m = cl == g
        Xg = X[m]
        ug = resid[m]
        s = Xg.T @ ug
        meat += np.outer(s, s)
    dof = max(G / max(G - 1, 1), 1.0)
    cov = dof * XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
    with np.errstate(divide="ignore", invalid="ignore"):
        t = beta / se
    # normal approx p two-sided
    try:
        from scipy import stats as st
        p = 2 * (1 - st.norm.cdf(np.abs(t)))
    except Exception:
        p = np.full(k, np.nan)
    return dict(beta=beta.tolist(), se=se.tolist(), t=t.tolist(), p=p.tolist(),
                n=int(n), n_clusters=int(G))


def agg_roi(df, cost_col="allin_mandated", hit_scale=1.0):
    if len(df) == 0:
        return np.nan, 0.0, 0
    cost = df[cost_col].astype(float).sum()
    if cost <= 0:
        return np.nan, 0.0, int(len(df))
    hit = hit_scale * df["all_hit"].astype(float).sum()
    return float((hit - cost) / cost), float(cost), int(len(df))


def boot_roi_dates(df, cost_col="allin_mandated", hit_scale=1.0, B=B_BOOT, seed=SEED, extra_cost=0.0):
    """Date-clustered bootstrap of aggregate ROI; parallel vectors over dates."""
    if len(df) == 0:
        return dict(obs=None, ci_low=None, ci_high=None, p_gt0=None, n_dates=0)
    d = df.copy()
    cost = d[cost_col].astype(float) + extra_cost
    hit = hit_scale * d["all_hit"].astype(float)
    g = pd.DataFrame({"date": d["slate_date"].astype(str).values,
                      "hit": hit.values, "cost": cost.values}).groupby("date").sum()
    H = g["hit"].values; C = g["cost"].values
    obs = (H.sum() - C.sum()) / C.sum() if C.sum() > 0 else np.nan
    rng = np.random.default_rng(seed)
    G = len(g)
    idx = rng.integers(0, G, size=(B, G))
    Hb = H[idx].sum(axis=1); Cb = C[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        vals = np.where(Cb > 0, (Hb - Cb) / Cb, np.nan)
    v = vals[np.isfinite(vals)]
    if len(v) == 0:
        return dict(obs=r4(obs), ci_low=None, ci_high=None, p_gt0=None, n_dates=int(G))
    return dict(obs=r4(obs), ci_low=r4(np.percentile(v, 2.5)), ci_high=r4(np.percentile(v, 97.5)),
                p_gt0=r4((1 + np.sum(v <= 0)) / (len(v) + 1)), n_dates=int(G), n_valid_draws=int(len(v)))


def boot_improvement_dates(df_all, cap, cost_col="allin_mandated", hit_scale=1.0,
                           extra_cost=0.0, B=B_BOOT, seed=SEED):
    """Paired date-cluster bootstrap of ROI(capped) - ROI(unfiltered)."""
    d = df_all.copy()
    d["cost"] = d[cost_col].astype(float) + extra_cost
    d["hit"] = hit_scale * d["all_hit"].astype(float)
    d["capped"] = (d["n_legs"] <= cap).astype(float)
    d["hit_c"] = d["hit"] * d["capped"]
    d["cost_c"] = d["cost"] * d["capped"]
    g = d.groupby(d["slate_date"].astype(str)).agg(hit=("hit", "sum"), cost=("cost", "sum"),
                                                  hit_c=("hit_c", "sum"), cost_c=("cost_c", "sum"))
    H, C, Hc, Cc = g["hit"].values, g["cost"].values, g["hit_c"].values, g["cost_c"].values
    obs_all = (H.sum() - C.sum()) / C.sum() if C.sum() > 0 else np.nan
    obs_cap = (Hc.sum() - Cc.sum()) / Cc.sum() if Cc.sum() > 0 else np.nan
    obs_diff = obs_cap - obs_all
    rng = np.random.default_rng(seed)
    G = len(g)
    idx = rng.integers(0, G, size=(B, G))
    Ha, Ca, Hcb, Ccb = H[idx].sum(1), C[idx].sum(1), Hc[idx].sum(1), Cc[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        va = np.where(Ca > 0, (Ha - Ca) / Ca, np.nan)
        vc = np.where(Ccb > 0, (Hcb - Ccb) / Ccb, np.nan)
    v = vc - va
    v = v[np.isfinite(v)]
    return dict(obs_all=r4(obs_all), obs_cap=r4(obs_cap), obs_diff=r4(obs_diff),
                ci_low_diff=r4(np.percentile(v, 2.5)) if len(v) else None,
                ci_high_diff=r4(np.percentile(v, 97.5)) if len(v) else None,
                p_diff_gt0=r4((1 + np.sum(v <= 0)) / (len(v) + 1)) if len(v) else None,
                n_valid_draws=int(len(v)))


def bin_table(df, bins, col="n_legs"):
    rows = []
    for lo, hi, lab in bins:
        g = df[(df[col] >= lo) & (df[col] <= hi)]
        if len(g) == 0:
            continue
        roi, _, _ = agg_roi(g)
        rows.append(dict(
            bin=lab, n=int(len(g)), n_dates=int(g.slate_date.nunique()),
            median_legs=float(g.n_legs.median()) if len(g) else None,
            median_markup=r4(g.markup.median()), mean_markup=r4(g.markup.mean()),
            markup_agg=r4(g.fill_price.sum() / g.prod_ask.sum()) if g.prod_ask.sum() > 0 else None,
            median_fill=r6(g.fill_price.median()), median_prod_ask=r6(g.prod_ask.median()),
            median_same_game_share=r4(g.modal_game_share.median()),
            hits=int(g.all_hit.sum()), roi_postfee=r4(roi),
        ))
    return rows


def cap_select(train, candidate_caps=CANDIDATE_CAPS, min_n=20, min_dates=5):
    """Pre-registered cap rule: maximize train aggregate post-fee ROI among caps retaining >=min_n tickets / min_dates; tie -> smallest cap."""
    cand = []
    for cap in candidate_caps:
        g = train[train.n_legs <= cap]
        if len(g) < min_n or g.slate_date.nunique() < min_dates:
            continue
        roi, cost, n = agg_roi(g)
        cand.append(dict(cap=int(cap), n=int(n), n_dates=int(g.slate_date.nunique()),
                         hits=int(g.all_hit.sum()), roi_postfee=r4(roi),
                         mean_markup=r4(g.markup.median())))
    if not cand:
        return None, []
    best = sorted(cand, key=lambda r: (-r["roi_postfee"], r["cap"]))[0]
    return best, cand


def build_fbq033_guard(legs_core, core):
    """Reconstruct FBQ-033 price-band cell set from fs_parlay_legs real-vig panel (no translated_main_fair).
    Cell = sport x market x side x ask band; require cell n>=50 (strict) or >=1 (lenient)."""
    fs = pd.read_parquet(FSLEGS, columns=["sport", "market", "side", "ask", "price_source"])
    rv = fs[fs.price_source != "translated_main_fair"].copy()
    abins = [0, .5, .7, .8, .9, .95, 1.0001]
    alabs = ["b00_50", "b50_70", "b70_80", "b80_90", "b90_95", "b95_100"]
    rv["band"] = pd.cut(rv["ask"], abins, right=False, labels=alabs)
    cells = rv.groupby(["sport", "market", "side", "band"], observed=True).size().reset_index(name="n")
    set50 = set((str(a), str(b), str(c).lower(), str(d))
                for a, b, c, d in cells[cells.n >= 50][["sport", "market", "side", "band"]].values)
    setany = set((str(a), str(b), str(c).lower(), str(d))
                 for a, b, c, d in cells[["sport", "market", "side", "band"]].values)
    ser2mkt = {
        "KXNBAPTS": ("NBA", "pts"), "KXNBAREB": ("NBA", "reb"), "KXNBAAST": ("NBA", "ast"),
        "KXNBA3PT": ("NBA", "tpm"), "KXNHLPTS": ("NHL", "player_points"),
        "KXNFLRECYDS": ("NFL", "player_reception_yds"), "KXNFLREC": ("NFL", "player_receptions"),
        "KXNFLRSHYDS": ("NFL", "player_rush_yds"), "KXNCAAMBGAME": ("NCAAB", "moneyline"),
        "KXNCAAAMBSPREAD": ("NCAAB", "spread"), "KXNCAAAMBSPREAD": ("NCAAB", "spread"),
        "KXNCAAAMBSPREAD": ("NCAAB", "spread"), "KXNCAAAMBSPREAD": ("NCAAB", "spread"),
        "KXNCAAAMBTOTAL": ("NCAAB", "total"), "KXNCAAAMBTOTAL": ("NCAAB", "total"),
    }
    # correct actual series names
    ser2mkt.update({"KXNCAAMBGAME": ("NCAAB", "moneyline"),
                    "KXNCAAMBSPREAD": ("NCAAB", "spread"),
                    "KXNCAAMBTOTAL": ("NCAAB", "total")})

    def band_of(a):
        if not np.isfinite(a):
            return None
        for lo, hi, lab in zip(abins[:-1], abins[1:], alabs):
            if lo <= a < hi:
                return lab
        return None

    lc = legs_core.copy()
    lc["band"] = lc["ask"].map(band_of)
    lc["sm_sport"] = [ser2mkt.get(s, (None, None))[0] for s in lc["series"]]
    lc["sm_market"] = [ser2mkt.get(s, (None, None))[1] for s in lc["series"]]
    keys = list(zip(lc["sm_sport"].astype(str), lc["sm_market"].astype(str),
                    lc["side"].astype(str), lc["band"].astype(str)))
    lc["in_cov50"] = [k in set50 for k in keys]
    lc["in_covany"] = [k in setany for k in keys]
    lc["in_f3"] = lc["market_ticker"].isin(set(F3_TICKERS))
    agg = lc.groupby("ticker").agg(
        n_legs_check=("in_cov50", "size"), n_cov50=("in_cov50", "sum"),
        n_covany=("in_covany", "sum"), n_f3=("in_f3", "sum")).reset_index()
    out = core.merge(agg, on="ticker", how="left")
    out["all_legs_fbq033_cov50"] = out["n_cov50"] == out["n_legs_check"]
    out["any_leg_fbq033_cov50"] = out["n_cov50"] > 0
    out["all_legs_fbq033_covany"] = out["n_covany"] == out["n_legs_check"]
    out["any_leg_fbq033_covany"] = out["n_covany"] > 0
    out["all_legs_f3"] = out["n_f3"] == out["n_legs_check"]
    out["any_leg_f3"] = out["n_f3"] > 0
    meta = dict(
        fbq033_panel_rows=int(len(fs)), real_vig_rows=int(len(rv)),
        translated_main_fair_excluded=int((fs.price_source == "translated_main_fair").sum()),
        cells_total=int(len(cells)), cells_n_ge_50=int((cells.n >= 50).sum()),
        core_leg_mappable_frac=r4(lc["sm_sport"].notna().mean()),
        core_leg_in_cov50_frac=r4(lc["in_cov50"].mean()),
        core_leg_in_covany_frac=r4(lc["in_covany"].mean()),
    )
    return out, meta


def audit_combo_timestamps():
    import re
    tkeys = {"placed_at", "ts_pt", "settled_time", "created_time", "fill_time_utc",
             "accept_ts_utc", "ts_rfq", "filled_at", "fill_ts_utc", "executed_ts",
             "ts_utc", "ts", "placed_pt", "settled_pt"}
    year_counts = {}
    rows_with_ts = 0
    pre_2026 = 0
    def walk(x, out):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in tkeys and isinstance(v, str):
                    m = re.match(r"(\d{4})", v)
                    if m:
                        out.append(m.group(1))
                else:
                    walk(v, out)
        elif isinstance(x, list):
            for v in x:
                walk(v, out)
    with open(f"{ROOT}/data/real_kalshi_combos.jsonl") as fh:
        for line in fh:
            if not line.strip():
                continue
            found = []
            walk(json.loads(line), found)
            if found:
                rows_with_ts += 1
                if any(y < "2026" for y in found):
                    pre_2026 += 1
                for y in found:
                    year_counts[y] = year_counts.get(y, 0) + 1
    return dict(year_counts=year_counts, rows_with_ts=rows_with_ts, pre_2026_rows=pre_2026)


def main():
    global F3_TICKERS, COMBO_TS_AUDIT
    COMBO_TS_AUDIT = audit_combo_timestamps()
    panel = pd.read_parquet(PANEL)
    legs = pd.read_parquet(LEGS)
    f3 = pd.read_parquet(F3)
    F3_TICKERS = set(f3["ticker"].astype(str).unique())
    f3_cov = dict(rows=int(len(f3)), tickers=int(f3["ticker"].nunique()),
                  et_dates=int(f3["slate_date"].nunique()),
                  date_min=str(f3["slate_date"].min()), date_max=str(f3["slate_date"].max()),
                  et_check_all_equal=bool((f3["slate_date"].astype(str) == f3["et_date_check"].astype(str)).all()),
                  f3_gate_pass=bool(f3["slate_date"].nunique() >= 15 and f3["ticker"].nunique() >= 23000),
                  combo_tickers_in_f3=int(sum(str(t).startswith("KXMVECROSSCATEGORY") for t in F3_TICKERS)))

    core = panel[panel["core"]].copy().reset_index(drop=True)
    core, guard_meta = build_fbq033_guard(legs[legs["ticker"].isin(set(core["ticker"]))], core)
    core["log_n_legs"] = np.log(core["n_legs"].astype(float))
    core["log_prod_ask"] = np.log(core["prod_ask"].clip(lower=1e-9))
    core["log_markup"] = np.log(core["markup"].clip(lower=1e-9))
    core["max_game_legs"] = core["modal_game_legs"].astype(float)
    core["posted_mult"] = 1.0 / core["prod_ask"].clip(lower=1e-9)

    # ---------------- data audit / multi-season gate
    audit = dict(
        combo_rows_total=int(len(panel)),
        combos_with_fill=int(panel.fill_price.notna().sum()),
        combos_complete_asks=int(panel.complete_ask.sum()),
        combos_settled=int(panel.settled.sum()),
        core_combos=int(len(core)), core_dates=int(core.slate_date.nunique()),
        core_fill_date_et_dates=int(core.fill_date_et.nunique()),
        core_date_min=str(core.slate_date.min()), core_date_max=str(core.slate_date.max()),
        core_fill_date_et_min=str(core.fill_date_et.min()), core_fill_date_et_max=str(core.fill_date_et.max()),
        core_leg_rows=int(len(legs[legs.ticker.isin(set(core.ticker))])),
        nov2829_core=int(core.slate_date.isin(NO_FIT_DATES).sum()),
        seasons_with_combo_fills="2026-27 partial only (Sep 26-Dec 30 2026 fills; leg-level core Oct 21-Dec 25 2026)",
        pre_2026_combo_fill_rows=int(COMBO_TS_AUDIT["pre_2026_rows"]),
        combo_timestamp_year_counts=COMBO_TS_AUDIT["year_counts"],
        combo_rows_with_fill_timestamp=int(COMBO_TS_AUDIT["rows_with_ts"]),
        multi_season_walk_forward_available=False,
        fs_parlay_legs_seasons=["2023-24", "2024-25", "2025-26"],
        fs_parlay_legs_has_combo_fills=False,
    )

    # ---------------- descriptive markup curve
    desc = dict(
        short_bins=bin_table(core, BINS_SHORT),
        extended_bins=bin_table(core, BINS_EXT),
        same_game_share_bins=[],
        all_core_roi_postfee=r4(agg_roi(core)[0]),
        all_core_hits=int(core.all_hit.sum()),
        markup_quantiles={str(k): r4(v) for k, v in core.markup.quantile([0, .1, .25, .5, .75, .9, 1]).items()},
        n_legs_quantiles={str(k): r4(v) for k, v in core.n_legs.quantile([0, .1, .25, .5, .75, .9, 1]).items()},
    )
    for lo, hi, lab in [(0, .25, "0-0.25"), (.25, .5, "0.25-0.5"), (.5, .75, "0.5-0.75"), (.75, 1.001, ">0.75")]:
        g = core[(core.modal_game_share > lo) & (core.modal_game_share <= hi)]
        roi, _, _ = agg_roi(g)
        desc["same_game_share_bins"].append(dict(
            bin=lab, n=int(len(g)), n_dates=int(g.slate_date.nunique()),
            median_legs=float(g.n_legs.median()) if len(g) else None,
            median_markup=r4(g.markup.median()) if len(g) else None,
            mean_markup=r4(g.markup.mean()) if len(g) else None,
            hits=int(g.all_hit.sum()) if len(g) else 0, roi_postfee=r4(roi) if len(g) else None,
        ))
    # same-game stack split
    sg = []
    for has, lab in [(False, "no_same_game_pair"), (True, "has_same_game_pair")]:
        g = core[(core.same_game_pair_share > 0) == has]
        sg.append(dict(group=lab, n=int(len(g)), n_dates=int(g.slate_date.nunique()),
                       median_legs=float(g.n_legs.median()), median_markup=r4(g.markup.median()),
                       mean_markup=r4(g.markup.mean()), hits=int(g.all_hit.sum()),
                       roi_postfee=r4(agg_roi(g)[0])))
    desc["same_game_pair_split"] = sg

    # ---------------- OLS regressions (full-sample descriptive)
    regs = {}
    specs = {
        "legs_only": (["const", "log_n_legs"], np.column_stack([np.ones(len(core)), core.log_n_legs.values])),
        "legs_plus_product": (["const", "log_n_legs", "log_prod_ask"],
                              np.column_stack([np.ones(len(core)), core.log_n_legs.values, core.log_prod_ask.values])),
        "legs_plus_samegame_product": (["const", "log_n_legs", "modal_game_share", "log_prod_ask"],
                                       np.column_stack([np.ones(len(core)), core.log_n_legs.values,
                                                        core.modal_game_share.values, core.log_prod_ask.values])),
        "legs_plus_sgpair_product": (["const", "log_n_legs", "same_game_pair_share", "log_prod_ask"],
                                     np.column_stack([np.ones(len(core)), core.log_n_legs.values,
                                                      core.same_game_pair_share.values, core.log_prod_ask.values])),
    }
    for name, (cols, X) in specs.items():
        res = ols_cluster(core.log_markup.values, X, core.slate_date.astype(str).values)
        res["cols"] = cols
        regs[name] = res

    # ---------------- walk-forward folds
    core_sorted = core.sort_values(["slate_date", "ticker"]).reset_index(drop=True)
    folds = [
        dict(name="fold1_train_pre_nov16_test_nov16_dec25",
             train_end_excl="2026-11-16", test_start="2026-11-16", test_end="2026-12-25"),
        dict(name="fold2_train_pre_dec03_test_dec03_dec25",
             train_end_excl="2026-12-03", test_start="2026-12-03", test_end="2026-12-25"),
    ]
    fold_results = []
    for fd in folds:
        train = core_sorted[(core_sorted.slate_date < fd["train_end_excl"]) &
                            (~core_sorted.slate_date.isin(NO_FIT_DATES))].copy()
        test = core_sorted[(core_sorted.slate_date >= fd["test_start"]) &
                           (core_sorted.slate_date <= fd["test_end"]) &
                           (~core_sorted.slate_date.isin(NO_FIT_DATES))].copy()
        # curve fit on train only
        Xtr = np.column_stack([np.ones(len(train)), train.log_n_legs.values])
        creg = ols_cluster(train.log_markup.values, Xtr, train.slate_date.astype(str).values)
        # cap selection on train only
        best, cand = cap_select(train)
        cap = best["cap"] if best else None
        # evaluate
        all_metrics = boot_roi_dates(test)
        cap_df = test[test.n_legs <= cap] if cap is not None else test.iloc[0:0]
        cap_metrics = boot_roi_dates(cap_df)
        imp = boot_improvement_dates(test, cap) if cap is not None else {}
        # fee / haircut variants on test: capped vs unfiltered
        variants = {}
        for vname, kwargs in [
            ("mandated_fee", dict(cost_col="allin_mandated", hit_scale=1.0, extra_cost=0.0)),
            ("actual_fee", dict(cost_col="allin_actual", hit_scale=1.0, extra_cost=0.0)),
            ("mandated_plus_1c_rfq", dict(cost_col="allin_mandated", hit_scale=1.0, extra_cost=0.01)),
            ("5pct_payout_haircut", dict(cost_col="allin_mandated", hit_scale=0.95, extra_cost=0.0)),
            ("pre_fee", dict(cost_col="fill_price", hit_scale=1.0, extra_cost=0.0)),
        ]:
            test_cost = test[kwargs["cost_col"]].astype(float) + kwargs["extra_cost"]
            roi_all = float((kwargs["hit_scale"] * test.all_hit.sum() - test_cost.sum()) / test_cost.sum())
            if cap is not None and len(cap_df) > 0:
                tmp_cost = cap_df[kwargs["cost_col"]].astype(float) + kwargs["extra_cost"]
                roi_cap = float((kwargs["hit_scale"] * cap_df.all_hit.sum() - tmp_cost.sum()) / tmp_cost.sum())
                n_cap = int(len(cap_df)); hits_cap = int(cap_df.all_hit.sum()); dates_cap = int(cap_df.slate_date.nunique())
            else:
                roi_cap, n_cap, hits_cap, dates_cap = None, 0, 0, 0
            variants[vname] = dict(roi_all=r4(roi_all), roi_cap=r4(roi_cap),
                                   n_cap=n_cap, hits_cap=hits_cap, dates_cap=dates_cap,
                                   n_all=int(len(test)), hits_all=int(test.all_hit.sum()),
                                   cap_beats_all=(roi_cap is not None and roi_all is not None and roi_cap > roi_all))
        # production baseline B: FBQ-009 published formula on test
        if len(test):
            logM_pred = (0.7613 - 0.1130 * test.max_game_legs.values +
                         0.1332 * test.log_n_legs.values -
                         0.2737 * np.log(test.posted_mult.clip(lower=1e-9).values))
            M_pred = np.clip(np.exp(logM_pred), 0.02, 1.0)
            err_fbq009 = test.log_markup.values - np.log(M_pred)
            err_curve = test.log_markup.values - (creg["beta"][0] + creg["beta"][1] * test.log_n_legs.values)
            prod_base = dict(fbq009_rmse=r4(np.sqrt(np.mean(err_fbq009 ** 2))),
                             fbq009_mae=r4(np.mean(np.abs(err_fbq009))),
                             fold_curve_rmse=r4(np.sqrt(np.mean(err_curve ** 2))),
                             fold_curve_mae=r4(np.mean(np.abs(err_curve))))
        else:
            prod_base = None
        # placebo: random thresholds from candidate grid excluding chosen (2000 draws)
        if cap is not None and len(test):
            rng = np.random.default_rng(SEED + 101)
            grid = [c for c in CANDIDATE_CAPS if c != cap]
            obs_imp = imp["obs_diff"]
            imp_vals = []
            for _ in range(2000):
                rc = int(rng.choice(grid))
                sub = test[test.n_legs <= rc]
                if len(sub) == 0:
                    continue
                r_cap = agg_roi(sub)[0]
                r_all = agg_roi(test)[0]
                if np.isfinite(r_cap) and np.isfinite(r_all):
                    imp_vals.append(r_cap - r_all)
            p_thresh = (1 + sum(v >= obs_imp for v in imp_vals)) / (len(imp_vals) + 1) if imp_vals else None
            # label-shuffle placebo: shuffle n_legs among test tickets, same cap
            rng2 = np.random.default_rng(SEED + 202)
            sh_vals = []
            base = test["n_legs"].values.copy()
            for _ in range(2000):
                perm = rng2.permutation(base)
                m = perm <= cap
                if m.sum() == 0:
                    continue
                cost = test["allin_mandated"].values[m].sum()
                if cost <= 0:
                    continue
                r_cap_s = (test["all_hit"].values[m].sum() - cost) / cost
                sh_vals.append(r_cap_s - agg_roi(test)[0])
            p_shuffle = (1 + sum(v >= obs_imp for v in sh_vals)) / (len(sh_vals) + 1) if sh_vals else None
            placebo = dict(random_threshold_p_ge_obs=r4(p_thresh), n_thresh_draws=len(imp_vals),
                           label_shuffle_p_ge_obs=r4(p_shuffle), n_shuffle_draws=len(sh_vals),
                           placebo_threshold_roi_mean=r4(np.mean(imp_vals)) if imp_vals else None,
                           placebo_threshold_roi_p95=r4(np.percentile(imp_vals, 95)) if imp_vals else None)
        else:
            placebo = None
        fold_results.append(dict(
            name=fd["name"], train_end_excl=fd["train_end_excl"],
            test_start=fd["test_start"], test_end=fd["test_end"],
            train_n=int(len(train)), train_dates=int(train.slate_date.nunique()),
            train_roi_postfee=r4(agg_roi(train)[0]), train_hits=int(train.all_hit.sum()),
            test_n=int(len(test)), test_dates=int(test.slate_date.nunique()),
            test_hits=int(test.all_hit.sum()),
            curve_fit_legs_only=dict(beta=creg["beta"], se=creg["se"], p=creg["p"], cols=["const", "log_n_legs"]),
            chosen_cap=best, cap_candidates=cand,
            unfiltered=all_metrics, capped=cap_metrics, improvement=imp,
            fee_variants=variants, production_baseline=prod_base, placebo=placebo,
        ))

    # ---------------- FBQ-033 guard / F3 guard summary
    guard = {}
    for col in ["all_legs_fbq033_cov50", "any_leg_fbq033_cov50", "all_legs_fbq033_covany",
                "any_leg_fbq033_covany", "all_legs_f3", "any_leg_f3"]:
        sub = core[core[col]]
        guard[col] = dict(n=int(len(sub)), slates=int(sub.slate_date.nunique()),
                          hits=int(sub.all_hit.sum()), roi_postfee=r4(agg_roi(sub)[0]) if len(sub) else None)
    nof = core[~core.slate_date.isin(NO_FIT_DATES)]
    guard["all_core_excl_nov2829"] = dict(n=int(len(nof)), slates=int(nof.slate_date.nunique()))
    guard["strict_guard_pass_ge30_slates"] = bool(guard["all_legs_fbq033_cov50"]["slates"] >= 30)
    guard["lenient_guard_pass_ge30_slates"] = bool(guard["all_legs_fbq033_covany"]["slates"] >= 30)

    # ---------------- multiplicity ledger (confirmatory tests with p)
    tests = []
    for fr in fold_results:
        imp = fr["improvement"]
        if imp and imp.get("p_diff_gt0") is not None:
            tests.append(dict(family="wf_cap_improvement", cell=fr["name"],
                              stat=imp.get("obs_diff"), p=imp.get("p_diff_gt0")))
        if fr["capped"].get("p_gt0") is not None:
            tests.append(dict(family="wf_cap_roi_gt0", cell=fr["name"],
                              stat=fr["capped"].get("obs"), p=fr["capped"].get("p_gt0")))
    # curve slope tests: two-sided p -> one-sided? use two-sided for slope >0
    for name, res in regs.items():
        idx = res["cols"].index("log_n_legs")
        tests.append(dict(family="markup_curve_slope", cell=name,
                          stat=res["beta"][idx], p=res["p"][idx]))
    if regs["legs_plus_sgpair_product"]["cols"]:
        idx = regs["legs_plus_sgpair_product"]["cols"].index("same_game_pair_share")
        tests.append(dict(family="markup_curve_samegame", cell="legs_plus_sgpair_product",
                          stat=regs["legs_plus_sgpair_product"]["beta"][idx],
                          p=regs["legs_plus_sgpair_product"]["p"][idx]))
    ps = [t["p"] for t in tests if t["p"] is not None]
    if ps:
        q = bh_q(ps); hp = holm_adj(ps)
        j = 0
        for t in tests:
            if t["p"] is not None:
                t["bh_q"] = r4(q[j]); t["holm_p"] = r4(hp[j]); j += 1
            else:
                t["bh_q"] = None; t["holm_p"] = None

    out = dict(
        study="DISC-017", seed=SEED, b_boot=B_BOOT,
        verdict_rule="EDGE/DEPLOYABLE FIX requires strict multi-season walk-forward, date-clustered CI lower>0 on cap improvement, BH/Holm, fee/RFQ survival, production baseline comparison, and >=30 qualifying slates in FBQ-033 price-band set; if <30 slates qualify report INCONCLUSIVE.",
        audit=audit, f3_coverage=f3_cov, fbq033_guard=guard, fbq033_guard_meta=guard_meta,
        descriptive=desc, regressions=regs, folds=fold_results,
        multiplicity=dict(n_tests=len(tests), tests=tests),
    )
    with open(OUT_JSON, "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    # compact console summary
    print(json.dumps(dict(
        core=audit["core_combos"], dates=audit["core_dates"], nov2829=audit["nov2829_core"],
        f3_gate=f3_cov["f3_gate_pass"], f3_dates=f3_cov["et_dates"], f3_tickers=f3_cov["tickers"],
        guard={k: v for k, v in guard.items() if isinstance(v, dict)},
        strict_guard_pass=guard["strict_guard_pass_ge30_slates"],
        bins_short=desc["short_bins"],
        reg_legs_only={k: r4(v) if isinstance(v, float) else v for k, v in regs["legs_only"].items() if k in ("beta", "se", "p", "n", "n_clusters")},
        folds=[dict(name=f["name"], train_n=f["train_n"], train_dates=f["train_dates"],
                    test_n=f["test_n"], test_dates=f["test_dates"], cap=f["chosen_cap"],
                    unfiltered=f["unfiltered"], capped=f["capped"], improvement=f["improvement"],
                    fee_variants=f["fee_variants"], production_baseline=f["production_baseline"],
                    placebo=f["placebo"]) for f in fold_results],
    ), indent=1, default=str))


if __name__ == "__main__":
    main()
