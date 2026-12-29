
# -----------------------------------------------------------------------------
FEATS = ["ask", "logit_ask", "fee", "is_no", "prot", "sharp_matched", "p_sharp_fill", "sharp_minus_kalshi_fill",
         "book_dispersion_std_fill", "n_books_fill", "two_way", "move_fill", "has_move", "line_fill", "side_spread_fill",
         "has_spread", "model_p_fill", "has_model_p", "ev_at_sharp", "is_fade"] + [f"sp_{s}" for s in CORE] + \
        [f"kd_{k}" for k in ["player", "spread", "total", "moneyline", "team_total", "period"]]

def feats(df, is_fade=0):
    X = pd.DataFrame(index=df.index)
    ask = df.ask.astype(float)
    X["ask"] = ask
    X["logit_ask"] = logit(ask)
    X["fee"] = fee_of(ask)
    X["is_no"] = (df.side == "NO").astype(float)
    X["prot"] = df.prot.astype(float)
    X["sharp_matched"] = df.sharp_matched.astype(float)
    X["p_sharp_fill"] = df.p_sharp_novig.fillna(ask)
    X["sharp_minus_kalshi_fill"] = (df.p_sharp_novig - ask).fillna(0.0)
    X["book_dispersion_std_fill"] = df.book_dispersion_std.fillna(0.0)
    X["n_books_fill"] = df.n_books.fillna(0.0)
    X["two_way"] = (df.devig.astype(str) == "two_way").astype(float)
    X["move_fill"] = df.move_open_to_close.fillna(0.0)
    X["has_move"] = df.move_open_to_close.notna().astype(float)
    thr = pd.to_numeric(df.thr_s, errors="coerce")
    X["line_fill"] = thr.fillna(0.0)
    sp = pd.to_numeric(df.side_spread, errors="coerce")
    X["side_spread_fill"] = sp.fillna(0.0)
    X["has_spread"] = sp.notna().astype(float)
    mp = pd.to_numeric(df.model_p, errors="coerce")
    X["model_p_fill"] = mp.fillna(ask)
    X["has_model_p"] = mp.notna().astype(float)
    X["ev_at_sharp"] = df.p_sharp_novig.fillna(ask) - ask - fee_of(ask)
    X["is_fade"] = float(is_fade)
    for s in CORE: X[f"sp_{s}"] = (df.sport == s).astype(float)
    for k in ["player", "spread", "total", "moneyline", "team_total", "period"]: X[f"kd_{k}"] = (df.kind == k).astype(float)
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0.0).astype(np.float32)
    X.columns = b9.sanitize(X.columns)
    return X

def train_xgb_reg(X, y, gpu, rounds=300, seed=0):
    import xgboost as xgb
    d = xgb.DMatrix(X.values, label=y, feature_names=list(X.columns))
    params = {"objective": "reg:squarederror", "max_depth": 3, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
              "min_child_weight": 10, "lambda": 3.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": seed, "verbosity": 0}
    return xgb.train(params, d, num_boost_round=rounds)

def pred_xgb_reg(bst, X):
    import xgboost as xgb
    return bst.predict(xgb.DMatrix(X.values, feature_names=list(X.columns)))

def wf_models(df, device, gpu, smoke, n_blocks, is_fade, label):
    """Strict chronological walk-forward by date; test rows whose game appears in training are dropped."""
    df = df.sort_values(["date", "leg_key"]).reset_index(drop=True)
    blocks = b9.walk_forward_blocks(df.date.values, n_blocks, 0.35)
    X = feats(df, is_fade)
    y = df.hit.values.astype(float)
    off = logit(df.ask.values)
    outs, folds = [], []
    rounds = 60 if smoke else 400
    iters = 80 if smoke else 500
    epochs = 15 if smoke else 80
    for fi, (a, b) in enumerate(blocks):
        trm = (df.date < a).values
        tem = ((df.date >= a) & (df.date <= b)).values
        seen = df.game.isin(set(df.game[trm])).values
        overlap = tem & seen
        tem = tem & ~seen
        if trm.sum() < 50 or tem.sum() < 5 or len(np.unique(y[trm])) < 2:
            folds.append({"fold": fi, "start": str(a.date()), "end": str(b.date()), "skipped": True, "n_train": int(trm.sum()), "n_test": int(tem.sum())})
            continue
        rec = b9.fit_offset_recal(y[trm], off[trm])
        mx = b9.train_xgb(X[trm], y[trm], off[trm], gpu, rounds=rounds, seed=fi)
        mc = b9.train_cat(X[trm], y[trm], off[trm], gpu, iters=iters, seed=fi)
        mt = b9.train_torch(X[trm], y[trm], off[trm], device, epochs=epochs, seed=fi)
        ev_all = y - df.ask.values - df.fee.values
        mr = train_xgb_reg(X[trm], ev_all[trm], gpu, rounds=max(40, rounds // 2), seed=fi)
        o = df[tem].copy()
        o["fold"] = fi
        o["p_ask"] = o.ask.values
        o["p_ask_recal"] = b9.sigmoid(off[tem] + rec)
        ps = o.p_sharp_novig.values.astype(float)
        o["p_sharp_blend"] = np.where(np.isfinite(ps), 0.5 * ps + 0.5 * o.ask.values, o.ask.values)
        o["p_xgb_cuda"] = b9.pred_xgb(mx, X[tem], off[tem])
        o["p_cat_gpu"] = b9.pred_cat(mc, X[tem], off[tem])
        o["p_torch_resid"] = b9.pred_torch(mt, X[tem], off[tem], device)
        o["p_ens"] = (o.p_xgb_cuda + o.p_cat_gpu + o.p_torch_resid) / 3.0
        o["ev_pred_xgb_reg"] = pred_xgb_reg(mr, X[tem])
        outs.append(o)
        folds.append({"fold": fi, "start": str(a.date()), "end": str(b.date()), "n_train": int(trm.sum()), "n_test": int(tem.sum()),
                      "n_test_dropped_game_overlap": int(overlap.sum()), "ask_recal_intercept": rec})
        log(label, "fold", fi, str(a.date()), str(b.date()), "train", int(trm.sum()), "test", int(tem.sum()))
    oos = pd.concat(outs, ignore_index=True) if outs else df.iloc[0:0].copy()
    return oos, folds

MODELS = ["p_ask", "p_ask_recal", "p_sharp_blend", "p_xgb_cuda", "p_cat_gpu", "p_torch_resid", "p_ens"]

def score_slice(d, label):
    r = {"slice": label, "n": int(len(d))}
    if len(d) == 0:
        return r
    y = d.hit.values
    r.update({"hit_rate": float(y.mean()), "mean_ask": float(d.ask.mean()), "realized_ev_after_fee": float(d.pnl.mean()),
              "n_games": int(d.game.nunique()), "n_dates": int(d.date.nunique()),
              "date_min": str(d.date.min().date()), "date_max": str(d.date.max().date())})
    for m in MODELS:
        p = d[m].values.astype(float)
        r[f"brier_{m}"] = b9.brier(y, p); r[f"logloss_{m}"] = b9.logloss(y, p)
    ms = d.sharp_matched.values == 1
    r["n_sharp_matched"] = int(ms.sum())
    if ms.sum() >= 10:
        yy = y[ms]
        r["matched_brier_sharp_novig"] = b9.brier(yy, d.p_sharp_novig.values[ms])
        r["matched_logloss_sharp_novig"] = b9.logloss(yy, d.p_sharp_novig.values[ms])
        for m in ["p_ask", "p_ens", "p_xgb_cuda", "p_cat_gpu", "p_torch_resid"]:
            r[f"matched_brier_{m}"] = b9.brier(yy, d[m].values[ms])
            r[f"matched_logloss_{m}"] = b9.logloss(yy, d[m].values[ms])
        r["matched_hit_rate"] = float(yy.mean()); r["matched_mean_ask"] = float(d.ask.values[ms].mean())
        r["matched_mean_sharp"] = float(d.p_sharp_novig.values[ms].mean())
    if "ev_pred_xgb_reg" in d:
        r["ev_reg_mse"] = float(np.mean((d.ev_pred_xgb_reg.values - d.pnl.values) ** 2))
        r["ev_const_mse"] = float(np.mean((d.pnl.values.mean() - d.pnl.values) ** 2))
        if len(d) > 10 and d.ev_pred_xgb_reg.std() > 0:
            r["ev_reg_corr_realized"] = float(np.corrcoef(d.ev_pred_xgb_reg.values, d.pnl.values)[0, 1])
        top = d.ev_pred_xgb_reg.values > 0
        r["ev_reg_pred_pos_n"] = int(top.sum())
        r["ev_reg_pred_pos_realized_ev"] = float(d.pnl.values[top].mean()) if top.any() else None
    return r

def clustered(v, g, d):
    return b9.min_cluster_t(np.asarray(v, float), np.asarray(g), np.asarray(d))

def summ(d):
    if len(d) == 0:
        return {"n": 0}
    v = d.pnl_eval.values.astype(float)
    t, p = clustered(v, d.game.values, d.date.values)
    cost = d.cost.values if "cost" in d else (d.ask + d.fee).values
    return {"n": int(len(d)), "wins": int((d.hit.values == 1).sum()), "losses": int((d.hit.values == 0).sum()),
            "hit_rate": float(d.hit.mean()), "mean_price": float(np.mean(cost)),
            "ev_per_contract": float(v.mean()), "roi_on_cost": float(v.sum() / np.sum(cost)) if np.sum(cost) > 0 else None,
            "min_clustered_t": t, "p_one": p, "n_games": int(d.game.nunique()), "n_dates": int(d.date.nunique())}

def build_combos(pool, k, rng, per_day=25, max_tries=400):
    """Cross-game combos of k legs; price = product of real leg asks (approx: combo quote not recorded).
    PnL per $1 staked."""
    rows = []
    for dt, g in pool.groupby("date"):
        g = g.drop_duplicates("leg_key")
        if g.game.nunique() < k or len(g) < k:
            continue
        seen = set(); made = 0; tries = 0
        idx = np.arange(len(g))
        while made < per_day and tries < max_tries:
            tries += 1
            pick = rng.choice(idx, size=k, replace=False)
            sub = g.iloc[pick]
            if sub.game.nunique() < k:
                continue
            key = tuple(sorted(sub.leg_key))
            if key in seen:
                continue
            seen.add(key); made += 1
            P = float(np.prod(sub.ask.values))
            fee = float(fee_of(P))
            hit = int(sub.hit.min() == 1)
            rows.append({"date": dt, "k": k, "legs": ";".join(key), "game": "|".join(sorted(sub.game)),
                         "sports": "+".join(sorted(set(sub.sport))), "price": P, "fee": fee, "cost": P + fee, "hit": hit,
                         "pnl_eval": hit / (P + fee) - 1.0, "pnl_per_contract": hit - P - fee,
                         "ncaab": int((sub.sport == "NCAAB").any())})
    return pd.DataFrame(rows, columns=["date", "k", "legs", "game", "sports", "price", "fee", "cost", "hit", "pnl_eval", "pnl_per_contract", "ncaab"])
