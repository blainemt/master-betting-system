

# -----------------------------------------------------------------------------
# Stage A: monotonicity, arbitrage, middles at every pregame snapshot
# -----------------------------------------------------------------------------
def stage_a(w, G, smoke=False):
    q = w.merge(G[["ticker", "yes_hit", "void"]], on="ticker", how="left")
    q = q[(q.yes_ask > 0) & (q.yes_ask < 1) & (q.no_ask > 0) & (q.no_ask < 1)]
    pairs = []
    for (snap, lad), g in q.groupby(["snapshot_id", "ladder"], sort=False):
        if len(g) < 2:
            continue
        g = g.sort_values("thr")
        ks = g.thr.values; ya = g.yes_ask.values; na = g.no_ask.values; yb = g.yes_bid.values; nb = g.no_bid.values
        yh = g.yes_hit.values; vd = g.void.values
        mids = mid_prob(ya, yb)
        n = len(g)
        for i in range(n):
            for j in range(i + 1, n):
                if ks[j] <= ks[i]:
                    continue
                # i = low rung, j = high rung
                arb_cost = ya[i] + na[j] + kalshi_fee(ya[i]) + kalshi_fee(na[j])
                short_mid_cost = ya[j] + na[i] + kalshi_fee(ya[j]) + kalshi_fee(na[i])
                settled = (yh[i] in (0, 1, 0.0, 1.0)) and (yh[j] in (0, 1, 0.0, 1.0)) and not bool(vd[i]) and not bool(vd[j])
                mid_hit = np.nan; payoff = np.nan
                if settled:
                    mid_hit = float(yh[i] == 1 and yh[j] == 0)
                    payoff = 1.0 + mid_hit
                pairs.append((snap, lad, g.sport.iloc[0], g.series.iloc[0], g.date.iloc[0], g.game.iloc[0], float(g.minutes_to_tip.iloc[0]),
                              ks[i], ks[j], j - i == 1, ya[i], na[i], ya[j], na[j], yb[i], yb[j], mids[i], mids[j],
                              arb_cost, short_mid_cost, ya[j] > ya[i] + 1e-9, na[i] > na[j] + 1e-9,
                              mids[j] > mids[i] + 1e-9, settled, mid_hit, payoff))
    cols = ["snapshot_id", "ladder", "sport", "series", "date", "game", "minutes_to_tip", "k_low", "k_high", "adjacent",
            "yes_ask_low", "no_ask_low", "yes_ask_high", "no_ask_high", "yes_bid_low", "yes_bid_high", "mid_low", "mid_high",
            "middle_cost_allin", "short_middle_cost_allin", "yes_ask_violation", "no_ask_violation", "mid_violation",
            "settled", "middle_hit", "middle_payoff"]
    P = pd.DataFrame(pairs, columns=cols)
    res = {"pair_observations": int(len(P))}
    if not len(P):
        return P, res
    P["middle_pnl"] = P["middle_payoff"] - P["middle_cost_allin"]
    P["middle_cost_gross"] = P["yes_ask_low"] + P["no_ask_high"]
    res["ladder_snapshots"] = int(P.groupby(["snapshot_id", "ladder"]).ngroups)
    res["ladders"] = int(P.ladder.nunique())
    res["strict_monotonicity_arb_middle_cost_lt_1"] = int((P.middle_cost_allin < 1.0 - 1e-9).sum())
    res["strict_arb_distinct_pairs"] = int(P[P.middle_cost_allin < 1.0 - 1e-9].groupby(["ladder", "k_low", "k_high"]).ngroups)
    res["strict_arb_distinct_ladders"] = int(P[P.middle_cost_allin < 1.0 - 1e-9].ladder.nunique())
    res["middle_cost_gross_lt_1_before_fees"] = int((P.middle_cost_gross < 1.0 - 1e-9).sum())
    res["short_middle_cost_lt_1_NOT_guaranteed"] = int((P.short_middle_cost_allin < 1.0 - 1e-9).sum())
    res["yes_ask_monotonicity_violations"] = int(P.yes_ask_violation.sum())
    res["no_ask_monotonicity_violations"] = int(P.no_ask_violation.sum())
    res["midpoint_only_violations"] = int((P.mid_violation & ~P.yes_ask_violation).sum())
    res["midpoint_violations_total"] = int(P.mid_violation.sum())
    res["ask_violations_that_are_executable_arbs"] = int(((P.yes_ask_violation | P.no_ask_violation) & (P.middle_cost_allin < 1.0)).sum())
    res["min_middle_cost_allin"] = float(P.middle_cost_allin.min())
    qs = P.middle_cost_allin.quantile([0.01, 0.05, 0.1, 0.25, 0.5]).to_dict()
    res["middle_cost_allin_quantiles"] = {str(k): float(v) for k, v in qs.items()}
    # realized EV of middles by cost bucket (all snapshots; and first occurrence per pair)
    buckets = [(0, 1.0), (1.0, 1.02), (1.02, 1.05), (1.05, 1.10), (1.10, 1.20), (1.20, 1.40), (1.40, 3.0)]
    def tab(D, label):
        out = []
        S = D[D.settled]
        for lo, hi in buckets:
            d = S[(S.middle_cost_allin >= lo - 1e-12) & (S.middle_cost_allin < hi - 1e-12)]
            r = {"cost_bucket": f"[{lo:.2f},{hi:.2f})", "n_pair_obs": int(len(d))}
            if len(d):
                r.update({"middle_hit_rate": float(d.middle_hit.mean()), "mean_cost_allin": float(d.middle_cost_allin.mean()),
                          "mean_payoff": float(d.middle_payoff.mean()), "realized_ev_per_middle": float(d.middle_pnl.mean()),
                          "n_ladders": int(d.ladder.nunique())})
                t, df = min_cluster_t(d.middle_pnl.values, d.game.values, d.date.values)
                r["t_min_cluster"] = t
            out.append(r)
        return {"scope": label, "rows": out}
    first = P.sort_values("snapshot_id").drop_duplicates(["ladder", "k_low", "k_high"], keep="last")
    res["middle_ev_all_snapshots"] = tab(P, "all_snapshot_pair_observations")
    res["middle_ev_decision_last_snapshot_per_pair"] = tab(first, "last_pregame_snapshot_per_pair")
    res["middle_ev_adjacent_decision"] = tab(first[first.adjacent], "adjacent_pairs_last_snapshot")
    by = []
    for s, d in first[first.settled].groupby("series"):
        by.append({"series": s, "n": int(len(d)), "middle_hit_rate": float(d.middle_hit.mean()), "mean_cost": float(d.middle_cost_allin.mean()),
                   "ev": float(d.middle_pnl.mean()), "min_cost": float(d.middle_cost_allin.min())})
    res["middle_by_series_decision"] = by
    return P, res

# -----------------------------------------------------------------------------
# Decision snapshot ladders and rung table
# -----------------------------------------------------------------------------
def decision_rungs(w):
    cnt = w.groupby(["ladder", "snapshot_id"]).agg(n=("thr", "nunique"), mtt=("minutes_to_tip", "max")).reset_index()
    cnt = cnt[cnt.n >= 2]
    late = cnt[cnt.mtt >= 30].sort_values("snapshot_id").groupby("ladder").tail(1)
    rest = cnt[~cnt.ladder.isin(set(late.ladder))].sort_values("snapshot_id").groupby("ladder").tail(1)
    dec = pd.concat([late, rest])
    dec["decision_rule"] = np.where(dec.mtt >= 30, "latest_snapshot_ge30min_to_tip", "latest_snapshot_available")
    D = w.merge(dec[["ladder", "snapshot_id", "decision_rule"]], on=["ladder", "snapshot_id"], how="inner")
    D = D.drop_duplicates(["ladder", "thr"])
    return D, dec

def build_rung_table(D, G, H, home_map, team_dates, smoke=False):
    D = D.merge(G, on="ticker", how="left")
    D = D[(D.yes_ask > 0) & (D.yes_ask < 1) & (D.no_ask > 0) & (D.no_ask < 1)].copy()
    D["mid"] = mid_prob(D.yes_ask.values, D.yes_bid.values)
    D["n_rungs"] = D.groupby("ladder")["thr"].transform("nunique")
    D = D[D.n_rungs >= 2].copy()
    D = D.sort_values(["ladder", "thr"]).reset_index(drop=True)
    loo = np.full(len(D), np.nan); fam = np.array([None] * len(D), dtype=object); dsp = np.full(len(D), np.nan)
    full_mu = np.full(len(D), np.nan); full_disp = np.full(len(D), np.nan); full_err = np.full(len(D), np.nan)
    for lad, idx in D.groupby("ladder").groups.items():
        idx = np.asarray(idx)
        ks = D.loc[idx, "thr"].values; mids = D.loc[idx, "mid"].values
        o, f, dp = ladder_loo(ks, mids)
        loo[idx] = o; fam[idx] = f; dsp[idx] = dp
        prm, err = ladder_full_fit(ks, mids)
        if prm is not None:
            full_mu[idx] = prm[1]; full_disp[idx] = prm[2] if prm[0] != "pois" else 0.0; full_err[idx] = err
    D["p_ladder_loo"] = loo; D["loo_family"] = fam; D["loo_disp"] = dsp
    D["ladder_mu"] = full_mu; D["ladder_disp"] = full_disp; D["ladder_fit_err"] = full_err
    D["rung_rank"] = D.groupby("ladder")["thr"].rank(method="first")
    D["rung_pos"] = (D["rung_rank"] - 1) / (D["n_rungs"] - 1).clip(lower=1)
    D["bucket"] = rung_bucket(D.yes_ask.values)
    # historical features per (sport, pid, date, stat)
    cache = {}
    feats = []
    for r in D.itertuples(index=False):
        key = (r.sport, r.pid, r.pteam, r.date, r.stat)
        if key not in cache:
            cache[key] = hist_features(H, home_map, team_dates, r.sport, r.pid, r.pteam, r.date, r.stat)
        feats.append(cache[key])
    F = pd.DataFrame(feats, index=D.index)
    D = pd.concat([D, F], axis=1)
    D["thr_vs_prior_mean"] = D["thr"] / D["prior_mean"].replace(0, np.nan) if "prior_mean" in D else np.nan
    D["thr_vs_ladder_mu"] = D["thr"] / D["ladder_mu"].replace(0, np.nan)
    D["loo_resid_mid"] = D["mid"] - D["p_ladder_loo"]
    D["loo_resid_ask"] = D["p_ladder_loo"] - D["yes_ask"]
    D["no_hit"] = np.where(D.yes_hit.isin([0, 1]), 1 - D.yes_hit.astype(float), np.nan)
    D["graded"] = D.yes_hit.isin([0, 1]) & ~D.void.fillna(False).astype(bool)
    return D

FEATURES = ["yes_ask", "yes_bid", "no_ask", "spread_yes", "mid", "thr", "log_thr", "n_rungs", "rung_pos", "p_ladder_loo", "loo_resid_mid",
            "ladder_mu", "ladder_disp", "loo_disp", "thr_vs_ladder_mu", "thr_vs_prior_mean", "minutes_to_tip",
            "n_prior", "prior_mean", "prior_vmr", "prior_sd", "prior_p90_rate", "prior_breakout_rate", "prior_dud_rate", "prior_zero_rate",
            "prior_skew", "l5_mean", "l5_vs_season", "prior_min_mean", "prior_min_sd", "l5_min", "min_trend", "prior_blowout_rate",
            "stat_in_blowouts", "prior_margin_mean", "prior_team_pace", "dnp_rate_prior", "rest_days", "b2b", "home",
            "is_nhl", "st_pts", "st_reb", "st_ast", "st_tpm"]

def feature_matrix(D):
    X = pd.DataFrame(index=D.index)
    D = D.copy()
    D["spread_yes"] = D["yes_ask"] - D["yes_bid"]
    D["log_thr"] = np.log(D["thr"].clip(lower=1))
    D["is_nhl"] = (D["sport"] == "NHL").astype(float)
    for st in ("pts", "reb", "ast", "tpm"):
        D["st_" + st] = (D["stat"] == st).astype(float)
    for f in FEATURES:
        X[f] = pd.to_numeric(D[f], errors="coerce") if f in D else np.nan
    return X.astype(float).values

# -----------------------------------------------------------------------------
# Stage B: walk-forward market-anchored models
# -----------------------------------------------------------------------------
class ResidualNet:
    def __init__(self, device, seed=0, epochs=80):
        self.device = device; self.seed = seed; self.epochs = epochs
    def fit(self, X, y, base):
        import torch
        torch.manual_seed(self.seed)
        self.mu = np.nanmean(X, 0); self.sd = np.nanstd(X, 0) + 1e-6
        Xz = np.nan_to_num((X - self.mu) / self.sd, nan=0.0)
        Xt = torch.tensor(Xz, dtype=torch.float32, device=self.device)
        yt = torch.tensor(y, dtype=torch.float32, device=self.device)
        bt = torch.tensor(base, dtype=torch.float32, device=self.device)
        self.net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 64), torch.nn.ReLU(), torch.nn.Dropout(0.1),
                                       torch.nn.Linear(64, 32), torch.nn.ReLU(), torch.nn.Linear(32, 1)).to(self.device)
        torch.nn.init.zeros_(self.net[-1].weight); torch.nn.init.zeros_(self.net[-1].bias)
        opt = torch.optim.Adam(self.net.parameters(), lr=2e-3, weight_decay=3e-3)
        lossf = torch.nn.BCEWithLogitsLoss()
        n = len(Xt); bs = 4096
        self.net.train()
        for ep in range(self.epochs):
            perm = torch.randperm(n, device=self.device)
            for s0 in range(0, n, bs):
                idx = perm[s0:s0 + bs]
                opt.zero_grad()
                d = self.net(Xt[idx]).squeeze(1).clamp(-3, 3)
                loss = lossf(bt[idx] + d, yt[idx]) + 1e-3 * (d ** 2).mean()
                loss.backward(); opt.step()
        return self
    def predict(self, X, base):
        import torch
        self.net.eval()
        Xz = np.nan_to_num((X - self.mu) / self.sd, nan=0.0)
        with torch.no_grad():
            Xt = torch.tensor(Xz, dtype=torch.float32, device=self.device)
            d = self.net(Xt).squeeze(1).clamp(-3, 3).cpu().numpy()
        return expit(base + d)

def xgb_fit_predict(Xtr, ytr, btr, Xte, bte, gpu, rounds=300):
    import xgboost as xgb
    dtr = xgb.DMatrix(Xtr, label=ytr, base_margin=btr)
    dte = xgb.DMatrix(Xte, base_margin=bte)
    params = {"objective": "binary:logistic", "max_depth": 3, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
              "lambda": 5.0, "min_child_weight": 20, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": 17}
    bst = xgb.train(params, dtr, num_boost_round=rounds)
    return bst.predict(dte)

def cat_fit_predict(Xtr, ytr, btr, Xte, bte, gpu, rounds=400):
    from catboost import CatBoostClassifier, Pool
    tr = Pool(Xtr, ytr, baseline=btr)
    te = Pool(Xte, baseline=bte)
    m = CatBoostClassifier(iterations=rounds, depth=4, learning_rate=0.05, l2_leaf_reg=10, loss_function="Logloss",
                           task_type="GPU" if gpu else "CPU", verbose=False, random_seed=17, allow_writing_files=False)
    m.fit(tr)
    return m.predict_proba(te)[:, 1]

def walk_forward(D, device, gpu, smoke=False):
    G = D[D.graded].copy().reset_index(drop=True)
    X = feature_matrix(G)
    y_yes = G.yes_hit.values.astype(float)
    y_no = 1 - y_yes
    b_yes = logit(G.yes_ask.values)
    b_no = logit(G.no_ask.values)
    dates = sorted(G.date.unique())
    start_idx = max(2, int(len(dates) * 0.3))
    n_blocks = 3 if smoke else 7
    blocks = [b for b in np.array_split(np.array(dates[start_idx:]), n_blocks) if len(b)]
    models = ["xgb", "cat", "nn", "ensemble"]
    for side in ("yes", "no"):
        for m in models + ["ladder_loo"]:
            G[f"p_{side}_{m}"] = np.nan
    G["fold"] = None
    folds = []
    rounds_x = 120 if smoke else 300
    rounds_c = 150 if smoke else 400
    for bi, b in enumerate(blocks):
        c = str(b[0])
        te = G.date.isin(set(b)).values
        tr = (G.date < c).values
        if tr.sum() < 200 or te.sum() == 0:
            continue
        info = {"fold": bi, "cutoff": c, "test_dates": [str(b[0]), str(b[-1])], "n_train": int(tr.sum()), "n_test": int(te.sum())}
        for side, y, base in (("yes", y_yes, b_yes), ("no", y_no, b_no)):
            preds = {}
            try:
                preds["xgb"] = xgb_fit_predict(X[tr], y[tr], base[tr], X[te], base[te], gpu, rounds_x)
            except Exception as e:
                log("xgb failed", e)
            try:
                preds["cat"] = cat_fit_predict(X[tr], y[tr], base[tr], X[te], base[te], gpu, rounds_c)
            except Exception as e:
                log("cat failed", e)
            try:
                net = ResidualNet(device, seed=17, epochs=30 if smoke else 80).fit(X[tr], y[tr], base[tr])
                preds["nn"] = net.predict(X[te], base[te])
            except Exception as e:
                log("nn failed", e)
            for m, p in preds.items():
                G.loc[te, f"p_{side}_{m}"] = p
            if preds:
                G.loc[te, f"p_{side}_ensemble"] = np.mean(np.vstack(list(preds.values())), axis=0)
            loo = G.loc[te, "p_ladder_loo"].values
            if side == "yes":
                G.loc[te, "p_yes_ladder_loo"] = loo
            else:
                G.loc[te, "p_no_ladder_loo"] = 1 - loo
        G.loc[te, "fold"] = bi
        folds.append(info)
        log("fold", bi, c, "train", int(tr.sum()), "test", int(te.sum()))
    return G, folds

def stage_b_metrics(G):
    O = G[G.fold.notna()].copy()
    out = {"oos_rungs": int(len(O)), "oos_ladders": int(O.ladder.nunique()), "by_bucket": [], "by_series": [], "overall": {}}
    if not len(O):
        return out
    def cmp(d):
        r = {"n": int(len(d))}
        yy = d.yes_hit.values.astype(float)
        r["yes_brier_ask"] = brier(yy, d.yes_ask.values); r["yes_logloss_ask"] = logloss(yy, d.yes_ask.values)
        r["yes_brier_mid"] = brier(yy, d.mid.values)
        for m in ("xgb", "cat", "nn", "ensemble", "ladder_loo"):
            p = d[f"p_yes_{m}"].values
            ok = np.isfinite(p)
            if ok.sum():
                r[f"yes_brier_{m}"] = brier(yy[ok], p[ok]); r[f"yes_logloss_{m}"] = logloss(yy[ok], p[ok])
                r[f"yes_brier_ask_same_{m}"] = brier(yy[ok], d.yes_ask.values[ok])
                r[f"n_{m}"] = int(ok.sum())
        yn = 1 - yy
        r["no_brier_ask"] = brier(yn, d.no_ask.values); r["no_logloss_ask"] = logloss(yn, d.no_ask.values)
        for m in ("xgb", "cat", "nn", "ensemble"):
            p = d[f"p_no_{m}"].values
            ok = np.isfinite(p)
            if ok.sum():
                r[f"no_brier_{m}"] = brier(yn[ok], p[ok]); r[f"no_logloss_{m}"] = logloss(yn[ok], p[ok])
        r["hit_rate_yes"] = float(yy.mean()); r["mean_yes_ask"] = float(d.yes_ask.mean()); r["mean_no_ask"] = float(d.no_ask.mean())
        return r
    out["overall"] = cmp(O)
    order = ["safe_ge80", "upper_mid_60_79", "core_mid_35_59", "right_tail_10_34", "longshot_lt10"]
    for b in order:
        d = O[O.bucket == b]
        if len(d):
            r = cmp(d); r["bucket"] = b; out["by_bucket"].append(r)
    for s, d in O.groupby("series"):
        r = cmp(d); r["series"] = s; out["by_series"].append(r)
    for nr, d in O.groupby(O.n_rungs >= 3):
        r = cmp(d); r["ladder_ge3"] = bool(nr); out.setdefault("by_ladder_size", []).append(r)
    # ladder residual calibration: does rung rich/cheap vs own ladder predict?
    L = O[O.p_ladder_loo.notna()].copy()
    if len(L):
        L["resid_bin"] = pd.cut(L.loo_resid_mid, [-1, -0.05, -0.02, 0.02, 0.05, 1])
        rows = []
        for k, d in L.groupby("resid_bin"):
            rows.append({"mid_minus_loo": str(k), "n": int(len(d)), "hit_rate": float(d.yes_hit.mean()), "mean_mid": float(d.mid.mean()),
                         "mean_loo": float(d.p_ladder_loo.mean()), "mean_yes_ask": float(d.yes_ask.mean()),
                         "yes_ev_at_ask": float((d.yes_hit - d.yes_ask - kalshi_fee(d.yes_ask.values)).mean()),
                         "no_ev_at_ask": float(((1 - d.yes_hit) - d.no_ask - kalshi_fee(d.no_ask.values)).mean())})
        out["ladder_residual_bins"] = rows
        rows = []
        for b in order:
            d = L[L.bucket == b]
            if len(d):
                rows.append({"bucket": b, "n": int(len(d)), "mean_mid_minus_loo": float(d.loo_resid_mid.mean()),
                             "mean_abs_mid_minus_loo": float(d.loo_resid_mid.abs().mean()),
                             "corr_resid_outcome_minus_mid": float(np.corrcoef(d.loo_resid_mid, d.yes_hit - d.mid)[0, 1]) if len(d) > 3 else None})
        out["ladder_residual_by_bucket"] = rows
        out["loo_family_counts"] = L.loo_family.value_counts().to_dict()
    return out
