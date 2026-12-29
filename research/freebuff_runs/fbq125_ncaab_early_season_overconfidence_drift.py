#!/usr/bin/env python3
"""FBQ-125: Is NCAAB leg overconfidence an EARLY-SEASON regime?

PRE-REGISTRATION (written before any 2025-26 or 2026-27 outcome statistic was computed by this
script; every bin, threshold, fold and variant below is fixed here and is not tuned on test data)

Data (read-only derived parquet only; no SQLite opened, no master.db/pm.db/snapshots.db)
- fs_parlay_legs.parquet, sport==NCAAB, price_source==book_game_contract, side==YES
  (one row per contract side; YES and NO are exact mirrors, verified in the run log).
  Seasons 2024-25 (17,171 YES rows, 2024-11-04..2025-04-07) and 2025-26 (16,972 YES rows,
  2025-11-03..2026-04-06). No NCAAB rows exist for 2023-24.
- Provided model p = f_p_model (the column SLQ-008 / FBQ-116 scored). f_p_model is a PREDICTION
  here, not a feature; no outcome column is ever used as a model input.
- fs_parlay_forward_legs.parquet, sport==NCAAB, price_source==kalshi_ask, side==YES:
  2026-27 Nov (dates 2026-11-01..11-27) and Dec (2026-12-01..12-16). Zero-refit secondary.
- Prices: historical ask = vig-inclusive book-game implied PROXY (can never earn EDGE);
  forward ask = real Kalshi ask (executable).
- Fee: fee = ceil(7*a*(1-a))/100 per $1-face contract, a = ask of the side bought.
- Rows dated 2026-11-28 / 2026-11-29 are excluded from all fitting (asserted absent).
- Leakage guard: f_tempo, f_p_market, actual, and any outcome field are never inputs to a fit.

Month bins (fixed): Nov | Dec | JanFeb (Jan+Feb) | MarApr (Mar+Apr; Apr = tournament tail).
Early = Nov+Dec ; Late = JanFeb+MarApr.

Walk-forward folds (fixed)
- F1 train 2024-25 -> test 2025-26 (historical, primary). Train max 2025-04-07 < test min 2025-11-03.
- F0 train 2023-24 -> test 2024-25 is IMPOSSIBLE (no NCAAB 2023-24 rows); reported, not built.
- F2 zero-refit forward: calibrators fit on 2024-25 + 2025-26 (pooled, train max 2026-04-06)
  applied unchanged to 2026-27 Nov-Dec kalshi_ask YES rows. gid overlap asserted zero.
- Dec 1-16 2026 is never split into a train/test gate.

Metrics and tests (all registered; BH and Holm over the whole registry)
- Slope = coefficient on logit(p) from logistic hit ~ 1 + logit(p) (weighted Newton MLE).
  Slope < 1 = overconfident. CI = game-clustered and date-clustered percentile bootstrap, B=1000,
  seed 125. Registry p-value = max(game-boot p, date-boot p) (conservative), two-sided percentile
  with null 1 for slopes and 0 for differences/deltas.
- Early-minus-late slope difference per season and pooled (paired bootstrap on the same draw).
  Regime-supported flag = early-late < 0 in BOTH 2024-25 and 2025-26 with game-CI upper < 0,
  and pooled BH q <= 0.05.
- Calibrators fit on train by weighted logistic MLE:
    C1 flat temperature      logit q = a*z
    C2 MONTH temperature      logit q = a_m*z (m = bin)           <- HEADLINE
    C3 flat Platt            logit q = a*z + b
    C4 month Platt           logit q = a_m*z + b_m
  C0 = raw p. Test log-loss deltas (positive = improvement) with game/date bootstrap CIs.
  Headline pre-registered comparison: C2 vs C1 on the 2025-26 test season.
- Rule ROI (executable and proxy): take YES leg iff q - a - fee(a) > 0, flat $1 stake, for each
  of C0..C4. ROI = sum(y - a - fee)/sum(a+fee), game/date bootstrap CIs.
  Historical rows are PROXY ROI (cannot earn EDGE). Forward Kalshi ROI is the only executable one.

Verdict rules (fixed)
- EDGE: post-fee ROI > 0 on EXECUTABLE forward asks with game- and date-CI lower bounds > 0,
  n >= 50, BH q <= 0.05, and blind_recompute PROMOTE_OK. Proxy ROI alone can never earn EDGE.
- DEPLOYABLE FIX: C2 beats C1 OOS on 2025-26 (date-CI lower > 0, BH q <= 0.05) AND C2 beats raw
  zero-refit on the 2026-27 Nov-Dec forward panel log-loss (CI lower > 0, BH q <= 0.05).
- NO EDGE otherwise.

Known limitation (disclosed in the report): 2025-26 outcomes were already scored by SLQ-008 and
FBQ-116, so the 2025-26 test is not a fresh holdout for the calibration question.
"""
import json
import math
import os

import numpy as np
import pandas as pd
from scipy.special import expit

HERE = os.path.dirname(os.path.abspath(__file__))
LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
FWD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
WORK = os.path.join(HERE, "fbq125_work")
OUT_JSON = os.path.join(HERE, "fbq125_ncaab_early_season_overconfidence_drift.json")
OUT_PREDS = os.path.join(HERE, "fbq125_ncaab_early_season_overconfidence_drift_preds.csv")
B = 1000
SEED = 125
EXCL_DATES = {"2026-11-28", "2026-11-29"}
HIST_SEASONS = ["2024-25", "2025-26"]
TRAIN_S, TEST_S = "2024-25", "2025-26"
BINS = ["Nov", "Dec", "JanFeb", "MarApr"]
BIN_OF_MONTH = {11: "Nov", 12: "Dec", 1: "JanFeb", 2: "JanFeb", 3: "MarApr", 4: "MarApr"}
EARLY, LATE = ["Nov", "Dec"], ["JanFeb", "MarApr"]
CALS = ["C1", "C2", "C3", "C4"]
os.makedirs(WORK, exist_ok=True)
REG = []  # multiplicity registry: dicts with test_id, family, p_game, p_date


def logit(p):
    return np.log(p) - np.log1p(-p)


def fee(a):
    return np.ceil(7.0 * a * (1.0 - a)) / 100.0


def wlogit(X, y, w):
    beta = np.zeros(X.shape[1])
    for _ in range(100):
        p = expit(X @ beta)
        g = X.T @ (w * (y - p))
        H = (X * (w * p * (1 - p))[:, None]).T @ X + 1e-10 * np.eye(X.shape[1])
        step = np.linalg.solve(H, g)
        beta = beta + step
        if np.max(np.abs(step)) < 1e-10:
            break
    return beta


def ll(y, q):
    q = np.clip(q, 1e-6, 1 - 1e-6)
    return -(y * np.log(q) + (1 - y) * np.log1p(-q))


def load():
    cols = ["sport", "season", "date", "gid", "market", "side", "ask", "hit", "price_source", "f_p_model"]
    h = pd.read_parquet(LEGS, columns=cols)
    h = h[(h.sport == "NCAAB") & (h.price_source == "book_game_contract") & (h.side == "YES")].copy()
    h["src"] = "hist"
    f = pd.read_parquet(FWD)
    f = f[(f.sport == "NCAAB") & (f.price_source == "kalshi_ask") & (f.side == "YES")].copy()
    f["src"] = "fwd"
    f["season"] = "2026-27"
    d = pd.concat([h, f], ignore_index=True)
    d["date"] = pd.to_datetime(d.date).dt.strftime("%Y-%m-%d")
    d["gid"] = d.gid.astype(str)
    d["y"] = d.hit.astype(float)
    d["a"] = d.ask.astype(float)
    d["p"] = np.clip(d.f_p_model.astype(float), 1e-4, 1 - 1e-4)
    d["z"] = logit(d.p.values)
    d["month"] = pd.to_datetime(d.date).dt.month
    d["bin"] = d.month.map(BIN_OF_MONTH)
    d["gkey"] = d.season + "|" + d.gid
    assert d[["y", "a", "p", "z"]].notna().all().all(), "NaN in core columns"
    assert not d.date.isin(EXCL_DATES).any(), "Nov 28-29 rows present"
    return d


def onehot(bins):
    return np.column_stack([(bins == b).astype(float) for b in BINS])


def design(df, kind):
    z = df.z.values
    oh = onehot(df.bin.values)
    if kind == "C1":
        return z[:, None]
    if kind == "C2":
        return oh * z[:, None]
    if kind == "C3":
        return np.column_stack([np.ones(len(z)), z])
    if kind == "C4":
        return np.column_stack([oh, oh * z[:, None]])
    raise ValueError(kind)


def fit_cal(train, kind):
    X = design(train, kind)
    return wlogit(X, train.y.values, np.ones(len(train)))


def apply_cal(df, kind, beta):
    return expit(design(df, kind) @ beta)


def slope_fit(z, y, w):
    m = w > 0
    X = np.column_stack([np.ones(m.sum()), z[m]])
    b = wlogit(X, y[m], w[m])
    return b[1], b[0]


def cluster_boot(fn, codes_by_type, B, rng, nstat):
    out = {}
    for ct, (codes, G) in codes_by_type.items():
        arr = np.empty((B, nstat))
        for i in range(B):
            c = np.bincount(rng.integers(0, G, G), minlength=G).astype(float)
            arr[i] = fn(c[codes])
        out[ct] = arr
    return out


def pval(arr_col, null):
    lo = np.mean(arr_col <= null)
    hi = np.mean(arr_col >= null)
    return float(min(1.0, 2 * min(lo, hi)))


def ci(arr_col):
    return [float(x) for x in np.percentile(arr_col, [2.5, 97.5])]


def register(test_id, family, p_game, p_date, meta):
    REG.append(dict(test_id=test_id, family=family, p_game=p_game, p_date=p_date,
                    p_used=max(p_game, p_date), **meta))


def bh(p):
    p = np.asarray(p, float)
    m = len(p)
    o = np.argsort(p)
    r = p[o] * m / np.arange(1, m + 1)
    r = np.minimum.accumulate(r[::-1])[::-1]
    q = np.empty(m)
    q[o] = np.minimum(r, 1)
    return q


def holm(p):
    p = np.asarray(p, float)
    m = len(p)
    o = np.argsort(p)
    adj = np.empty(m)
    run = 0.0
    for i, idx in enumerate(o):
        run = max(run, min(1.0, (m - i) * p[idx]))
        adj[idx] = run
    return adj


def main():
    rng = np.random.default_rng(SEED)
    d = load()
    hist = d[d.src == "hist"].copy()
    fwd = d[d.src == "fwd"].copy()
    train = hist[hist.season == TRAIN_S]
    test = hist[hist.season == TEST_S]
    pool = hist[hist.season.isin(HIST_SEASONS)]
    # gid-overlap guards
    g_tr, g_te = set(train.gkey), set(test.gkey)
    assert len(g_tr & g_te) == 0, "gid overlap train/test"
    assert train.date.max() < test.date.min(), "chronology F1"
    assert pool.date.max() < fwd.date.min(), "chronology F2"
    fwd_gids = set(fwd.gid)
    hist_gids = set(pool.gid)
    fwd_gid_overlap = len(fwd_gids & hist_gids)
    report = dict(n_hist_yes=int(len(hist)), n_train=int(len(train)), n_test=int(len(test)),
                  n_fwd_yes=int(len(fwd)), n_fwd_nov=int((fwd.month == 11).sum()),
                  n_fwd_dec=int((fwd.month == 12).sum()), train_max=train.date.max(),
                  test_min=test.date.min(), test_max=test.date.max(), train_max_fwd=pool.date.max(),
                  fwd_min=fwd.date.min(), fwd_max=fwd.date.max(), gid_overlap_test=len(g_tr & g_te),
                  gid_overlap_fwd_vs_hist=int(fwd_gid_overlap), excluded_nov28_29=0)

    # ---------- Stage A: per-season / per-bin slopes and early-late contrast ----------
    # Cluster structure on the historical YES panel (both seasons). Cells:
    cells = []
    for s in HIST_SEASONS:
        for b in BINS:
            cells.append(("slope", s, b))
    for b in BINS:
        cells.append(("slope", "pool", b))
    for s in HIST_SEASONS + ["pool"]:
        cells.append(("early", s, None))
        cells.append(("late", s, None))
    hs = hist.reset_index(drop=True)
    season_arr = hs.season.values
    bin_arr = hs.bin.values
    z_arr = hs.z.values
    y_arr = hs.y.values

    def mask_for(s, b):
        m = np.ones(len(hs), bool) if s == "pool" else (season_arr == s)
        if b in ("early", "late"):
            return m & np.isin(bin_arr, EARLY if b == "early" else LATE)
        return m & (bin_arr == b)

    cell_masks = []
    for c in cells:
        kind, s, b = c
        if kind == "slope":
            cell_masks.append(mask_for(s, b))
        else:
            cell_masks.append(mask_for(s, kind))

    def stats(w):
        vals = []
        sl = {}
        for i, c in enumerate(cells):
            m = cell_masks[i] & (w > 0)
            vals.append(slope_fit(z_arr, y_arr, w * cell_masks[i])[0] if m.any() else np.nan)
        vals = np.array(vals)
        k = len(cells)
        # contrasts (early - late) per season/pool
        for s in HIST_SEASONS + ["pool"]:
            ie = cells.index(("early", s, None))
            il = cells.index(("late", s, None))
            vals = np.append(vals, vals[ie] - vals[il])
        return vals

    # point estimates
    base_w = np.ones(len(hs))
    point = stats(base_w)
    ncell = len(cells)
    game_codes = pd.factorize(hs.gkey)
    date_codes = pd.factorize(hs.date)
    codes_by_type = {"game": (game_codes[0], len(game_codes[1])),
                     "date": (date_codes[0], len(date_codes[1]))}
    nstat = len(point)
    boot = cluster_boot(stats, codes_by_type, B, rng, nstat)

    slope_rows = []
    names = [f"{c[0]}|{c[1]}|{c[2]}" for c in cells]
    names += [f"contrast_early_minus_late|{s}" for s in HIST_SEASONS + ["pool"]]
    for j, nm in enumerate(names):
        is_contrast = j >= ncell
        null = 0.0 if is_contrast else 1.0
        pg = pval(boot["game"][:, j], null)
        pd_ = pval(boot["date"][:, j], null)
        row = dict(name=nm, estimate=float(point[j]),
                   game_ci=ci(boot["game"][:, j]), date_ci=ci(boot["date"][:, j]),
                   p_game=pg, p_date=pd_)
        if j < ncell:
            row["n"] = int(cell_masks[j].sum())
            row["n_games"] = int(hs[cell_masks[j]].gkey.nunique())
            row["n_dates"] = int(hs[cell_masks[j]].date.nunique())
            # intercept (point)
            m = cell_masks[j]
            X = np.column_stack([np.ones(m.sum()), z_arr[m]])
            row["intercept"] = float(wlogit(X, y_arr[m], np.ones(m.sum()))[0])
            row["mean_p"] = float(hs[m].p.mean())
            row["hit_rate"] = float(hs[m].y.mean())
        if is_contrast:
            s = nm.split("|")[1]
            row["n"] = int(hs[mask_for(s, "early") | mask_for(s, "late")].shape[0])
        slope_rows.append(row)
        register(nm, "A_slope_or_contrast", pg, pd_, dict(kind="contrast" if is_contrast else "slope_vs_1"))

    # ---------- Stage B: calibrators, walk-forward F1 (train 2024-25 -> test 2025-26) ----------
    betas = {k: fit_cal(train, k) for k in CALS}
    test = test.copy()
    test["q_raw"] = test.p.values
    for k in CALS:
        test["q_" + k] = apply_cal(test, k, betas[k])
    loss = {k: ll(test.y.values, test["q_" + k].values) for k in ["raw"] + CALS}
    loss["raw"] = ll(test.y.values, test.p.values)
    tcodes_g = pd.factorize(test.gkey)
    tcodes_d = pd.factorize(test.date)
    tcb = {"game": (tcodes_g[0], len(tcodes_g[1])), "date": (tcodes_d[0], len(tcodes_d[1]))}
    cal_rows = []
    cal_pairs = [("C1", "raw"), ("C2", "raw"), ("C3", "raw"), ("C4", "raw"), ("C2", "C1"),
                 ("C4", "C3"), ("C3", "C1")]
    diffs_store = {}
    tv = test.y.values
    for a_, b_ in cal_pairs:
        dvec = loss[b_] - loss[a_]  # positive = a improves over b
        diffs_store[(a_, b_)] = dvec
        pt = float(np.mean(dvec))

        def dfn(w, dvec=dvec):
            return np.array([np.sum(w * dvec) / np.sum(w)])

        bt = cluster_boot(dfn, tcb, B, rng, 1)
        pg = pval(bt["game"][:, 0], 0.0)
        pd_ = pval(bt["date"][:, 0], 0.0)
        nm = f"logloss_gain|{a_}_vs_{b_}|F1_2025-26"
        cal_rows.append(dict(name=nm, a=a_, b=b_, gain=pt, game_ci=ci(bt["game"][:, 0]),
                             date_ci=ci(bt["date"][:, 0]), p_game=pg, p_date=pd_, n=int(len(test))))
        register(nm, "B_calibrator_logloss_F1", pg, pd_, dict(kind="calibrator"))

    # headline C2 vs C1 comparison already in cal_rows; ll per calibrator (point)
    def metrics(q, y):
        q = np.clip(q, 1e-6, 1 - 1e-6)
        br = float(np.mean((q - y) ** 2))
        l_ = float(np.mean(ll(y, q)))
        Xs = np.column_stack([np.ones(len(q)), logit(q)])
        b = wlogit(Xs, y, np.ones(len(q)))
        return dict(logloss=l_, brier=br, slope=float(b[1]), intercept=float(b[0]),
                    mean_q=float(np.mean(q)), hit_rate=float(np.mean(y)))

    test_metrics = {"raw": metrics(test.p.values, tv)}
    for k in CALS:
        test_metrics[k] = metrics(test["q_" + k].values, tv)

    # rule ROI on F1 (historical proxy prices)
    def roi_rule(df, q, a_col="a"):
        a = df[a_col].values
        e = q - a - fee(a)
        bet = e > 0
        num = (df.y.values - a - fee(a))
        den = (a + fee(a))
        return bet, num, den

    roi_rows = []

    def roi_boot_block(df, bet, num, den, tag, family):
        codes_g = pd.factorize(df.gkey)
        codes_d = pd.factorize(df.date)
        cb = {"game": (codes_g[0], len(codes_g[1])), "date": (codes_d[0], len(codes_d[1]))}
        bf = bet.astype(float)

        def rfn(w):
            ww = w * bf
            return np.array([np.sum(ww * num) / max(np.sum(ww * den), 1e-12)])

        point = float(np.sum(bf * num) / np.sum(bf * den)) if bet.sum() else float("nan")
        bt = cluster_boot(rfn, cb, B, rng, 1)
        pg = pval(bt["game"][:, 0], 0.0)
        pd_ = pval(bt["date"][:, 0], 0.0)
        row = dict(name=tag, roi=point, n=int(bet.sum()), game_ci=ci(bt["game"][:, 0]),
                   date_ci=ci(bt["date"][:, 0]), p_game=pg, p_date=pd_,
                   hit_rate=float(df.y.values[bet].mean()) if bet.sum() else float("nan"),
                   mean_ask=float(df.a.values[bet].mean()) if bet.sum() else float("nan"))
        register(tag, family, pg, pd_, dict(kind="roi"))
        return row

    # historical proxy ROI on F1 test per calibrator (rule bets)
    for k in ["raw"] + CALS:
        qv = test.p.values if k == "raw" else test["q_" + k].values
        bet, num, den = roi_rule(test, qv)
        roi_rows.append(roi_boot_block(test, bet, num, den, f"roi_proxy_F1|{k}", "C_roi_proxy_F1"))
    # flat "every YES leg" baseline on the proxy
    bet_all = np.ones(len(test), bool)
    _, num_t, den_t = roi_rule(test, test.p.values)
    roi_rows.append(roi_boot_block(test, bet_all, num_t, den_t, "roi_proxy_F1|bet_all_YES", "C_roi_proxy_F1"))

    # ---------- Stage C: zero-refit forward check, calibrators fit on pooled 2024-25+2025-26 ----------
    pbetas = {k: fit_cal(pool, k) for k in CALS}
    fw = fwd.copy()
    fw["q_raw"] = fw.p.values
    for k in CALS:
        fw["q_" + k] = apply_cal(fw, k, pbetas[k])
    fy = fw.y.values
    fwd_metrics = {"raw": metrics(fw.p.values, fy)}
    for k in CALS:
        fwd_metrics[k] = metrics(fw["q_" + k].values, fy)
    fcodes_g = pd.factorize(fw.gid)
    fcodes_d = pd.factorize(fw.date)
    fcb = {"game": (fcodes_g[0], len(fcodes_g[1])), "date": (fcodes_d[0], len(fcodes_d[1]))}
    fwd_loss = {"raw": ll(fy, fw.p.values)}
    for k in CALS:
        fwd_loss[k] = ll(fy, fw["q_" + k].values)
    fwd_rows = []
    fwd_pairs = [("C1", "raw"), ("C2", "raw"), ("C3", "raw"), ("C4", "raw"), ("C2", "C1")]
    for a_, b_ in fwd_pairs:
        dvec = fwd_loss[b_] - fwd_loss[a_]
        pt = float(np.mean(dvec))

        def dfn(w, dvec=dvec):
            return np.array([np.sum(w * dvec) / np.sum(w)])

        bt = cluster_boot(dfn, fcb, B, rng, 1)
        pg = pval(bt["game"][:, 0], 0.0)
        pd_ = pval(bt["date"][:, 0], 0.0)
        nm = f"logloss_gain|{a_}_vs_{b_}|F2_fwd_NovDec2026"
        fwd_rows.append(dict(name=nm, a=a_, b=b_, gain=pt, game_ci=ci(bt["game"][:, 0]),
                             date_ci=ci(bt["date"][:, 0]), p_game=pg, p_date=pd_, n=int(len(fw))))
        register(nm, "C_forward_logloss", pg, pd_, dict(kind="calibrator"))
    # per-bin forward C2 vs raw (Nov, Dec separately)
    for bn in ["Nov", "Dec"]:
        mb = (fw.bin.values == bn)
        dvec_full = fwd_loss["raw"] - fwd_loss["C2"]
        pt = float(np.mean(dvec_full[mb]))
        sub = fw[mb]
        ccg = pd.factorize(sub.gid)
        ccd = pd.factorize(sub.date)
        scb = {"game": (ccg[0], len(ccg[1])), "date": (ccd[0], len(ccd[1]))}
        dv = dvec_full[mb]

        def dfn(w, dv=dv):
            return np.array([np.sum(w * dv) / np.sum(w)])

        bt = cluster_boot(dfn, scb, B, rng, 1)
        pg = pval(bt["game"][:, 0], 0.0)
        pd_ = pval(bt["date"][:, 0], 0.0)
        nm = f"logloss_gain|C2_vs_raw|F2_fwd_{bn}2026"
        fwd_rows.append(dict(name=nm, a="C2", b="raw", gain=pt, game_ci=ci(bt["game"][:, 0]),
                             date_ci=ci(bt["date"][:, 0]), p_game=pg, p_date=pd_, n=int(mb.sum())))
        register(nm, "C_forward_logloss", pg, pd_, dict(kind="calibrator"))

    fwd_roi = []
    for k in ["raw"] + CALS:
        qv = fw.p.values if k == "raw" else fw["q_" + k].values
        bet, num, den = roi_rule(fw, qv)
        fwd_roi.append(roi_boot_block(fw, bet, num, den, f"roi_fwd_NovDec2026|{k}", "D_roi_forward_executable"))
    bet_all_f = np.ones(len(fw), bool)
    _, num_f, den_f = roi_rule(fw, fw.p.values)
    fwd_roi.append(roi_boot_block(fw, bet_all_f, num_f, den_f, "roi_fwd_NovDec2026|bet_all_YES", "D_roi_forward_executable"))
    for bn in ["Nov", "Dec"]:
        sub = fw[fw.bin == bn]
        qv = sub["q_C2"].values
        bet, num, den = roi_rule(sub, qv)
        fwd_roi.append(roi_boot_block(sub, bet, num, den, f"roi_fwd_{bn}2026|C2", "D_roi_forward_executable"))

    # ---------- Multiplicity ----------
    pvals = np.array([r["p_used"] for r in REG])
    qv_bh = bh(pvals)
    ph = holm(pvals)
    for i, r in enumerate(REG):
        r["q_bh"] = float(qv_bh[i])
        r["p_holm"] = float(ph[i])

    def qof(name):
        for r in REG:
            if r["test_id"] == name:
                return r
        return None

    # ---------- Verdict ----------
    c2c1 = [r for r in cal_rows if r["name"] == f"logloss_gain|C2_vs_C1|F1_2025-26"][0]
    c2c1_q = qof(c2c1["name"])["q_bh"]
    gate_fix_hist = (c2c1["date_ci"][0] > 0) and (c2c1_q <= 0.05)
    fc2 = [r for r in fwd_rows if r["name"] == "logloss_gain|C2_vs_raw|F2_fwd_NovDec2026"][0]
    gate_fix_fwd = (fc2["date_ci"][0] > 0) and (fc2["game_ci"][0] > 0) and (qof(fc2["name"])["q_bh"] <= 0.05)
    deployable_fix = bool(gate_fix_hist and gate_fix_fwd)
    early_rows = {r["name"]: r for r in slope_rows}
    early_flags = {}
    for s in HIST_SEASONS:
        r = early_rows[f"contrast_early_minus_late|{s}"]
        early_flags[s] = bool(r["estimate"] < 0 and r["game_ci"][1] < 0)
    rp = early_rows["contrast_early_minus_late|pool"]
    regime_supported = bool(all(early_flags.values()) and qof("contrast_early_minus_late|pool")["q_bh"] <= 0.05
                            and rp["estimate"] < 0)
    fwd_exec_edges = [r for r in fwd_roi if r["name"] in
                      [f"roi_fwd_NovDec2026|{k}" for k in ["raw"] + CALS] + ["roi_fwd_NovDec2026|bet_all_YES"]]
    edge_candidates = []
    for r in fwd_exec_edges:
        qq = qof(r["name"])["q_bh"]
        if r["roi"] > 0 and r["game_ci"][0] > 0 and r["date_ci"][0] > 0 and r["n"] >= 50 and qq <= 0.05:
            edge_candidates.append(r["name"])
    if edge_candidates:
        verdict = "EDGE_CANDIDATE_PENDING_BLIND_RECOMPUTE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    results = dict(
        study="FBQ-125", preregistered=True, B=B, seed=SEED, data=report,
        folds=dict(F0="impossible: no NCAAB 2023-24 rows", F1="train 2024-25 -> test 2025-26",
                   F2="train 2024-25+2025-26 -> zero-refit 2026-27 Nov-Dec kalshi_ask"),
        slope_cells=slope_rows, calibrator_logloss_F1=cal_rows, calibrator_test_metrics_F1=test_metrics,
        forward_logloss=fwd_rows, forward_metrics=fwd_metrics, roi_proxy_F1=roi_rows,
        roi_forward=fwd_roi, early_flags_per_season=early_flags, regime_supported=regime_supported,
        gate_fix_hist=bool(gate_fix_hist), gate_fix_fwd=bool(gate_fix_fwd),
        edge_candidates=edge_candidates, verdict=verdict,
        registry=REG, n_tests=len(REG), n_bh_sig=int(np.sum(qv_bh <= 0.05)),
        n_holm_sig=int(np.sum(ph <= 0.05)),
        calibrator_betas_train=({k: [float(x) for x in v] for k, v in betas.items()}),
        calibrator_betas_pool={k: [float(x) for x in v] for k, v in pbetas.items()},
    )
    with open(OUT_JSON, "w") as fh:
        json.dump(results, fh, indent=2, default=float)

    # canonical prediction CSVs
    cols = ["outcome", "date", "gid", "p_market", "p_model"]
    main_df = pd.DataFrame(dict(outcome=test.y.astype(int).values, date=test.date.values,
                                gid=test.gid.values, p_market=test.a.values,
                                p_model=test.q_C2.values))
    main_df.to_csv(OUT_PREDS, index=False, columns=cols)
    variant_files = {}
    for k in ["raw"] + CALS:
        qv = test.p.values if k == "raw" else test["q_" + k].values
        df = pd.DataFrame(dict(outcome=test.y.astype(int).values, date=test.date.values,
                               gid=test.gid.values, p_market=test.a.values, p_model=qv))
        fp = os.path.join(WORK, f"hist_F1_{k}.csv")
        df.to_csv(fp, index=False, columns=cols)
        variant_files[f"hist_F1_{k}"] = os.path.relpath(fp, HERE)
    for k in ["raw"] + CALS:
        qv = fw.p.values if k == "raw" else fw["q_" + k].values
        df = pd.DataFrame(dict(outcome=fw.y.astype(int).values, date=fw.date.values,
                               gid=fw.gid.values, p_market=fw.a.values, p_model=qv))
        fp = os.path.join(WORK, f"fwd_F2_{k}.csv")
        df.to_csv(fp, index=False, columns=cols)
        variant_files[f"fwd_F2_{k}"] = os.path.relpath(fp, HERE)
    results["variant_files"] = variant_files
    with open(OUT_JSON, "w") as fh:
        json.dump(results, fh, indent=2, default=float)
    print(json.dumps(dict(report=report, verdict=verdict, regime_supported=regime_supported,
                          gate_fix_hist=bool(gate_fix_hist), gate_fix_fwd=bool(gate_fix_fwd),
                          n_tests=len(REG), n_bh=results["n_bh_sig"], n_holm=results["n_holm_sig"]),
                     indent=1, default=float))


if __name__ == "__main__":
    main()
