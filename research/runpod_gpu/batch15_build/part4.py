
# ----------------------------------------------------------------------------- Stage C: GPU adverse-selection filter
FEATS = ["limit", "spread", "minutes_to_tip", "k_vel_side", "k_vel2_side", "mins_since_prev", "book_gap_side", "book_gap_vs_ask",
         "book_move_side", "book_age_min", "ml_team_move", "main_line_move", "book_nobs_before", "side_yes", "pl_bid", "pl_bid1",
         "pl_mid", "pl_askm1", "sp_NBA", "sp_NHL", "sp_NFL", "sp_NCAAB", "sp_NCAAF", "kd_moneyline", "kd_spread", "kd_total", "kd_prop",
         "logit_limit"]

def feat_frame(O, D):
    X = O.copy()
    X["mins_since_prev"] = D.mins_since_prev.values[O.decision_ix.values]
    X["side_yes"] = (X.side == "yes").astype(float)
    for pl in PLACEMENTS:
        X[f"pl_{pl}"] = (X.placement == pl).astype(float)
    for sp in ["NBA", "NHL", "NFL", "NCAAB", "NCAAF"]:
        X[f"sp_{sp}"] = (X.sport == sp).astype(float)
    for k in ["moneyline", "spread", "total", "prop"]:
        X[f"kd_{k}"] = (X.kind == k).astype(float)
    X["logit_limit"] = b9.logit(np.clip(X.limit.values, 1e-3, 1 - 1e-3))
    return X

def train_xgb_bin(X, y, offset, gpu, rounds=300, seed=0):
    import xgboost as xgb
    p = {"objective": "binary:logistic", "max_depth": 4, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
         "min_child_weight": 20, "lambda": 5.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": seed, "nthread": 8}
    dm = xgb.DMatrix(X, label=y, base_margin=offset)
    return xgb.train(p, dm, num_boost_round=rounds)

def pred_xgb_bin(bst, X, offset):
    import xgboost as xgb
    return bst.predict(xgb.DMatrix(X, base_margin=offset))

def train_cat_bin(X, y, offset, gpu, iters=400, seed=0):
    from catboost import CatBoostClassifier
    m = CatBoostClassifier(iterations=iters, depth=5, learning_rate=0.05, l2_leaf_reg=10, loss_function="Logloss",
                           task_type="GPU" if gpu else "CPU", random_seed=seed, verbose=False, allow_writing_files=False)
    m.fit(X, y, baseline=offset)
    return m

def pred_cat_bin(m, X, offset):
    return m.predict_proba(X, baseline=offset)[:, 1]

def train_torch_resid(X, y, offset, device, epochs=40, seed=0, hidden=32, wd=5e-2):
    import torch
    torch.manual_seed(seed)
    Xt = torch.tensor(X, dtype=torch.float32, device=device); yt = torch.tensor(y, dtype=torch.float32, device=device)
    ot = torch.tensor(offset, dtype=torch.float32, device=device)
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], hidden), torch.nn.ReLU(), torch.nn.Linear(hidden, hidden), torch.nn.ReLU(),
                              torch.nn.Linear(hidden, 1)).to(device)
    torch.nn.init.zeros_(net[-1].weight); torch.nn.init.zeros_(net[-1].bias)
    opt = torch.nn.Adam(net.parameters(), lr=3e-3, weight_decay=wd)
    n = len(y); bs = 8192
    for ep in range(epochs):
        perm = torch.randperm(n, device=device)
        for i in range(0, n, bs):
            j = perm[i:i + bs]
            d = 1.5 * torch.tanh(net(Xt[j]).squeeze(1))
            loss = torch.nn.functional.binary_cross_entropy_with_logits(ot[j] + d, yt[j])
            opt.zero_grad(); loss.backward(); opt.step()
    return net

def pred_torch_resid(net, X, offset, device):
    import torch
    with torch.no_grad():
        d = 1.5 * torch.tanh(net(torch.tensor(X, dtype=torch.float32, device=device)).squeeze(1))
        return torch.sigmoid(torch.tensor(offset, dtype=torch.float32, device=device) + d).cpu().numpy()

def prep_X(df, med=None, mu=None, sd=None):
    X = df[FEATS].astype(float).replace([np.inf, -np.inf], np.nan)
    if med is None:
        med = X.median().fillna(0.0)
    X = X.fillna(med)
    if mu is None:
        mu = X.mean(); sd = X.std().replace(0, 1.0).fillna(1.0)
    return X, med, mu, sd

def wf_models(X, D, device, gpu, smoke, fwd_start):
    dates = np.array(sorted(pd.unique(X.date)))
    blocks = b9.walk_forward_blocks(pd.Series(dates), 2 if smoke else 4, min_train_frac=0.35)
    X = X.copy()
    for c in ["p_fill_xgb", "p_fill_cat", "p_win_xgb", "p_win_cat", "p_win_torch", "p_win_ens", "p_fill_ens"]:
        X[c] = np.nan
    X["fold"] = -1
    folds = []
    for fi, (s, e) in enumerate(blocks):
        tr = X[X.date < s]; te = X[(X.date >= s) & (X.date <= e)]
        # drop train tickers/games overlapping test games
        te_games = set(te.game)
        tr = tr[~tr.game.isin(te_games)]
        if len(tr) < 500 or len(te) == 0:
            continue
        Xtr, med, mu, sd = prep_X(tr)
        Xte, _, _, _ = prep_X(te, med)
        off_tr = tr.logit_limit.values.astype(float); off_te = te.logit_limit.values.astype(float)
        # P(filled) touch
        yf = tr.fill_touch.values.astype(float)
        bx = train_xgb_bin(Xtr.values, yf, np.zeros(len(tr)), gpu, rounds=150 if smoke else 300)
        bc = train_cat_bin(Xtr.values, yf, np.zeros(len(tr)), gpu, iters=200 if smoke else 400)
        pf_x = pred_xgb_bin(bx, Xte.values, np.zeros(len(te))); pf_c = pred_cat_bin(bc, Xte.values, np.zeros(len(te)))
        # P(win | filled)
        fm = tr.fill_touch.values == 1
        info = {"fold": fi, "start": str(s.date()), "end": str(e.date()), "n_train": int(len(tr)), "n_test": int(len(te)),
                "n_train_filled": int(fm.sum()), "train_max_date": str(tr.date.max().date())}
        if fm.sum() >= 200:
            Xf = Xtr.values[fm]; yfw = tr.win.values[fm].astype(float); offf = off_tr[fm]
            wx = train_xgb_bin(Xf, yfw, offf, gpu, rounds=150 if smoke else 300)
            wc = train_cat_bin(Xf, yfw, offf, gpu, iters=200 if smoke else 400)
            Zf = ((Xtr[fm] - mu) / sd).values.astype(np.float32)
            wt = train_torch_resid(Zf, yfw.astype(np.float32), offf.astype(np.float32), device, epochs=15 if smoke else 40)
            pw_x = pred_xgb_bin(wx, Xte.values, off_te); pw_c = pred_cat_bin(wc, Xte.values, off_te)
            Zt = ((Xte - mu) / sd).values.astype(np.float32)
            pw_t = pred_torch_resid(wt, Zt, off_te.astype(np.float32), device)
        else:
            pw_x = pw_c = pw_t = 1 / (1 + np.exp(-off_te))
        idx = te.index
        X.loc[idx, "p_fill_xgb"] = pf_x; X.loc[idx, "p_fill_cat"] = pf_c
        X.loc[idx, "p_fill_ens"] = 0.5 * (pf_x + pf_c)
        X.loc[idx, "p_win_xgb"] = pw_x; X.loc[idx, "p_win_cat"] = pw_c; X.loc[idx, "p_win_torch"] = pw_t
        X.loc[idx, "p_win_ens"] = (pw_x + pw_c + pw_t) / 3
        X.loc[idx, "fold"] = fi
        folds.append(info)
        log("fold", info)
    oos = X[X.fold >= 0].copy()
    # accuracy on OOS
    acc = {}
    if len(oos):
        yf = oos.fill_touch.values.astype(float)
        acc["fill_brier_xgb"] = b9.brier(yf, oos.p_fill_xgb.values); acc["fill_brier_cat"] = b9.brier(yf, oos.p_fill_cat.values)
        acc["fill_brier_baserate"] = float(np.mean((yf.mean() - yf) ** 2))
        f = oos[oos.fill_touch == 1]
        if len(f):
            yw = f.win.values.astype(float)
            base = f.limit.values
            for m in ["p_win_xgb", "p_win_cat", "p_win_torch", "p_win_ens"]:
                acc[f"win_given_fill_brier_{m}"] = b9.brier(yw, f[m].values)
                acc[f"win_given_fill_logloss_{m}"] = b9.logloss(yw, f[m].values)
            acc["win_given_fill_brier_limit"] = b9.brier(yw, base)
            acc["win_given_fill_logloss_limit"] = b9.logloss(yw, base)
            bm = f.book_gap_side.notna()
            if bm.sum() > 20:
                acc["win_given_fill_brier_book_subset"] = b9.brier(yw[bm.values], f.p_book_side.values[bm.values])
                acc["win_given_fill_brier_limit_subset"] = b9.brier(yw[bm.values], base[bm.values])
                acc["win_given_fill_brier_ens_subset"] = b9.brier(yw[bm.values], f.p_win_ens.values[bm.values])
            acc["n_oos_filled_touch"] = int(len(f))
        acc["n_oos_orders"] = int(len(oos))
    return oos, folds, acc

# ----------------------------------------------------------------------------- strategies
def first_per_ticker_side(d):
    return d.sort_values("snap_ts").drop_duplicates(["ticker", "side"])

def build_strategies(oos, S, fwd_start):
    """Predeclared paper strategies (<= 40). Maker strategies use strictly verified fills; one order per ticker x side (first OOS decision)."""
    cands = []
    M = oos[oos.sport.isin(MAIN)].copy()
    M["edge_maker"] = M.p_win_ens - M.limit - fee(M.limit, MAKER_K)
    M["edge_taker_fee"] = M.p_win_ens - M.limit - fee(M.limit, TAKER_K)
    def mk(name, d, fill_col, fee_k, note):
        d = first_per_ticker_side(d)
        f = d[d[fill_col] == 1].copy()
        f["cost"] = f.limit + fee(f.limit, fee_k)
        f["pnl"] = f.win - f.cost
        cands.append({"candidate": name, "type": "maker", "fill_def": fill_col, "fee": "maker_0.0175" if fee_k == MAKER_K else "taker_0.07",
                      "rows": f, "eligible_orders": int(len(d)), "note": note})
    for pl in PLACEMENTS:
        d = M[M.placement == pl]
        mk(f"MAKER|{pl}|all|touch|makerfee", d, "fill_touch", MAKER_K, f"passive {pl} limit, strict-touch fills, maker fee")
        mk(f"MAKER|{pl}|all|through|makerfee", d, "fill_through", MAKER_K, f"passive {pl} limit, conservative-through fills, maker fee")
    for pl in ["bid1", "askm1"]:
        d = M[M.placement == pl]
        mk(f"MAKER|{pl}|model_edge_gt_0|touch|makerfee", d[d.edge_maker > 0], "fill_touch", MAKER_K, "GPU ensemble P(win|filled) - limit - maker fee > 0")
        mk(f"MAKER|{pl}|model_edge_gt_0|through|makerfee", d[d.edge_maker > 0], "fill_through", MAKER_K, "GPU ensemble edge > 0, conservative-through fills")
        mk(f"MAKER|{pl}|model_edge_gt_0.02|touch|makerfee", d[d.edge_maker > 0.02], "fill_touch", MAKER_K, "GPU ensemble edge > 2c")
        mk(f"MAKER|{pl}|book_gap_ge_0.01|touch|makerfee", d[d.book_gap_side >= 0.01], "fill_touch", MAKER_K, "sportsbook no-vig >= limit + 1c (as-of)")
        mk(f"MAKER|{pl}|book_gap_ge_0.03|touch|makerfee", d[d.book_gap_side >= 0.03], "fill_touch", MAKER_K, "sportsbook no-vig >= limit + 3c (as-of)")
        mk(f"MAKER|{pl}|low_fill_prob|touch|makerfee", d[d.p_fill_ens <= d.p_fill_ens.median()], "fill_touch", MAKER_K, "lower predicted fill probability (less adverse?)")
    d = M[(M.placement == "bid1") & (M.limit >= 0.80)]
    mk("MAKER|bid1|limit_ge_80c|touch|makerfee", d, "fill_touch", MAKER_K, "high-probability legs >= 80c, bid+1c")
    d = M[(M.placement == "askm1") & (M.limit >= 0.80)]
    mk("MAKER|askm1|limit_ge_80c|touch|makerfee", d, "fill_touch", MAKER_K, "high-probability legs >= 80c, ask-1c")
    d = M[(M.placement == "bid1") & (M.side == "no")]
    mk("MAKER|bid1|NO_side|touch|makerfee", d, "fill_touch", MAKER_K, "NO side passive bid+1c")
    d = M[(M.placement == "bid1")]
    mk("MAKER|bid1|all|touch|takerfee", d, "fill_touch", TAKER_K, "bid+1c evaluated at conservative taker fee")
    # steam taker
    SM = S[S.sport.isin(MAIN)].copy()
    def tk(name, d, note):
        d = first_per_ticker_side(d).copy()
        cands.append({"candidate": name, "type": "steam_taker", "fill_def": "taker_at_recorded_ask", "fee": "taker_0.07", "rows": d,
                      "eligible_orders": int(len(d)), "note": note})
    for gth in [0.02, 0.04, 0.06]:
        tk(f"STEAM|taker|gap_ge_{gth:.2f}", SM[SM.gap >= gth], f"sportsbook no-vig - Kalshi ask >= {gth}")
    tk("STEAM|taker|edge_after_fee_gt_0", SM[SM.edge > 0], "sportsbook no-vig exceeds ask + taker fee")
    tk("STEAM|taker|gap_ge_0.02_and_book_move_up", SM[(SM.gap >= 0.02) & (SM.book_move_side > 0.005)], "lag plus sportsbook moving toward side")
    tk("STEAM|taker|gap_le_-0.04_fade_other_side_note", SM[(SM.gap <= -0.04)], "side where Kalshi ask exceeds sportsbook by >= 4c (control: expect negative)")
    # 2-leg combos from top maker/steam signals
    rng = np.random.default_rng(15)
    def combos(name, legs, price_col, fee_k, note):
        rows = []
        legs = legs.drop_duplicates(["ticker", "side"])
        for dt, g in legs.groupby("date"):
            if g.game.nunique() < 2: continue
            seen = set(); made = 0; tries = 0
            ix = np.arange(len(g))
            while made < 40 and tries < 400:
                tries += 1
                pick = rng.choice(ix, size=2, replace=False)
                sub = g.iloc[pick]
                if sub.game.nunique() < 2: continue
                key = tuple(sorted(sub.ticker + "|" + sub.side))
                if key in seen: continue
                seen.add(key); made += 1
                P = float(np.prod(sub[price_col].values))
                win = int((sub.win == 1).all())
                rows.append({"date": dt, "game": "|".join(sorted(sub.game)), "ticker": "+".join(sorted(sub.ticker)), "price": P,
                             "cost": P + fee(P, fee_k), "win": win, "pnl": win - P - fee(P, fee_k), "sport": "+".join(sorted(set(sub.sport)))})
        cands.append({"candidate": name, "type": "combo2", "fill_def": "legs_verified", "fee": "maker_0.0175" if fee_k == MAKER_K else "taker_0.07",
                      "rows": pd.DataFrame(rows, columns=["date", "game", "ticker", "price", "cost", "win", "pnl", "sport"]),
                      "eligible_orders": int(len(legs)), "note": note})
    mk_legs = first_per_ticker_side(M[(M.placement == "bid1")])
    mk_legs = mk_legs[mk_legs.fill_touch == 1]
    combos("COMBO2|maker_bid1_filled_legs|makerfee", mk_legs, "limit", MAKER_K, "2-leg combos of verified-filled bid+1c maker legs; price = product of limits (approx, combo quote not recorded)")
    mk_f = first_per_ticker_side(M[(M.placement == "bid1") & (M.edge_maker > 0)])
    mk_f = mk_f[mk_f.fill_touch == 1]
    combos("COMBO2|maker_bid1_model_edge_filled|makerfee", mk_f, "limit", MAKER_K, "2-leg combos of verified-filled model-filtered maker legs (approx price)")
    st_legs = first_per_ticker_side(SM[SM.gap >= 0.02])
    combos("COMBO2|steam_taker_gap_ge_0.02|takerfee", st_legs, "ask", TAKER_K, "2-leg combos of steam-lag taker legs at recorded asks (approx price)")
    assert len(cands) <= 40, len(cands)
    return cands, M

def evaluate_candidates(cands, fwd_start):
    results = []
    for c in cands:
        d = c["rows"]
        r = {"candidate": c["candidate"], "type": c["type"], "fill_def": c["fill_def"], "fee": c["fee"], "note": c["note"],
             "eligible_orders": c["eligible_orders"]}
        if len(d):
            d = d.copy()
            d["date"] = pd.to_datetime(d.date)
        r["all"] = clustered_summ(d) if len(d) else {"n": 0}
        r["wf"] = clustered_summ(d[d.date < fwd_start]) if len(d) else {"n": 0}
        r["forward"] = clustered_summ(d[d.date >= fwd_start]) if len(d) else {"n": 0}
        r["contains_ncaab"] = bool(len(d) and d.sport.astype(str).str.contains("NCAAB").any())
        r["by_sport"] = {str(k): int(v) for k, v in d.sport.value_counts().items()} if len(d) else {}
        results.append(r)
    return results

def gate_eval(results, n_tests):
    praw = []
    for r in results:
        p = r["forward"].get("p_one")
        praw.append(np.nan if p is None else p)
    praw = np.array(praw, float)
    q = b9.bh_qvalues(praw)
    bonf = np.minimum(1.0, praw * max(1, n_tests))
    promoted = []
    for i, r in enumerate(results):
        f = r["forward"]; w = r["wf"]
        r["p_raw_forward"] = None if not np.isfinite(praw[i]) else float(praw[i])
        r["bonferroni_p"] = None if not np.isfinite(bonf[i]) else float(bonf[i])
        r["bh_q"] = None if not np.isfinite(q[i]) else float(q[i])
        maker_ok = True
        if r["type"] in ("maker",) or (r["type"] == "combo2" and "maker" in r["candidate"]):
            # maker-only must use verified maker fee AND conservative-through fills to claim maker edge; taker-fee variant passes on taker fee
            maker_ok = (r["fee"] == "taker_0.07") or (r["fill_def"] == "fill_through")
        checks = {
            "forward_n_ge_50": f.get("n", 0) >= 50,
            "forward_wins_ge_3": f.get("wins", 0) >= 3,
            "forward_losses_ge_3": f.get("losses", 0) >= 3,
            "wf_min_clustered_t_ge_2": w.get("min_clustered_t") is not None and w.get("min_clustered_t") >= 2.0,
            "forward_min_clustered_t_ge_3": f.get("min_clustered_t") is not None and f.get("min_clustered_t") >= 3.0,
            "bonferroni_p_lt_0.05": r["bonferroni_p"] is not None and r["bonferroni_p"] < 0.05,
            "bh_q_lt_0.05": r["bh_q"] is not None and r["bh_q"] < 0.05,
            "forward_ev_positive": (f.get("ev_per_contract") or -1) > 0,
            "wf_ev_positive": (w.get("ev_per_contract") or -1) > 0,
            "maker_fee_fill_requirement": maker_ok,
            "not_ncaab": not r["contains_ncaab"],
        }
        r["gate_checks"] = checks
        if all(checks.values()):
            r["status"] = "PROMOTE"; promoted.append(r["candidate"])
        elif f.get("n", 0) >= 20 and (f.get("ev_per_contract") or -1) > 0 and (w.get("ev_per_contract") or -1) > 0:
            r["status"] = "PAPER"
        else:
            r["status"] = "REJECT"
    return promoted

def mc_bankroll(d, trials, device, seed, fee_mults=(0.0, 0.5, 1.0, 1.5)):
    """GPU date-cluster bootstrap on real orders: ROI distribution, and bankroll paths (1% of bankroll per order, chronological)
    for max drawdown. Fee sensitivity scales the fee component."""
    import torch
    if len(d) < 5:
        return {"n": int(len(d)), "trials": 0}
    g = torch.Generator(device=device); g.manual_seed(seed)
    dates = pd.factorize(d.date)[0]
    nd = int(dates.max()) + 1
    price_col = "limit" if "limit" in d.columns else ("ask" if "ask" in d.columns else "price")
    px = d[price_col].values.astype(np.float32)
    cost = d.cost.values.astype(np.float32)
    feepaid = cost - px
    win = d.win.values.astype(np.float32)
    out = {"n": int(len(d)), "n_dates": nd, "trials": 0, "fee_sensitivity": {}}
    per = max(1, trials)
    D = torch.tensor(dates, device=device)
    for fm in fee_mults:
        pnl = torch.tensor(win - px - feepaid * fm, device=device)
        cst = torch.tensor(px + feepaid * fm, device=device)
        rois = []; left = per
        while left > 0:
            cN = min(4000, left)
            samp = torch.randint(0, nd, (cN, nd), generator=g, device=device)
            Wm = torch.zeros((cN, nd), device=device)
            Wm.scatter_add_(1, samp, torch.ones_like(samp, dtype=torch.float32))
            w = Wm[:, D]
            rois.append(((w * pnl).sum(1) / torch.clamp((w * cst).sum(1), min=1e-6)).cpu().numpy())
            left -= cN
        r = np.concatenate(rois)
        out["fee_sensitivity"][f"fee_x{fm}"] = {"trials": int(len(r)), "median_roi": float(np.median(r)), "p05_roi": float(np.quantile(r, 0.05)),
                                                "p95_roi": float(np.quantile(r, 0.95)), "p_profit": float((r > 0).mean())}
        out["trials"] += int(len(r))
    # bankroll paths: resample dates with replacement, stake 1% of current bankroll per order
    pnl = torch.tensor(win - cost, device=device); cst = torch.tensor(cost, device=device)
    order = np.argsort(dates, kind="stable")
    pnl = pnl[torch.tensor(order, device=device)]; cst = cst[torch.tensor(order, device=device)]
    ds = np.sort(dates)
    starts = torch.tensor(np.searchsorted(ds, np.arange(nd)), device=device)
    ends = torch.tensor(np.searchsorted(ds, np.arange(nd), side="right"), device=device)
    maxdds = []; finals = []; left = per
    while left > 0:
        cN = min(2000, left)
        samp = torch.randint(0, nd, (cN, nd), generator=g, device=device)
        bank = torch.ones(cN, device=device); peak = bank.clone(); mdd = torch.zeros(cN, device=device)
        for k in range(nd):
            sd_ = samp[:, k]
            s0 = starts[sd_]; ln = ends[sd_] - s0
            maxln = int(ln.max().item()) if cN else 0
            for j in range(maxln):
                act = j < ln
                ix = torch.clamp(s0 + j, max=len(pnl) - 1)
                ret = pnl[ix] / torch.clamp(cst[ix], min=1e-6)
                bank = torch.where(act, bank * (1 + 0.01 * ret), bank)
                peak = torch.maximum(peak, bank)
                mdd = torch.maximum(mdd, 1 - bank / peak)
        maxdds.append(mdd.cpu().numpy()); finals.append(bank.cpu().numpy())
        left -= cN
    mdd = np.concatenate(maxdds); fb = np.concatenate(finals)
    out["trials"] += int(len(mdd))
    out["bankroll_1pct_stake"] = {"median_max_drawdown": float(np.median(mdd)), "p95_max_drawdown": float(np.quantile(mdd, 0.95)),
                                  "median_final_bankroll": float(np.median(fb)), "p05_final_bankroll": float(np.quantile(fb, 0.05)),
                                  "p_loss": float((fb < 1).mean())}
    return out
