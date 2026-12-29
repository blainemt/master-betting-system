
# ----------------------------------------------------------------------------- stage A
NUM_FEATS = BASE_NUM + ["logit_ask", "is_yes", "line_minus_mean", "alt_dist_from_mean", "cushion_sd",
    "exp_margin", "game_total", "total_vs_spread_ratio", "pace_proxy", "pace_dev", "usage_proxy",
    "starter_proxy", "usage_x_margin", "starter_x_margin", "usage_x_yes", "rest_any", "sched_density",
    "lu_vacated", "lu_n_absent_reg", "lu_n_listed", "lu_listed_usage", "vacated_x_usage", "vacated_share",
    "vacated_x_margin", "prot_style", "fwd_state_matched", "l5_min", "season_min", "starter_known"]
CAT_FEATS = ["sport", "market", "side", "price_source", "blowout_regime", "fav_dog", "usage_tier", "vacated_tier", "source"]
KEEP_OUT = ["sport", "date", "dstr", "gid", "market", "side", "line", "ask", "hit", "source", "real_ask",
            "blowout_regime", "fav_dog", "usage_tier", "vacated_tier", "prot_label", "prot_known",
            "exp_margin", "lu_vacated", "lu_n_absent_reg", "realized_margin_abs", "month", "f_p_model"]

def prepare_stage_a(src, out):
    ck = os.path.join(out, "ckpt_stage_a_features.parquet")
    if os.path.exists(ck):
        df = pd.read_parquet(ck)
        log("stage A features loaded from checkpoint", df.shape)
        return df
    lf = build_lineup_features(src, os.path.join(out, "ckpt_lineup.pkl"))
    hist = src["legs"].copy()
    fw = carry_forward_player_state(hist, src["forward"])
    parts = [hist, src["mlb"].copy(), src["ncaaf"].copy()]
    la = load_legs_all_cached(src)
    frames = []
    for d in parts:
        frames.append(d)
    df = pd.concat(frames, ignore_index=True, sort=False)
    df = attach_lineup(df, lf)
    df = add_regime_features(df)
    fw = add_regime_features(fw)
    fw["split_hint"] = "forward_2026_27"
    outs = [df, fw]
    if len(la):
        la = add_regime_features(la)
        # realized margin is EX-POST: diagnostic bucket only, never a feature
        la["realized_regime"] = blowout_bucket(la["realized_margin_abs"].values)
        la.loc[la.prot_known == 1, "prot_label"] = "prot_ticker"
        la.loc[(la.prot_known == 0) & (la.prot_label == "prot_style"), "prot_label"] = "prot_style"
        la["split_hint"] = "forward_real_kalshi"
        outs.append(la)
    alld = pd.concat(outs, ignore_index=True, sort=False)
    alld["real_ask"] = alld["real_ask"].fillna(False).astype(bool)
    alld.to_parquet(ck, index=False)
    log("stage A features", alld.shape, alld.groupby(["source"]).size().to_dict())
    return alld

_LEGS_ALL = {}
def load_legs_all_cached(src):
    if "la" not in _LEGS_ALL:
        _LEGS_ALL["la"] = load_legs_all(src["dd"])
    return _LEGS_ALL["la"]

def stage_a(df, out, device, gpu, smoke):
    ckdir = os.path.join(out, "ckpt_stage_a"); os.makedirs(ckdir, exist_ok=True)
    hist = df[df.split_hint.isna()] if "split_hint" in df else df
    fwd = df[df.split_hint.notna()] if "split_hint" in df else df.iloc[:0]
    num_cols = [c for c in NUM_FEATS if c in df.columns]
    cat_cols = [c for c in CAT_FEATS if c in df.columns]
    for c in cat_cols:
        df[c] = df[c].astype(str)
    hist = df[df.split_hint.isna()] if "split_hint" in df else df
    fwd = df[df.split_hint.notna()] if "split_hint" in df else df.iloc[:0]
    months = sorted(hist.month.unique())
    # expanding monthly walk-forward: test months from the 2nd season onward
    test_months = [m for m in months if m >= "2024-09"]
    if smoke:
        test_months = test_months[:2]
    epochs = 3 if smoke else 14
    fold_info = []
    log("stage A months", months, "test", test_months, "features", len(num_cols), "+", len(cat_cols))
    for mth in test_months:
        fp = os.path.join(ckdir, f"fold_{mth}.parquet")
        if os.path.exists(fp):
            fold_info.append({"month": mth, "resumed": True}); log("fold", mth, "resumed from checkpoint"); continue
        tr = hist[hist.month < mth]; te = hist[hist.month == mth]
        if smoke:
            tr = tr.sample(min(len(tr), 150000), random_state=0); te = te.sample(min(len(te), 20000), random_state=0)
        if len(tr) < 2000 or len(te) < 50: continue
        t = time.time()
        F = Feat(num_cols, cat_cols).fit(tr)
        preds, tt = fit_predict_all(F, tr, te, device, gpu, epochs)
        o = te[[c for c in KEEP_OUT if c in te.columns]].copy()
        o["p_ask"] = o["ask"].values
        for k, v in preds.items(): o["p_" + k] = np.asarray(v, np.float32)
        o["split"] = "walkforward_oos"; o["fold"] = mth
        o.to_parquet(fp + ".tmp", index=False); os.replace(fp + ".tmp", fp)
        fold_info.append({"month": mth, "train_rows": int(len(tr)), "test_rows": int(len(te)), "secs": round(time.time() - t, 1), **tt})
        log(f"fold {mth}: train {len(tr)} test {len(te)} in {time.time()-t:.1f}s {tt}")
    # forward holdouts: train on all history strictly before the forward period
    for hint in ["forward_2026_27", "forward_real_kalshi"]:
        te = fwd[fwd.split_hint == hint]
        if len(te) == 0: continue
        fp = os.path.join(ckdir, f"fold_{hint}.parquet")
        if os.path.exists(fp):
            fold_info.append({"month": hint, "resumed": True}); log("fold", hint, "resumed from checkpoint"); continue
        tr = hist[hist.date < te.date.min()]
        if smoke:
            tr = tr.sample(min(len(tr), 150000), random_state=0)
        t = time.time()
        F = Feat(num_cols, cat_cols).fit(tr)
        preds, tt = fit_predict_all(F, tr, te, device, gpu, epochs)
        o = te[[c for c in KEEP_OUT + ["realized_regime"] if c in te.columns]].copy()
        o["p_ask"] = o["ask"].values
        for k, v in preds.items(): o["p_" + k] = np.asarray(v, np.float32)
        o["split"] = hint; o["fold"] = hint
        o.to_parquet(fp + ".tmp", index=False); os.replace(fp + ".tmp", fp)
        fold_info.append({"month": hint, "train_rows": int(len(tr)), "test_rows": int(len(te)), "secs": round(time.time() - t, 1), **tt})
        log(f"{hint}: train {len(tr)} test {len(te)} in {time.time()-t:.1f}s {tt}")
    oos = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(ckdir, "fold_*.parquet")))], ignore_index=True)
    meta = {"folds": fold_info, "features_num": num_cols, "features_cat": cat_cols}
    jdump(meta, os.path.join(out, "ckpt_stage_a_meta.json"))
    oos.to_parquet(os.path.join(out, "batch04_stage_a_oos_predictions.parquet"), index=False)
    return oos, meta

# ----------------------------------------------------------------------------- stage A evaluation
def seg_scores(s):
    y = s.hit.values.astype(float)
    res = {"n": int(len(s)), "hit_rate": round(float(y.mean()), 4), "mean_ask": round(float(s.ask.mean()), 4)}
    ba = brier(y, s.p_ask.values); la = logloss(y, s.p_ask.values)
    res["ask_brier"] = round(ba, 5); res["ask_logloss"] = round(la, 5)
    for m in MODELS[1:]:
        p = s["p_" + m].values.astype(float)
        res[m + "_brier"] = round(brier(y, p), 5)
        res[m + "_brier_delta_vs_ask"] = round(ba - brier(y, p), 5)
        res[m + "_logloss_delta_vs_ask"] = round(la - logloss(y, p), 5)
    return res

def segment_table(oos):
    rows = []
    splits = list(oos.split.unique())
    dims = {
        "all": lambda d: pd.Series("all", index=d.index),
        "blowout": lambda d: "blowout=" + d.blowout_regime.astype(str),
        "side": lambda d: "side=" + d.side.astype(str),
        "prot": lambda d: "prot=" + d.prot_label.astype(str),
        "usage": lambda d: "usage=" + d.usage_tier.astype(str),
        "vacated": lambda d: "vacated=" + d.vacated_tier.astype(str),
        "favdog": lambda d: "favdog=" + d.fav_dog.astype(str),
        "blowout_x_side": lambda d: "blowout=" + d.blowout_regime.astype(str) + "|side=" + d.side.astype(str),
        "blowout_x_side_x_prot": lambda d: "blowout=" + d.blowout_regime.astype(str) + "|side=" + d.side.astype(str) + "|prot=" + d.prot_label.astype(str),
        "vacated_x_side": lambda d: "vacated=" + d.vacated_tier.astype(str) + "|side=" + d.side.astype(str),
        "usage_x_blowout": lambda d: "usage=" + d.usage_tier.astype(str) + "|blowout=" + d.blowout_regime.astype(str),
    }
    for split in splits:
        ds = oos[oos.split == split]
        for sport in ["ALL"] + CORE:
            d = ds if sport == "ALL" else ds[ds.sport == sport]
            if len(d) == 0: continue
            for dname, fn in dims.items():
                lab = fn(d)
                for lv, idx in lab.groupby(lab).groups.items():
                    s = d.loc[idx]
                    if len(s) < 50: continue
                    if dname != "all" and (str(lv).endswith("unknown")) and dname in ("usage", "vacated", "favdog"):
                        continue
                    r = {"split": split, "sport": sport, "dim": dname, "segment": str(lv)}
                    r.update(seg_scores(s))
                    rows.append(r)
        if "realized_regime" in ds and ds.realized_regime.notna().any():
            for sport in ["ALL"] + CORE:
                d = ds if sport == "ALL" else ds[ds.sport == sport]
                for lv, s in d.groupby("realized_regime"):
                    if len(s) < 50: continue
                    r = {"split": split, "sport": sport, "dim": "realized_margin_expost_diagnostic", "segment": "realized=" + str(lv)}
                    r.update(seg_scores(s)); rows.append(r)
    return rows

def candidate_rules(oos):
    """Selection rules evaluated on walk-forward OOS and forward sets."""
    rules = []
    model_rules = ["torch_resid", "xgboost_cuda", "catboost_gpu", "lightgbm_cpu", "ensemble", "ens_shrink"]
    edges = [0.0, 0.02]
    seg_defs = []
    base = oos
    # segments
    seg_defs.append(("all", pd.Series(True, index=base.index)))
    for b in ["lt4", "4_8.5", "9_13.5", "14plus"]:
        seg_defs.append((f"blowout={b}", base.blowout_regime == b))
    for sd in ["YES", "NO"]:
        seg_defs.append((f"side={sd}", base.side == sd))
        for b in ["lt4", "4_8.5", "9_13.5", "14plus"]:
            seg_defs.append((f"blowout={b}|side={sd}", (base.blowout_regime == b) & (base.side == sd)))
    for pl in ["prot_style", "prot_ticker", "non_prot"]:
        seg_defs.append((f"prot={pl}", base.prot_label == pl))
        for b in ["lt4", "4_8.5", "9_13.5", "14plus"]:
            seg_defs.append((f"prot={pl}|blowout={b}", (base.prot_label == pl) & (base.blowout_regime == b)))
    for vt in ["regular_absent", "no_regular_absent"]:
        seg_defs.append((f"vacated={vt}", base.vacated_tier == vt))
        for sd in ["YES", "NO"]:
            seg_defs.append((f"vacated={vt}|side={sd}", (base.vacated_tier == vt) & (base.side == sd)))
    for ut in ["high_usage", "low_usage"]:
        for b in ["9_13.5", "14plus", "lt4"]:
            seg_defs.append((f"usage={ut}|blowout={b}", (base.usage_tier == ut) & (base.blowout_regime == b)))
    seg_defs.append(("floor_yes_ask80plus", (base.side == "YES") & (base.ask >= 0.80)))
    seg_defs.append(("ceiling_no_ask80plus", (base.side == "NO") & (base.ask >= 0.80)))
    return seg_defs, model_rules, edges

def eval_selection(s, model, edge):
    if len(s) == 0:
        return None
    p = s["p_" + model].values.astype(float); a = s.ask.values.astype(float); y = s.hit.values.astype(float)
    fee = fee_of(a)
    sel = (p - a - fee) > edge
    n = int(sel.sum())
    base_ev = float(np.mean(y - a - fee))
    out = {"n_segment": int(len(s)), "n": n, "segment_base_ev_after_fee": round(base_ev, 5)}
    if n < 5:
        return out
    ev = y[sel] - a[sel] - fee[sel]
    out.update({
        "wins": int(y[sel].sum()), "losses": int(n - y[sel].sum()),
        "hit_rate": round(float(y[sel].mean()), 4), "mean_ask": round(float(a[sel].mean()), 4),
        "ev_per_contract_after_fee": round(float(ev.mean()), 5),
        "roi_after_fee": round(float(ev.mean() / np.mean(a[sel] + fee[sel])), 4),
        "ev_delta_vs_segment": round(float(ev.mean()) - base_ev, 5),
    })
    tg = clustered_t(ev, s.gid.values[sel]); td = clustered_t(ev, s.dstr.values[sel])
    out["t_game"] = tg["t"]; out["t_date"] = td["t"]; out["clusters_game"] = tg["clusters"]; out["clusters_date"] = td["clusters"]
    ts = [x for x in [tg["t"], td["t"]] if x is not None]
    out["t_min_clustered"] = min(ts) if ts else None
    ps = [x for x in [tg["p_one"], td["p_one"]] if x is not None]
    out["p_one_max_clustered"] = max(ps) if ps else None
    ys = y[sel]
    out["brier_delta_vs_ask_selected"] = round(brier(ys, a[sel]) - brier(ys, p[sel]), 5)
    out["brier_delta_vs_ask_segment"] = round(brier(y, a) - brier(y, p), 5)
    out["real_ask_share"] = round(float(s.real_ask.values[sel].astype(bool).mean()), 4)
    return out

def stage_a_eval(oos):
    oos = oos.copy()
    oos["real_ask"] = oos["real_ask"].fillna(False).astype(bool)
    seg_rows = segment_table(oos)
    seg_defs, model_rules, edges = candidate_rules(oos)
    wf = oos[oos.split == "walkforward_oos"]
    fw1 = oos[oos.split == "forward_2026_27"]
    fw2 = oos[oos.split == "forward_real_kalshi"]
    cands = []
    sports = ["ALL"] + CORE
    for seg_name, seg_mask in seg_defs:
        for sport in sports:
            sm = seg_mask & ((oos.sport == sport) if sport != "ALL" else True)
            idx = oos.index[sm]
            if len(idx) == 0: continue
            sub = oos.loc[idx]
            for model in model_rules:
                for edge in edges:
                    w = eval_selection(sub[sub.split == "walkforward_oos"], model, edge)
                    if w is None or w.get("n", 0) < 20: continue
                    f1 = eval_selection(sub[sub.split == "forward_2026_27"], model, edge)
                    f2 = eval_selection(sub[sub.split == "forward_real_kalshi"], model, edge)
                    # combined forward = both real-ask forward sets
                    fc = eval_selection(sub[sub.split.isin(["forward_2026_27", "forward_real_kalshi"])], model, edge)
                    cands.append({"segment": seg_name, "sport": sport, "rule": f"{model}|edge>{edge:.2f}", "model": model,
                                  "wf": w, "forward_fs": f1, "forward_real_kalshi": f2, "forward": fc})
    # multiple testing on forward combined p
    ntests = len(cands)
    pf = [c["forward"].get("p_one_max_clustered") if c["forward"] else None for c in cands]
    pf = [np.nan if x is None else x for x in pf]
    q = bh_qvalues(pf)
    promoted = []; shadow = []
    for i, c in enumerate(cands):
        w = c["wf"]; f = c["forward"] or {}
        c["forward_bonf_p"] = (min(1.0, pf[i] * ntests) if np.isfinite(pf[i]) else None)
        c["forward_bh_q"] = (float(q[i]) if np.isfinite(q[i]) else None)
        reasons = []
        fn = f.get("n", 0) or 0; fwin = f.get("wins", 0) or 0; floss = f.get("losses", 0) or 0
        if fn < 50: reasons.append(f"forward_n {fn} < 50")
        if fwin < 3: reasons.append(f"forward_wins {fwin} < 3")
        if floss < 3: reasons.append(f"forward_losses {floss} < 3")
        wt = w.get("t_min_clustered")
        ft = f.get("t_min_clustered")
        if wt is None or wt < 2.0: reasons.append(f"wf min clustered t {wt} < 2.0")
        if ft is None or ft < 3.0: reasons.append(f"forward min clustered t {ft} < 3.0")
        if c["forward_bonf_p"] is None or c["forward_bonf_p"] >= 0.05: reasons.append("forward Bonferroni p >= 0.05")
        if c["forward_bh_q"] is None or c["forward_bh_q"] >= 0.05: reasons.append("forward BH q >= 0.05")
        bd = f.get("brier_delta_vs_ask_segment")
        if bd is None or bd <= 0: reasons.append(f"forward Brier delta vs ask {bd} <= 0")
        if (f.get("ev_per_contract_after_fee") or -1) <= 0: reasons.append("forward EV after fee <= 0")
        if (w.get("ev_per_contract_after_fee") or -1) <= 0: reasons.append("wf EV after fee <= 0")
        shadow_only = c["sport"] == "NCAAB" or (c["sport"] == "ALL" and False)
        if c["sport"] == "NCAAB": reasons.append("NCAAB shadow-only")
        real_share_f = f.get("real_ask_share"); real_share_w = w.get("real_ask_share")
        synthetic = (real_share_f is not None and real_share_f < 0.999) or (real_share_w is not None and real_share_w < 0.999) or c["sport"] in ("MLB", "NCAAF")
        if synthetic: reasons.append("synthetic/p0 baseline prices in selection -> capped at SHADOW")
        if not reasons:
            c["status"] = "PROMOTE"
        elif len([r for r in reasons if not r.startswith("NCAAB") and not r.startswith("synthetic")]) == 0:
            c["status"] = "SHADOW"
        elif (ft is not None and ft >= 2.0 and fn >= 50 and (f.get("ev_per_contract_after_fee") or -1) > 0):
            c["status"] = "SHADOW"
        else:
            c["status"] = "REJECT"
        c["reasons"] = reasons
    return seg_rows, cands, ntests
