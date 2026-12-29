

# ---------------------------------------------------------------- RFQ fill haircut curve (AFL-1 definition)
def rfq_curve():
    m = pd.read_parquet(DATA / "kalshi_mult_rows.parquet")
    posted = m["posted_mult"].where(m["posted_mult"].notna(), m["multiplier"]) if "posted_mult" in m else m["multiplier"]
    filled = None
    for c in ("filled_allin_mult", "fill_multiple"):
        if c in m:
            filled = m[c] if filled is None else filled.where(filled.notna(), m[c])
    df = pd.DataFrame({"key": m["key"].astype(str), "posted": posted.astype(float), "filled": filled.astype(float),
                       "n_legs": m["n_legs"].astype(float)})
    df = df[df.posted.notna() & df.filled.notna() & (df.posted > 0) & (df.filled > 0)].drop_duplicates("key")
    df["ratio"] = df.filled / df.posted
    bins = [0, 50, 100, 250, 500, 1000, np.inf]
    labels = ["<50x", "50-100x", "100-250x", "250-500x", "500-1000x", ">=1000x"]
    df["tier"] = pd.cut(df.posted, bins=bins, labels=labels, right=False)
    tab = df.groupby("tier", observed=False).agg(n=("ratio", "size"), median_ratio=("ratio", "median"),
                                                 median_legs=("n_legs", "median")).reset_index()
    ok = (df.posted > 0) & (df.ratio > 0)
    slope, intercept = np.polyfit(np.log(df.posted[ok]), np.log(df.ratio[ok]), 1)
    return df, tab, float(slope), float(intercept), float(df.ratio.median())


def haircut_for(mult, tab, slope, intercept):
    bins = [0, 50, 100, 250, 500, 1000, np.inf]
    idx = np.clip(np.searchsorted(bins, np.asarray(mult, float), side="right") - 1, 0, 5)
    med = tab.median_ratio.to_numpy(float)
    tier_h = med[idx]
    fit_h = np.clip(np.exp(intercept + slope * np.log(np.maximum(mult, 1.0))), 0.05, 1.0)
    return tier_h, fit_h


# ---------------------------------------------------------------- edge rule evaluation
def eval_rule(df, p, tau, fee_fn=fee, slip=0.0, ask_lo=None, ask_hi=None, side=None):
    a = np.minimum(df.ask.to_numpy(float) + slip, 0.99)
    y = df.y.to_numpy(float)
    p = np.asarray(p, float)
    ev = p - a - fee_fn(a)
    m = np.isfinite(p) & np.isfinite(a) & np.isfinite(y) & (ev > tau)
    if ask_lo is not None:
        m &= a >= ask_lo
    if ask_hi is not None:
        m &= a < ask_hi
    if side is not None:
        m &= df.side.to_numpy() == side
    n = int(m.sum())
    r = {"n": n}
    if n == 0:
        return r
    cost = a[m] + fee_fn(a[m])
    pnl = y[m] - cost
    g = df.game.to_numpy()[m]; d = df.date.to_numpy()[m]
    r.update({"n_games": int(pd.Series(g).nunique()), "n_dates": int(pd.Series(d).nunique()),
              "hit": float(y[m].mean()), "mean_p": float(p[m].mean()), "mean_ask": float(a[m].mean()),
              "pnl_net_per_contract": float(pnl.mean())})
    r.update(ratio_stats(pnl, cost, g, d))
    r.update(mean_stats(y[m] - a[m], g, d, prefix="gap_hit_minus_ask_"))
    return r


def score_vs_ask(df, p):
    y = df.y.to_numpy(float); a = df.ask.to_numpy(float); p = np.asarray(p, float)
    m = np.isfinite(p) & np.isfinite(a) & np.isfinite(y)
    g = df.game.to_numpy()[m]; d = df.date.to_numpy()[m]
    out = {"n": int(m.sum()), "brier_model": brier(y[m], p[m]), "brier_ask": brier(y[m], a[m]),
           "logloss_model": logloss(y[m], p[m]), "logloss_ask": logloss(y[m], a[m]), "hit": float(y[m].mean()),
           "mean_ask": float(a[m].mean()), "mean_p": float(p[m].mean())}
    db = (p[m] - y[m]) ** 2 - (a[m] - y[m]) ** 2
    dl = -(y[m] * np.log(clip(p[m])) + (1 - y[m]) * np.log(1 - clip(p[m]))) + (y[m] * np.log(clip(a[m])) + (1 - y[m]) * np.log(1 - clip(a[m])))
    out.update(mean_stats(db, g, d, prefix="brier_diff_"))
    out.update(mean_stats(dl, g, d, prefix="logloss_diff_"))
    return out


ASK_SLICES = [("all", None, None, None), ("ask_lt_0.70", None, 0.70, None), ("ask_0.70_0.85", 0.70, 0.85, None),
              ("ask_0.85_0.90", 0.85, 0.90, None), ("ask_0.90_0.95", 0.90, 0.95, None), ("ask_ge_0.95", 0.95, None, None),
              ("side_YES", None, None, "YES"), ("side_NO", None, None, "NO")]
SENS = [("base", fee, 0.0), ("cent_rounded_fee", fee_ceil, 0.0), ("slip_1c", fee, 0.01), ("slip_2c", fee, 0.02)]


def grid_rows(df, preds, base, full_sens=True):
    rows = []
    for pname, p in preds.items():
        p = np.asarray(p, float)
        if np.isfinite(p).sum() < 20:
            continue
        for tau in TAUS:
            for sname, lo, hi, side in ASK_SLICES:
                for fname, ffn, slip in (SENS if full_sens else SENS[:1]):
                    if fname != "base" and sname != "all":
                        continue
                    r = dict(base); r.update({"predictor": pname, "tau": tau, "slice": sname, "cost_model": fname})
                    r.update(eval_rule(df, p, tau, ffn, slip, lo, hi, side))
                    r["rule"] = f"{pname}|edge_ev_gt_{tau:.2f}|{sname}|{fname}"
                    rows.append(r)
    return rows


# ---------------------------------------------------------------- Track 1 jobs
def proxy_oos_predictions(sport):
    d = load_hist(sport)
    folds, preds = [], []
    for season, train_seasons in SCHEDULE[sport]:
        tr = d[d.season.isin(train_seasons)]; te = d[d.season == season].copy()
        ov = len(set(tr.gid.astype(str)) & set(te.gid.astype(str)))
        assert ov == 0
        clf, cols = fit_hgb(tr, sport)
        te["p_hgb_s"] = predict_hgb(clf, cols, te, sport)
        folds.append({"sport": sport, "test_season": season, "train_seasons": train_seasons, "gid_overlap": ov,
                      "n_train": int(len(tr)), "n_test": int(len(te))})
        preds.append(te)
    return d, pd.concat(preds), folds


def job_proxy(sport, shard):
    d, oos, folds = proxy_oos_predictions(sport)
    rows, scores = [], []
    for season, g in oos.groupby("season"):
        base = {"track": "T1_proxy_reproduction", "sport": sport, "price_source": "+".join(sorted(g.price_source.unique())),
                "real_kalshi_ask": False, "test_season": season, "shard": shard}
        rows += grid_rows(g, {"hgb_s": g.p_hgb_s.to_numpy(float)}, base)
        s = dict(base); s.update(score_vs_ask(g, g.p_hgb_s.to_numpy(float))); scores.append(s)
        for ps, gg in g.groupby("price_source"):
            b2 = dict(base); b2["price_source"] = ps; b2["test_season"] = season + "|slice"
            rr = grid_rows(gg, {"hgb_s": gg.p_hgb_s.to_numpy(float)}, b2, full_sens=False)
            rows += [x for x in rr if x["slice"] == "all"]
    return {"folds": folds, "rows": rows, "scores": scores, "holdout_rows": holdout_check(d.date)}


def transfer_frame_legs_all(sport):
    """Map real Kalshi placed legs to hgb_s market-structure inputs. Rolling player features are NOT available
    for 2026-27 in safe exports, so they are NaN (HistGB native missing branch). Transfer variant, labeled."""
    d, info = load_legs_all(sport)
    mk = d.market.astype(str).str.upper()
    out = pd.DataFrame(index=d.index)
    out["side"] = d.side
    out["ask"] = d.ask
    out["fair"] = d.ask  # fs_forward convention: fair := kalshi ask
    if sport == "NBA":
        mp = {"KXNBAREB": "rebounds", "KXNBAREBPROT": "rebounds", "KXNBAPTS": "points", "KXNBAPTSPROT": "points",
              "KXNBAAST": "assists", "KXNBAASTPROT": "assists", "KXNBA3PT": "threes", "KXNBA3PTPROT": "threes"}
        out["market"] = mk.map(mp)
        out["line"] = pd.to_numeric(d.thr, errors="coerce")
    else:
        mp = {"KXNFLRECYDS": "player_reception_yds", "KXNFLRECYDSPROT": "player_reception_yds",
              "KXNFLREC": "player_receptions", "KXNFLRECPROT": "player_receptions",
              "KXNFLRSHYDS": "player_rush_yds", "KXNFLRSHYDSPROT": "player_rush_yds"}
        out["market"] = mk.map(mp)
        out["line"] = pd.to_numeric(d.thr, errors="coerce")
    keep = out.market.notna() & out.line.notna()
    info["rows_mappable_to_hgb_markets"] = int(keep.sum())
    info["market_map"] = mp
    res = d[keep].copy()
    for c in ("market", "line", "fair"):
        res[c] = out.loc[keep, c].to_numpy()
    res["alt_dist"] = np.nan
    return res, info


def transfer_frame_combo(sport):
    d, info = load_combo(sport)
    parts = d.market_ticker.astype(str).str.split("-")
    thr = pd.to_numeric(parts.str[-1], errors="coerce")
    mk = d.market.astype(str).str.upper()
    if sport == "NBA":
        mp = {"KXNBAREB": "rebounds", "KXNBAREBPROT": "rebounds", "KXNBAPTS": "points", "KXNBAPTSPROT": "points",
              "KXNBAAST": "assists", "KXNBAASTPROT": "assists", "KXNBA3PT": "threes", "KXNBA3PTPROT": "threes"}
        line = thr
    else:
        mp = {"KXNFLRECYDS": "player_reception_yds", "KXNFLRECYDSPROT": "player_reception_yds",
              "KXNFLREC": "player_receptions", "KXNFLRECPROT": "player_receptions",
              "KXNFLRSHYDS": "player_rush_yds", "KXNFLRSHYDSPROT": "player_rush_yds"}
        # rushing/receiving yard tickers quote 'N+' thresholds -> line N-0.5 ; receptions likewise
        line = thr - 0.5
    d["market_h"] = mk.map(mp)
    d["line"] = line
    keep = d.market_h.notna() & d.line.notna()
    info["rows_mappable_to_hgb_markets"] = int(keep.sum())
    res = d[keep].copy()
    res["market"] = res.market_h
    res["fair"] = res.ask
    res["alt_dist"] = np.nan
    return res, info


def transfer_frame_forward():
    d, info = load_forward_nba()
    d["fair"] = d.ask
    info["rows_mappable_to_hgb_markets"] = int(d.market.isin(["points", "rebounds", "assists", "threes"]).sum())
    d = d[d.market.isin(["points", "rebounds", "assists", "threes"])].copy()
    return d, info


def job_real(sport, dataset, shard):
    hist = load_hist(sport)
    if dataset == "legs_all":
        te, info = transfer_frame_legs_all(sport)
    elif dataset == "combo":
        te, info = transfer_frame_combo(sport)
    else:
        te, info = transfer_frame_forward()
    raw, raw_info = (load_legs_all(sport) if dataset == "legs_all" else load_combo(sport) if dataset == "combo" else load_forward_nba())
    rows, scores, variants = [], [], {}
    # transfer variants
    variants_def = {
        "hgb_s_transfer_nanfeat": hist,
        "hgb_s_transfer_mktstruct_only": hist,
    }
    for vname, tr in variants_def.items():
        tr2 = tr.copy()
        if vname.endswith("mktstruct_only"):
            for c in FEATS[sport]:
                if c not in ("line", "alt_dist"):
                    tr2[c] = np.nan
        clf, cols = fit_hgb(tr2, sport)
        te[vname] = predict_hgb(clf, cols, te, sport)
        variants[vname] = {"train_rows": int(len(tr2)), "train_seasons": sorted(tr2.season.unique().tolist()),
                           "train_gid_overlap_with_test": 0,
                           "note": "trained on all proxy-priced historical seasons; 2026-27 rolling features unavailable -> NaN" if vname.endswith("nanfeat") else "trained with rolling features masked to NaN so train and test use identical inputs (market structure + ask only)"}
    preds = {v: te[v].to_numpy(float) for v in variants_def}
    base = {"track": "T1_real_kalshi", "sport": sport, "dataset": dataset, "real_kalshi_ask": True, "shard": shard,
            "price_source": info["price"], "test_season": "2026-27"}
    rows += grid_rows(te, preds, base)
    for v in preds:
        s = dict(base); s["predictor"] = v; s.update(score_vs_ask(te, preds[v])); scores.append(s)
    # logged model probabilities on the raw real-ask legs (not hgb_s)
    logged = {}
    if dataset == "legs_all":
        for c in ("model_p", "cal_p", "cal_use"):
            if c in raw.columns:
                logged["logged_" + c] = pd.to_numeric(raw[c], errors="coerce").to_numpy(float)
    elif dataset == "combo":
        for c in ("model_p", "cal_p", "placement_p_alt"):
            if c in raw.columns:
                logged["logged_" + c] = pd.to_numeric(raw[c], errors="coerce").to_numpy(float)
    else:
        logged["logged_f_p_model"] = pd.to_numeric(raw.f_p_model, errors="coerce").to_numpy(float)
    b2 = dict(base); b2["track"] = "T1_real_kalshi_logged_model"
    rows += grid_rows(raw, logged, b2)
    for k, p in logged.items():
        if np.isfinite(p).sum() >= 20:
            s = dict(b2); s["predictor"] = k; s["n_with_pred"] = int(np.isfinite(p).sum())
            mm = np.isfinite(p)
            s.update(score_vs_ask(raw[mm], p[mm])); scores.append(s)
    # market-only baselines on raw legs
    for sname, lo, hi, side in ASK_SLICES:
        m = np.ones(len(raw), bool)
        if lo is not None: m &= raw.ask.to_numpy() >= lo
        if hi is not None: m &= raw.ask.to_numpy() < hi
        if side is not None: m &= raw.side.to_numpy() == side
        sub = raw[m]
        if len(sub) == 0:
            continue
        a = sub.ask.to_numpy(float); y = sub.y.to_numpy(float)
        cost = a + fee(a)
        r = dict(base); r.update({"track": "T1_real_kalshi_market_baseline", "predictor": "buy_all_at_ask", "rule": f"buy_all|{sname}",
                                  "slice": sname, "n": int(len(sub)), "hit": float(y.mean()), "mean_ask": float(a.mean())})
        r.update(ratio_stats(y - cost, cost, sub.game.to_numpy(), sub.date.to_numpy()))
        r.update(mean_stats(y - a, sub.game.to_numpy(), sub.date.to_numpy(), prefix="gap_hit_minus_ask_"))
        rows.append(r)
    return {"rows": rows, "scores": scores, "transfer_info": info, "raw_info": raw_info, "variants": variants,
            "holdout_rows": info["holdout_rows"] + raw_info["holdout_rows"]}


def job_nfl_tail_audit(shard):
    d = load_hist("NFL")
    s = pd.read_parquet(DATA / "fs_scored_nfl.parquet").drop(columns=["sport", "season"])
    m = d.merge(s, on="leg_id", how="left", validate="1:1")
    out = {"shard": shard, "track": "T1_nfl_lgbm_tail_audit", "joined": int(len(m)), "match": float(m.p_lgbm_tail.notna().mean())}
    # pair YES/NO rows of same contract
    key = ["gid", "player_key", "market", "line"]
    piv = m.pivot_table(index=key, columns="side", values=["ask", "fair", "hit", "p_lgbm_tail"], aggfunc="first")
    piv.columns = [f"{a}_{b}" for a, b in piv.columns]
    piv = piv.dropna(subset=["ask_YES", "ask_NO"])
    out["paired_contracts"] = int(len(piv))
    out["ask_yes_plus_no_mean"] = float((piv.ask_YES + piv.ask_NO).mean())
    out["ask_yes_plus_no_share_gt_1"] = float(((piv.ask_YES + piv.ask_NO) > 1.0).mean())
    out["hit_yes_plus_no_mean"] = float((piv.hit_YES + piv.hit_NO).mean())
    out["corr_ask_yes_vs_1_minus_ask_no"] = float(np.corrcoef(piv.ask_YES, 1 - piv.ask_NO)[0, 1])
    out["mean_abs_ask_yes_minus_fair_yes"] = float((piv.ask_YES - piv.fair_YES).abs().mean())
    rows = []
    for season in ("2024-25", "2025-26"):
        g = m[m.season == season]
        for pc in ("p_lgbm_tail", "p_mono_lgbm_tail"):
            for f in (0.75, 0.80, 0.85):
                sel = g[g[pc] >= f]
                if len(sel) == 0:
                    continue
                a = sel.ask.to_numpy(float); y = sel.y.to_numpy(float)
                cost = a + fee(a)
                r = {"track": "T1_nfl_lgbm_tail_audit", "sport": "NFL", "test_season": season, "predictor": pc,
                     "rule": f"{pc}|floor_{f:.2f}", "price_source": "book_contract", "real_kalshi_ask": False, "shard": shard,
                     "n": int(len(sel)), "hit": float(y.mean()), "mean_p": float(sel[pc].mean()), "mean_ask": float(a.mean()),
                     "mean_fair": float(sel.fair.mean()), "share_yes": float((sel.side == "YES").mean()),
                     "share_ask_lt_0.60": float((a < 0.60).mean()),
                     "brier_model": brier(y, sel[pc]), "brier_ask": brier(y, a), "brier_fair": brier(y, sel.fair)}
                r.update(ratio_stats(y - cost, cost, sel.game.to_numpy(), sel.date.to_numpy()))
                # complement check: for each selected leg, the opposite side of the same contract
                kk = sel[key + ["side"]].copy()
                opp = m[key + ["side", "ask", "fair", "y", pc]].copy()
                opp["side"] = np.where(opp.side == "YES", "NO", "YES")
                j = kk.merge(opp, on=key + ["side"], how="left")
                r["opp_side_mean_ask"] = float(j.ask.mean())
                r["opp_side_hit"] = float(j.y.mean())
                r["selected_plus_opp_ask_mean"] = float((sel.ask.to_numpy() + j.ask.to_numpy()).mean())
                # reliability: is the tail model calibrated in this region?
                r["model_minus_hit"] = float(sel[pc].mean() - y.mean())
                r["ask_minus_hit"] = float(a.mean() - y.mean())
                rows.append(r)
    # calibration by model band
    cal = []
    for season in ("2024-25", "2025-26"):
        g = m[m.season == season]
        for lo, hi in ((0.0, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.75), (0.75, 0.8), (0.8, 0.85), (0.85, 0.9), (0.9, 1.01)):
            sel = g[(g.p_lgbm_tail >= lo) & (g.p_lgbm_tail < hi)]
            if len(sel):
                cal.append({"season": season, "band_lo": lo, "band_hi": hi, "n": int(len(sel)), "mean_p": float(sel.p_lgbm_tail.mean()),
                            "hit": float(sel.y.mean()), "mean_ask": float(sel.ask.mean()), "mean_fair": float(sel.fair.mean())})
    # ask distribution overall
    out["ask_describe"] = {k: float(v) for k, v in m.ask.describe().items()}
    out["price_sources"] = m.price_source.value_counts().to_dict()
    out["rows"] = rows
    out["calibration"] = cal
    out["holdout_rows"] = holdout_check(m.date)
    # real Kalshi NFL comparison: logged model on real asks in high bands
    real_rows = []
    for ds, (rd, info) in {"legs_all": load_legs_all("NFL"), "combo": load_combo("NFL")}.items():
        pc = "cal_p" if "cal_p" in rd.columns else None
        for c in ("model_p", "cal_p", "placement_p_alt"):
            if c not in rd.columns:
                continue
            p = pd.to_numeric(rd[c], errors="coerce").to_numpy(float)
            for f in (0.75, 0.85):
                sel = rd[np.isfinite(p) & (p >= f)]
                if len(sel) < 5:
                    real_rows.append({"dataset": ds, "predictor": "logged_" + c, "floor": f, "n": int(len(sel))})
                    continue
                a = sel.ask.to_numpy(float); y = sel.y.to_numpy(float); cost = a + fee(a)
                rr = {"dataset": ds, "predictor": "logged_" + c, "floor": f, "n": int(len(sel)), "hit": float(y.mean()),
                      "mean_ask": float(a.mean()), "real_kalshi_ask": True}
                rr.update(ratio_stats(y - cost, cost, sel.game.to_numpy(), sel.date.to_numpy()))
                real_rows.append(rr)
    out["real_kalshi_nfl_floor_compare"] = real_rows
    return out
