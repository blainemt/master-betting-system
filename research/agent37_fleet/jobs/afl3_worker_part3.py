

# ---------------------------------------------------------------- Track 2: NBA 0.90-0.95 pocket shrinkage
def nba_real_union():
    """Union of real-Kalshi NBA legs. legs_all is primary (placed asks); combo legs and fs_forward add ticker-sides not in legs_all."""
    la, i1 = load_legs_all("NBA")
    co, i2 = load_combo("NBA")
    fw, i3 = load_forward_nba()
    a = pd.DataFrame({"key": la.ticker.astype(str) + "|" + la.side, "ticker": la.ticker.astype(str), "side": la.side, "market": la.market.astype(str),
                      "ask": la.ask, "y": la.y, "date": la.date, "game": la.ticker.map(game_from_ticker),
                      "model_p": pd.to_numeric(la.model_p, errors="coerce"), "cal_p": pd.to_numeric(la.cal_p, errors="coerce"),
                      "prot": la.prot, "src": "legs_all"})
    b = pd.DataFrame({"key": co.market_ticker.astype(str) + "|" + co.side, "ticker": co.market_ticker.astype(str), "side": co.side,
                      "market": co.market.astype(str), "ask": co.ask, "y": co.y, "date": co.date, "game": co.market_ticker.map(game_from_ticker),
                      "model_p": pd.to_numeric(co.model_p, errors="coerce"), "cal_p": pd.to_numeric(co.cal_p, errors="coerce"),
                      "prot": co.prot, "src": "combo"})
    fside = fw.side.str.lower()
    c = pd.DataFrame({"key": fw.gid.astype(str) + "|" + fw.player_key.astype(str) + "|" + fw.market.astype(str) + "|" + fw.line.astype(str) + "|" + fside,
                      "ticker": "", "side": fw.side, "market": fw.market.astype(str), "ask": fw.ask.astype(float), "y": fw.y, "date": fw.date,
                      "game": fw.gid.astype(str), "model_p": pd.to_numeric(fw.f_p_model, errors="coerce"), "cal_p": np.nan,
                      "prot": fw.prot, "src": "fs_forward"})
    u = pd.concat([a, b[~b.key.isin(set(a.key))]], ignore_index=True)
    # fs_forward has no ticker; dedupe within itself and keep separate from ticker-keyed sources only if not overlapping by date+game? Keep, but flag.
    c = c.drop_duplicates("key")
    u["p_model"] = u.cal_p.where(u.cal_p.notna(), u.model_p)
    c["p_model"] = c.model_p
    info = {"legs_all": i1, "combo": i2, "fs_forward": i3, "union_ticker_rows": int(len(u)),
            "union_by_src": u.src.value_counts().to_dict(), "fs_forward_rows": int(len(c)),
            "note": "fs_forward NBA (Dec 1-16) overlaps legs_all/combo in time but has no ticker; kept as a separate evaluation set to avoid double counting."}
    return u, c, info


def seg_mask(df, segment):
    ask = df.ask.to_numpy(float)
    if segment == "prot_floor_yes":
        prot = df.prot.to_numpy(bool)
        floor = (df.side.to_numpy() == "YES") & ((df.p_model.to_numpy(float) >= 0.80) | (ask >= 0.80))
        return (prot & (df.side.to_numpy() == "YES")) | (~prot & floor)
    if segment == "ask_band_090_095":
        return (ask >= 0.80) & (ask < 1.0)
    return np.ones(len(df), bool)


POCKET = {
    "prot_floor_yes": (0.90, 0.95),
    "ask_band_090_095": (0.90, 0.95),
}
WINDOWS = {"pocket_0.90_0.95": (0.90, 0.95), "wide_0.88_0.96": (0.88, 0.96)}


def fit_pocket_stats(train, segment):
    """Empirical hit rates used as shrinkage targets, estimated on training dates only."""
    st = {}
    ask = train.ask.to_numpy(float); y = train.y.to_numpy(float)
    for wname, (lo, hi) in WINDOWS.items():
        m = (ask >= lo) & (ask < hi)
        st[wname] = {"n": int(m.sum()), "hit": float(y[m].mean()) if m.sum() else float("nan"),
                     "ask": float(ask[m].mean()) if m.sum() else float("nan")}
    m = (ask >= 0.80)
    st["base_ge_080"] = {"n": int(m.sum()), "hit": float(y[m].mean()) if m.sum() else float(y.mean())}
    # ask-band empirical curve (0.02 bins) for piecewise mapping
    bins = np.round(np.arange(0.50, 1.001, 0.02), 2)
    idx = np.clip(np.searchsorted(bins, ask, side="right") - 1, 0, len(bins) - 2)
    curve = {}
    for b in range(len(bins) - 1):
        mm = idx == b
        if mm.sum() >= 20:
            curve[b] = float(y[mm].mean())
    st["curve"] = curve; st["bins"] = bins.tolist()
    # beta calibration on training rows
    try:
        from sklearn.linear_model import LogisticRegression
        X = np.column_stack([np.log(clip(ask)), -np.log(1 - clip(ask))])
        lr = LogisticRegression(C=1e6, max_iter=1000).fit(X, y.astype(int))
        st["beta"] = [float(lr.coef_[0][0]), float(lr.coef_[0][1]), float(lr.intercept_[0])]
    except Exception:
        st["beta"] = None
    return st


def apply_candidate(df, cand, st, segment):
    """Return (adjusted probability, keep mask). Shrinkage acts on the ASK (the pocket is ask overconfidence)."""
    ask = df.ask.to_numpy(float)
    p = ask.copy()
    keep = np.ones(len(df), bool)
    kind = cand["kind"]
    if kind == "identity":
        return p, keep
    if kind == "global_alpha":
        tgt = st["base_ge_080"]["hit"]
        return (1 - cand["alpha"]) * ask + cand["alpha"] * tgt, keep
    if kind == "global_logit_temp":
        return expit(logit(ask) / cand["T"]), keep
    if kind == "beta":
        if st["beta"] is None:
            return p, keep
        a, b, c0 = st["beta"]
        return expit(a * np.log(clip(ask)) - b * np.log(1 - clip(ask)) + c0), keep
    lo, hi = WINDOWS[cand["window"]]
    inw = (ask >= lo) & (ask < hi)
    if kind == "piece_alpha_ask":
        # shrink ask toward the training empirical hit rate of the window
        tgt = st[cand["window"]]["hit"]
        p[inw] = (1 - cand["alpha"]) * ask[inw] + cand["alpha"] * tgt
        return p, keep
    if kind == "piece_shift":
        p[inw] = np.clip(ask[inw] - cand["delta"], EPS, 1 - EPS)
        return p, keep
    if kind == "piece_curve":
        bins = np.asarray(st["bins"])
        idx = np.clip(np.searchsorted(bins, ask, side="right") - 1, 0, len(bins) - 2)
        for i in np.where(inw)[0]:
            if idx[i] in st["curve"]:
                p[i] = st["curve"][idx[i]]
        return p, keep
    if kind == "piece_model_blend":
        pm = df.p_model.to_numpy(float)
        ok = inw & np.isfinite(pm)
        p[ok] = (1 - cand["w"]) * ask[ok] + cand["w"] * pm[ok]
        return p, keep
    if kind == "exclude":
        keep &= ~inw
        return p, keep
    if kind == "ask_cap":
        keep &= ask < cand["cap"]
        return p, keep
    raise ValueError(kind)


def candidates_for(segment):
    c = [{"name": "identity_ask", "kind": "identity"}]
    for a in (0.1, 0.2, 0.3, 0.5):
        c.append({"name": f"global_alpha_{a:.1f}", "kind": "global_alpha", "alpha": a})
    for T in (1.05, 1.10, 1.20):
        c.append({"name": f"global_logit_temp_{T:.2f}", "kind": "global_logit_temp", "T": T})
    c.append({"name": "beta_calibration", "kind": "beta"})
    for w in WINDOWS:
        for a in (0.25, 0.5, 0.75, 1.0):
            c.append({"name": f"piece_{w}_alpha_{a:.2f}", "kind": "piece_alpha_ask", "window": w, "alpha": a})
        for dl in (0.01, 0.02, 0.03, 0.05):
            c.append({"name": f"piece_{w}_shift_{dl:.2f}", "kind": "piece_shift", "window": w, "delta": dl})
        c.append({"name": f"piece_{w}_empirical_curve", "kind": "piece_curve", "window": w})
        for ww in (0.25, 0.5):
            c.append({"name": f"piece_{w}_model_blend_{ww:.2f}", "kind": "piece_model_blend", "window": w, "w": ww})
        c.append({"name": f"exclude_{w}", "kind": "exclude", "window": w})
    for cap in (0.90, 0.92, 0.95):
        c.append({"name": f"ask_cap_{cap:.2f}", "kind": "ask_cap", "cap": cap})
    return c


def walk_forward_adjust(df, segment, min_train_dates=4):
    """Expanding date walk-forward: for each evaluation date, fit targets on strictly earlier dates."""
    df = df.sort_values("date").reset_index(drop=True)
    dates = sorted(df.date.unique())
    cands = candidates_for(segment)
    adj = {c["name"]: np.full(len(df), np.nan) for c in cands}
    keep = {c["name"]: np.zeros(len(df), bool) for c in cands}
    eval_mask = np.zeros(len(df), bool)
    fits = []
    for i, dt in enumerate(dates):
        if i < min_train_dates:
            continue
        tr = df[df.date < dt]
        te_idx = np.where(df.date.to_numpy() == dt)[0]
        st = fit_pocket_stats(tr, segment)
        fits.append({"eval_date": dt, "n_train": int(len(tr)), "pocket": st["pocket_0.90_0.95"], "wide": st["wide_0.88_0.96"]})
        te = df.iloc[te_idx]
        for c in cands:
            p, k = apply_candidate(te, c, st, segment)
            adj[c["name"]][te_idx] = p
            keep[c["name"]][te_idx] = k
        eval_mask[te_idx] = True
    return df, cands, adj, keep, eval_mask, fits


def leg_eval(df, p_adj, keep, eval_mask, subset):
    m = eval_mask & subset
    y = df.y.to_numpy(float); ask = df.ask.to_numpy(float)
    g = df.game.to_numpy(); d = df.date.to_numpy()
    base_m = m
    kept = m & keep
    out = {"n_eval": int(base_m.sum()), "n_kept": int(kept.sum()), "n_excluded": int((base_m & ~keep).sum())}
    if kept.sum() < 5:
        return out
    # scoring: excluded legs contribute nothing; for exclusion rules compare on kept legs AND report excluded-leg realized gap
    yk, pk, ak = y[kept], p_adj[kept], ask[kept]
    out.update({"hit_kept": float(yk.mean()), "mean_adj_p_kept": float(pk.mean()), "mean_ask_kept": float(ak.mean()),
                "brier_adj": brier(yk, pk), "brier_ask": brier(yk, ak), "logloss_adj": logloss(yk, pk), "logloss_ask": logloss(yk, ak),
                "calib_gap_hit_minus_adj": float(yk.mean() - pk.mean()), "calib_gap_hit_minus_ask": float(yk.mean() - ak.mean())})
    db = (pk - yk) ** 2 - (ak - yk) ** 2
    dl = -(yk * np.log(clip(pk)) + (1 - yk) * np.log(1 - clip(pk))) + (yk * np.log(clip(ak)) + (1 - yk) * np.log(1 - clip(ak)))
    out.update(mean_stats(db, g[kept], d[kept], prefix="brier_diff_"))
    out.update(mean_stats(dl, g[kept], d[kept], prefix="logloss_diff_"))
    out.update(mean_stats(yk - ak, g[kept], d[kept], prefix="gap_hit_minus_ask_"))
    # leg buying economics on kept legs
    cost = ak + fee(ak)
    out.update(ratio_stats(yk - cost, cost, g[kept], d[kept], prefix="kept_buy_"))
    ex = base_m & ~keep
    if ex.sum():
        out.update({"excluded_hit": float(y[ex].mean()), "excluded_mean_ask": float(ask[ex].mean())})
        ce = ask[ex] + fee(ask[ex])
        out.update(ratio_stats(y[ex] - ce, ce, g[ex], d[ex], prefix="excluded_buy_"))
    return out


def parlay_eval(df, p_adj, keep, eval_mask, ks=(10, 15, 20, 25, 30), n_sims=4000, rfq=None, seed=SEED):
    """Empirical slate resampling: for each evaluation date, draw k kept legs from that date's candidate pool with at most
    one leg per game; settle with realized outcomes; compare joint probability under adjusted p vs raw ask."""
    rng = np.random.default_rng(seed)
    y = df.y.to_numpy(float); ask = df.ask.to_numpy(float); dates = df.date.to_numpy(); games = df.game.astype(str).to_numpy()
    res = []
    ev_dates = sorted(set(dates[eval_mask]))
    for k in ks:
        recs = []
        for dt in ev_dates:
            idx = np.where(eval_mask & keep & (dates == dt))[0]
            if len(idx) < k:
                continue
            # group by game
            by_g = {}
            for i in idx:
                by_g.setdefault(games[i], []).append(i)
            glist = list(by_g.keys())
            if len(glist) < k:
                continue
            n_draw = max(1, n_sims // max(1, len(ev_dates)))
            for _ in range(n_draw):
                gs = rng.choice(len(glist), size=k, replace=False)
                pick = [by_g[glist[j]][rng.integers(0, len(by_g[glist[j]]))] for j in gs]
                pick = np.asarray(pick)
                won = float(np.all(y[pick] == 1))
                pj_adj = float(np.prod(clip(p_adj[pick])))
                pj_ask = float(np.prod(clip(ask[pick])))
                posted = float(np.prod(1.0 / clip(ask[pick])))
                recs.append((dt, won, pj_adj, pj_ask, posted, float(np.mean((ask[pick] >= 0.90) & (ask[pick] < 0.95)))))
        if not recs:
            res.append({"k": k, "n_parlays": 0})
            continue
        R = pd.DataFrame(recs, columns=["date", "won", "pj_adj", "pj_ask", "posted", "pocket_share"])
        _, tab, slope, intercept, _ = rfq
        tier_h, fit_h = haircut_for(R.posted.to_numpy(), tab, slope, intercept)
        # parlay cost: $1 buys 1/posted payout units; realized return multiple = won * posted * haircut
        row = {"k": k, "n_parlays": int(len(R)), "n_dates": int(R.date.nunique()), "joint_hit_rate": float(R.won.mean()),
               "mean_pred_joint_adj": float(R.pj_adj.mean()), "mean_pred_joint_ask": float(R.pj_ask.mean()),
               "realized_over_pred_adj": float(R.won.mean() / R.pj_adj.mean()) if R.pj_adj.mean() > 0 else float("nan"),
               "realized_over_pred_ask": float(R.won.mean() / R.pj_ask.mean()) if R.pj_ask.mean() > 0 else float("nan"),
               "joint_brier_adj": float(np.mean((R.pj_adj - R.won) ** 2)), "joint_brier_ask": float(np.mean((R.pj_ask - R.won) ** 2)),
               "joint_logloss_adj": logloss(R.won, R.pj_adj), "joint_logloss_ask": logloss(R.won, R.pj_ask),
               "mean_posted_mult": float(R.posted.mean()), "median_posted_mult": float(R.posted.median()),
               "mean_pocket_share": float(R.pocket_share.mean()),
               "ev_no_haircut": float(np.mean(R.won * R.posted) - 1),
               "ev_tier_haircut": float(np.mean(R.won * R.posted * tier_h) - 1),
               "ev_fit_haircut": float(np.mean(R.won * R.posted * fit_h) - 1),
               "mean_tier_haircut": float(np.mean(tier_h))}
        # date-cluster bootstrap CI for joint hit and EV
        dts = R.date.to_numpy()
        for col, vals in (("joint_hit_rate", R.won.to_numpy()), ("ev_tier_haircut", (R.won * R.posted * tier_h - 1).to_numpy()),
                          ("joint_brier_diff_adj_minus_ask", ((R.pj_adj - R.won) ** 2 - (R.pj_ask - R.won) ** 2).to_numpy())):
            s = mean_stats(vals, dts, dts)
            row[col + "_t_date"] = s.get("t_game")
            row[col + "_ci_lo"] = s.get("ci_lo"); row[col + "_ci_hi"] = s.get("ci_hi")
            if col == "joint_brier_diff_adj_minus_ask":
                row[col] = float(np.mean(vals)); row[col + "_p_date"] = s.get("p_game")
        res.append(row)
    return res


def job_track2(segment, dataset, shard, do_parlay=True):
    u, c, info = nba_real_union()
    df = u if dataset == "union" else c
    sm = seg_mask(df, segment)
    df = df[sm & df.ask.notna() & df.y.isin([0, 1])].copy()
    df, cands, adj, keep, eval_mask, fits = walk_forward_adjust(df, segment)
    rfq = rfq_curve()
    ask = df.ask.to_numpy(float)
    pocket = (ask >= 0.90) & (ask < 0.95)
    rows, parlays = [], []
    subsets = {"segment_all": np.ones(len(df), bool), "pocket_0.90_0.95": pocket}
    for cd in cands:
        for sname, sub in subsets.items():
            r = {"track": "T2_shrinkage", "sport": "NBA", "segment": segment, "dataset": dataset, "candidate": cd["name"],
                 "kind": cd["kind"], "eval_subset": sname, "shard": shard, "real_kalshi_ask": True}
            r.update(leg_eval(df, adj[cd["name"]], keep[cd["name"]], eval_mask, sub))
            rows.append(r)
        if do_parlay:
            for pr in parlay_eval(df, adj[cd["name"]], keep[cd["name"]], eval_mask, rfq=rfq):
                pr.update({"track": "T2_parlay", "sport": "NBA", "segment": segment, "dataset": dataset, "candidate": cd["name"], "shard": shard})
                parlays.append(pr)
    # descriptive pocket calibration on evaluation dates
    desc = {}
    m = eval_mask & pocket
    if m.sum():
        desc = mean_stats(df.y.to_numpy(float)[m] - ask[m], df.game.to_numpy()[m], df.date.to_numpy()[m], prefix="pocket_")
        desc["pocket_hit"] = float(df.y.to_numpy(float)[m].mean()); desc["pocket_mean_ask"] = float(ask[m].mean())
    m2 = eval_mask
    desc_all = mean_stats(df.y.to_numpy(float)[m2] - ask[m2], df.game.to_numpy()[m2], df.date.to_numpy()[m2], prefix="segment_") if m2.sum() else {}
    _, tab, slope, intercept, med = rfq
    return {"rows": rows, "parlays": parlays, "fits": fits, "info": info, "pocket_desc": desc, "segment_desc": desc_all,
            "n_segment": int(len(df)), "dates": [df.date.min(), df.date.max()] if len(df) else None,
            "eval_dates": sorted(set(df.date.to_numpy()[eval_mask])),
            "rfq": {"tiers": tab.to_dict(orient="records"), "slope": slope, "intercept": intercept, "median_ratio": med},
            "holdout_rows": holdout_check(df.date)}
