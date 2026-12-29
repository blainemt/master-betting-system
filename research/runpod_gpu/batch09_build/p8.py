
# ----------------------------------------------------------------------------- stage A
LEG_MODELS = ["ask", "ask_recal", "sharp_blend", "xgb_cuda", "cat_gpu", "torch_resid"]

def stage_a(legs, device, gpu, smoke, n_blocks):
    df = legs.sort_values(["event_date", "event"]).reset_index(drop=True)
    blocks = walk_forward_blocks(df.event_date.values, n_blocks, 0.35)
    oos = []
    folds = []
    rounds = 120 if smoke else 400
    iters = 150 if smoke else 600
    epochs = 20 if smoke else 80
    for fi, (d0, d1) in enumerate(blocks):
        tr = df[df.event_date < d0]
        te = df[(df.event_date >= d0) & (df.event_date <= d1)]
        # zero game overlap
        te = te[~te.event.isin(set(tr.event))]
        if len(tr) < 200 or len(te) < 20: continue
        assert not (set(tr.event) & set(te.event)), "game overlap"
        Xtr, Xte = leg_features(tr), leg_features(te)
        ytr = tr.hit.values.astype(float)
        otr, ote = logit(tr.ask.values), logit(te.ask.values)
        out = te.copy()
        out["fold"] = fi
        out["p_ask"] = te.ask.values
        a = fit_offset_recal(ytr, otr)
        out["p_ask_recal"] = sigmoid(ote + a)
        # sharp blend: logit(ask) + b*(logit(sharp)-logit(ask)) fitted on matched train rows
        mtr = tr.sharp_matched.values == 1
        b = 0.0
        if mtr.sum() >= 100:
            from scipy.optimize import minimize_scalar
            dd = logit(tr.p_sharp_novig.values[mtr]) - otr[mtr]
            yy = ytr[mtr]
            def nll(bb):
                p = clip(sigmoid(otr[mtr] + bb * dd), 1e-6, 1 - 1e-6)
                return -np.sum(yy * np.log(p) + (1 - yy) * np.log(1 - p))
            b = float(minimize_scalar(nll, bounds=(-1.0, 2.0), method="bounded").x)
        dte = np.where(te.sharp_matched.values == 1, logit(te.p_sharp_novig.fillna(te.ask).values) - ote, 0.0)
        out["p_sharp_blend"] = sigmoid(ote + a + b * dte)
        bx = train_xgb(Xtr, ytr, otr, gpu, rounds=rounds)
        out["p_xgb_cuda"] = pred_xgb(bx, Xte, ote)
        bc = train_cat(Xtr, ytr, otr, gpu, iters=iters)
        out["p_cat_gpu"] = pred_cat(bc, Xte, ote)
        bt = train_torch(Xtr, ytr, otr, device, epochs=epochs)
        out["p_torch_resid"] = pred_torch(bt, Xte, ote, device)
        oos.append(out)
        folds.append({"fold": fi, "train_legs": int(len(tr)), "test_legs": int(len(te)), "test_start": str(d0.date()),
                      "test_end": str(d1.date()), "train_matched": int(tr.sharp_matched.sum()), "test_matched": int(te.sharp_matched.sum()),
                      "recal_intercept": a, "sharp_blend_weight": b})
        log(f"stageA fold {fi}: train {len(tr)} test {len(te)} {d0.date()}..{d1.date()} matched_test {int(te.sharp_matched.sum())}")
    oos = pd.concat(oos, ignore_index=True) if oos else pd.DataFrame()
    # final models on all data (for stage C construction scoring of pool legs: use OOS preds where available)
    return oos, folds

def score_slice(d, label):
    res = {"slice": label, "n": int(len(d))}
    if not len(d):
        return res
    y = d.hit.values
    res.update({"hit_rate": float(y.mean()), "mean_ask": float(d.ask.mean()), "bust_rate": float(1 - y.mean()),
                "n_dates": int(d.event_date.nunique()), "n_games": int(d.event.nunique())})
    for m in LEG_MODELS:
        c = f"p_{m}"
        if c in d:
            res[f"brier_{m}"] = brier(y, d[c])
            res[f"logloss_{m}"] = logloss(y, d[c])
    if d.sharp_matched.sum() > 0:
        mm = d[d.sharp_matched == 1]
        res["matched_n"] = int(len(mm))
        res["matched_mean_p_sharp"] = float(mm.p_sharp_novig.mean())
        res["matched_mean_ask"] = float(mm.ask.mean())
        res["matched_hit_rate"] = float(mm.hit.mean())
        res["matched_brier_sharp_novig"] = brier(mm.hit, mm.p_sharp_novig)
        res["matched_brier_ask"] = brier(mm.hit, mm.ask)
        res["matched_logloss_sharp_novig"] = logloss(mm.hit, mm.p_sharp_novig)
        res["matched_logloss_ask"] = logloss(mm.hit, mm.ask)
    # realized EV after fee at ask (buy leg at ask)
    res["realized_ev_after_fee_all"] = float((d.hit - d.ask - fee_of(d.ask)).mean())
    return res

def stage_a_eval(oos, fwd_start):
    res = []
    if not len(oos): return res
    main = oos[oos.sport != "NCAAB"]
    res.append(score_slice(main, "main_ex_ncaab_all_oos"))
    res.append(score_slice(main[main.sharp_matched == 1], "main_ex_ncaab_sharp_matched"))
    res.append(score_slice(main[main.sharp_matched == 0], "main_ex_ncaab_unmatched"))
    hp = main[(main.ask >= 0.80) & (main.ask <= 0.95)]
    res.append(score_slice(hp, "main_high_prob_80_95"))
    res.append(score_slice(hp[hp.prot == 1], "main_protected_series_80_95"))
    res.append(score_slice(hp[hp.sharp_matched == 1], "main_high_prob_80_95_sharp_matched"))
    res.append(score_slice(main[main.event_date >= fwd_start], "main_forward"))
    res.append(score_slice(oos[oos.sport == "NCAAB"], "ncaab_shadow_only"))
    return res

def bust_filter_tests(oos, fwd_start):
    """Simple sharp-discrepancy filters on high-prob legs: remove legs where sharp says Kalshi is overpriced."""
    out = []
    main = oos[(oos.sport != "NCAAB") & (oos.ask >= 0.80) & (oos.ask <= 0.95)]
    for prot_only in [False, True]:
        base = main[main.prot == 1] if prot_only else main
        for thr in [-0.04, -0.02, 0.0, 0.02]:
            keep = base[(base.sharp_matched == 0) | (base.sharp_minus_kalshi >= thr)]
            veto = base[(base.sharp_matched == 1) & (base.sharp_minus_kalshi < thr)]
            row = {"protected_only": prot_only, "keep_if_sharp_minus_kalshi_ge": thr, "n_base": int(len(base)),
                   "base_hit": float(base.hit.mean()) if len(base) else None, "base_mean_ask": float(base.ask.mean()) if len(base) else None,
                   "n_kept": int(len(keep)), "kept_hit": float(keep.hit.mean()) if len(keep) else None,
                   "n_vetoed": int(len(veto)), "vetoed_hit": float(veto.hit.mean()) if len(veto) else None,
                   "vetoed_mean_ask": float(veto.ask.mean()) if len(veto) else None,
                   "kept_ev_after_fee": float((keep.hit - keep.ask - fee_of(keep.ask)).mean()) if len(keep) else None,
                   "base_ev_after_fee": float((base.hit - base.ask - fee_of(base.ask)).mean()) if len(base) else None}
            fw = keep[keep.event_date >= fwd_start]
            row["forward_kept_n"] = int(len(fw))
            row["forward_kept_ev_after_fee"] = float((fw.hit - fw.ask - fee_of(fw.ask)).mean()) if len(fw) else None
            out.append(row)
    # model-based veto: remove worst 10%/20% by predicted bust (1 - p_model)
    for m in ["xgb_cuda", "cat_gpu", "torch_resid"]:
        c = f"p_{m}"
        if c not in main: continue
        for frac in [0.10, 0.20]:
            if not len(main): continue
            cut = main[c].quantile(frac)
            keep = main[main[c] > cut]
            out.append({"model_veto": m, "veto_bottom_frac": frac, "n_base": int(len(main)), "base_hit": float(main.hit.mean()),
                        "n_kept": int(len(keep)), "kept_hit": float(keep.hit.mean()) if len(keep) else None,
                        "kept_ev_after_fee": float((keep.hit - keep.ask - fee_of(keep.ask)).mean()) if len(keep) else None,
                        "base_ev_after_fee": float((main.hit - main.ask - fee_of(main.ask)).mean())})
    return out

def positive_ev_selection(oos, fwd_start):
    out = []
    main = oos[oos.sport != "NCAAB"]
    sels = {
        "all_legs": main,
        "sharp_edge_gt_0": main[(main.sharp_matched == 1) & (main.sharp_minus_kalshi - fee_of(main.ask) > 0)],
        "sharp_edge_gt_0.02": main[(main.sharp_matched == 1) & (main.sharp_minus_kalshi - fee_of(main.ask) > 0.02)],
        "sharp_edge_lt_-0.02": main[(main.sharp_matched == 1) & (main.sharp_minus_kalshi < -0.02)],
    }
    for m in ["xgb_cuda", "cat_gpu", "torch_resid", "sharp_blend"]:
        c = f"p_{m}"
        if c in main:
            sels[f"{m}_ev_gt_0"] = main[main[c] - main.ask - fee_of(main.ask) > 0]
            sels[f"{m}_ev_gt_0.02"] = main[main[c] - main.ask - fee_of(main.ask) > 0.02]
    for k, d in sels.items():
        if not len(d):
            out.append({"selection": k, "n": 0}); continue
        ev = d.hit - d.ask - fee_of(d.ask)
        t, p = min_cluster_t(ev.values, d.event.values, d.event_date.astype(str).values)
        fw = d[d.event_date >= fwd_start]
        evf = fw.hit - fw.ask - fee_of(fw.ask)
        tf, pf = min_cluster_t(evf.values, fw.event.values, fw.event_date.astype(str).values) if len(fw) else (None, None)
        out.append({"selection": k, "n": int(len(d)), "hit": float(d.hit.mean()), "mean_ask": float(d.ask.mean()),
                    "realized_ev_after_fee": float(ev.mean()), "clustered_t": t, "p_one": p,
                    "forward_n": int(len(fw)), "forward_ev_after_fee": float(evf.mean()) if len(fw) else None, "forward_clustered_t": tf})
    return out
