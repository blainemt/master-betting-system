
# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch08/data")
    ap.add_argument("--out-dir", default="/root/batch08/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=4000000)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    import torch
    gpu = (not args.cpu) and torch.cuda.is_available()
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log(f"{VERSION} start smoke={args.smoke} gpu={gpu} device={gpu_name} torch={torch.__version__}")
    if gpu:
        x = torch.randn(2048, 2048, device=device); torch.cuda.synchronize()
        log("cuda matmul check", float((x @ x).sum()))
    assert "lightgbm" not in sys.modules
    dd = args.data_dir
    inputs = {}
    for rel in ["freebuff_runs/fs_parlay_legs.parquet", "freebuff_runs/fs_parlay_forward_legs.parquet",
                "freebuff_runs/injury_espn_events.csv", "freebuff_runs/injury_official_events.csv",
                "freebuff_runs/injury_news_lag_kalshi_legs.csv", "loss_autopsy/legs_all.jsonl",
                "claude_handoff/real_ticket_legs_export.csv", "claude_handoff/real_tickets_export.csv",
                "combo/kalshi_combo_legs.parquet", "kalshi_scout/high_prob_legs_dec02.json"]:
        p = os.path.join(dd, rel)
        if os.path.exists(p):
            inputs[rel] = file_meta(p)
    script_sha = sha256(os.path.abspath(__file__))
    log("script sha256", script_sha)

    raw = load_real_legs(dd)
    scout = load_scout(dd)
    lag = load_injury_lag_listings(dd)
    price_map = build_price_map(raw[raw["price"].notna()], scout, lag)
    legs = dedupe_legs(raw, price_map)
    pg = load_postgame(dd)
    legs = legs.merge(pg, on="leg_key", how="left")
    legs = label_causes(legs)
    legs = add_pregame_features(legs, raw, dd)
    legs = finish_features(legs)
    assert (legs["date"] < CUTOFF).all()
    graded = legs[legs["hit"].notna()].copy()
    priced = graded[graded["ask"].notna() & (graded["ask"] > 0) & (graded["ask"] < 1)].copy()
    date_ranges = {}
    for s, g in raw.groupby("src"):
        date_ranges[s] = {"min": str(g["date"].min()), "max": str(g["date"].max()), "rows": int(len(g))}
    date_ranges["dedup_graded_legs"] = {"min": str(graded["date"].min()), "max": str(graded["date"].max()), "rows": int(len(graded))}
    for k, v in date_ranges.items():
        assert v["max"] < CUTOFF, f"holdout violation {k}"
    log("date ranges", json.dumps(date_ranges))
    coverage = {
        "raw_rows": int(len(raw)), "dedup_legs": int(len(legs)), "graded_hit_miss": int(len(graded)), "graded_priced": int(len(priced)),
        "protected_graded": int((graded["protected"] == 1).sum()), "protected_graded_priced": int((priced["protected"] == 1).sum()),
        "protected_by_sport": {k: int(v) for k, v in priced[priced["protected"] == 1]["sport"].value_counts().items()},
        "postgame_coverage_protected": float(graded.loc[graded["protected"] == 1, "has_postgame"].mean()),
        "postgame_coverage_nonprotected": float(graded.loc[graded["protected"] == 0, "has_postgame"].mean()),
        "injury_timeline_covered_protected": float(priced.loc[priced["protected"] == 1, "inj_timeline_covered"].mean()),
        "void_counts": {f"protected={p}": int(((legs["protected"] == p) & (legs["result"] == "void")).sum()) for p in [0, 1]},
        "void_dnp_share_protected": float((legs.loc[(legs["protected"] == 1) & (legs["result"] == "void"), "dnp"] == 1).mean()) if ((legs["protected"] == 1) & (legs["result"] == "void")).any() else None,
    }
    log("coverage", json.dumps(coverage))

    # ---------------- Stage 1 diagnosis
    stage1 = {
        "all_dates_main_sports": matched_gap(priced[priced["sport"].isin(MAIN)], "all dates, main sports (NCAAB excluded)"),
        "forward_main_sports": matched_gap(priced[priced["sport"].isin(MAIN) & (priced["date"] >= FORWARD_START)], "forward 2026-12-18..26, main sports"),
        "pre_forward_main_sports": matched_gap(priced[priced["sport"].isin(MAIN) & (priced["date"] < FORWARD_START)], "before 2026-12-18, main sports"),
        "ncaab_shadow": matched_gap(priced[priced["sport"] == "NCAAB"], "NCAAB shadow"),
        "same_line_pairs_all": same_line_pairs(graded, "same player/game/stat/threshold/side PROT vs STD, all dates"),
        "same_line_pairs_forward": same_line_pairs(graded[graded["date"] >= FORWARD_START], "same-line PROT vs STD, forward"),
    }
    log("stage1 done")

    # ---------------- Stage 2 models
    listings = pd.concat([scout, lag], ignore_index=True) if len(scout) or len(lag) else None
    pool = build_alt_pool(legs, listings, price_map)
    log("alt pool", len(pool), "graded", int(pool["graded"].sum()))

    # historical book/Kalshi forward legs as auxiliary binary training rows (pregame features only)
    aux = []
    for rel, srcname, only_kalshi in [("freebuff_runs/fs_parlay_legs.parquet", "hist_book", False),
                                      ("freebuff_runs/fs_parlay_forward_legs.parquet", "fwd_kalshi_legs", True)]:
        f = pd.read_parquet(os.path.join(dd, rel))
        f["date"] = f["date"].astype(str).str[:10]
        f = f[f["date"] < CUTOFF]
        if only_kalshi:
            f = f[f["price_source"].astype(str) == "kalshi_ask"]
        f["sport"] = f["sport"].map(norm_sport)
        f = f[f["sport"].isin(CORE)]
        f["ask"] = num(f["ask"]); f["hit"] = num(f["hit"])
        f = f[(f["ask"] >= 0.6) & (f["ask"] < 1) & f["hit"].isin([0, 1])]
        o = pd.DataFrame({"source": srcname, "sport": f["sport"].values, "date": f["date"].values,
                          "game": (f["sport"] + ":" + f["gid"].astype(str)).values,
                          "side": f["side"].astype(str).str.lower().values,
                          "market_family": [market_family(None, m) for m in f["market"]],
                          "ask": f["ask"].values, "hit": f["hit"].astype(int).values,
                          "model_p": num(f["f_p_model"]).values, "thr": num(f["line"]).values,
                          "protected": 0.0, "real_kalshi": 1.0 if only_kalshi else 0.0})
        aux.append(o)
    aux = pd.concat(aux, ignore_index=True)
    if args.smoke:
        aux = aux.sample(min(len(aux), 30000), random_state=0)
    aux = finish_features(aux)
    aux["bust"] = 1 - aux["hit"]
    assert (aux["date"] < CUTOFF).all()
    date_ranges["aux_hist_and_fwd_kalshi"] = {"min": str(aux["date"].min()), "max": str(aux["date"].max()), "rows": int(len(aux))}

    real = priced[priced["ask"] >= 0.5].copy()
    real["source"] = "real_kalshi_dedup"; real["real_kalshi"] = 1.0
    real["bust"] = 1 - real["hit"]
    levels = {c: sorted(set(real[c].unique()) | set(aux[c].unique())) for c in FEATS_CAT}
    feature_list = FEATS_NUM + [f"{c}={lv}" for c in FEATS_CAT for lv in levels[c]]

    real_dates = sorted(real["date"].unique())
    pre_dates = [d for d in real_dates if d < FORWARD_START]
    nblocks = 2 if args.smoke else 4
    blocks = [list(b) for b in np.array_split(np.array(pre_dates), nblocks)] if pre_dates else []
    folds = [{"name": f"wf{i+1}", "start": b[0], "end": b[-1], "kind": "wf"} for i, b in enumerate(blocks) if len(b)]
    folds.append({"name": "forward", "start": FORWARD_START, "end": "2026-12-26", "kind": "forward"})
    for i, f in enumerate(folds):
        f["order"] = i
    log("folds", json.dumps(folds))
    seeds = [0, 1] if args.smoke else [0, 1, 2, 3, 4]
    oos_parts = []; fold_reports = []; cause_reports = []; importances = {}
    cause_idx = {c: i for i, c in enumerate(CAUSES)}
    for fd in folds:
        tr_real = real[real["date"] < fd["start"]]
        tr_aux = aux[aux["date"] < fd["start"]]
        te = real[(real["date"] >= fd["start"]) & (real["date"] <= fd["end"])]
        te_games = set(te["game"])
        tr_real = tr_real[~tr_real["game"].isin(te_games)]
        tr_aux = tr_aux[~tr_aux["game"].isin(te_games)]
        overlap = len((set(tr_real["game"]) | set(tr_aux["game"])) & te_games)
        assert overlap == 0
        assert (len(tr_real) == 0 or tr_real["date"].max() < fd["start"]) and (len(tr_aux) == 0 or tr_aux["date"].max() < fd["start"])
        if len(te) == 0 or pd.concat([tr_real["bust"], tr_aux["bust"]]).nunique() < 2:
            log("skip fold", fd); continue
        tr = pd.concat([tr_aux, tr_real], ignore_index=True, sort=False)
        w = np.where(tr["real_kalshi"].values == 1, 4.0, 1.0) * np.where(tr["protected"].values == 1, 4.0, 1.0)
        Xtr = design(tr, levels); Xte = design(te, levels)
        btr = np.log(np.clip(1 - tr["ask"].values, 0.01, 0.99) / np.clip(tr["ask"].values, 0.01, 0.99)).astype(np.float32)
        bte = np.log(np.clip(1 - te["ask"].values, 0.01, 0.99) / np.clip(te["ask"].values, 0.01, 0.99)).astype(np.float32)
        t1 = time.time()
        preds, imp, _ = fit_binary(Xtr, tr["bust"].values.astype(int), w, btr, Xte, bte, gpu, device, args.smoke, seeds)
        part = te[["leg_key", "ticker", "side", "sport", "date", "game", "market_family", "protected", "ask", "ask_band", "hit", "bust",
                   "cause", "thr", "base", "game_code", "subj"]].copy()
        part["fold"] = fd["name"]; part["kind"] = fd["kind"]; part["fold_order"] = fd["order"]
        for k, v in preds.items():
            part["p_" + k + "_bust"] = np.asarray(v, float)
        part["p_market_bust"] = 1 - te["ask"].values
        # multiclass cause model (diagnostic labels; rows with known cause)
        trc = tr_real[tr_real["cause"].isin(CAUSES)]
        tec_mask = te["cause"].isin(CAUSES).values
        cm = None
        if len(trc) > 200 and trc["cause"].nunique() >= 2:
            yc = trc["cause"].map(cause_idx).values.astype(int)
            wc = np.where(trc["protected"].values == 1, 4.0, 1.0)
            prior = np.bincount(yc, weights=wc, minlength=len(CAUSES)).astype(float) + 1.0
            prior = np.log(prior / prior.sum())
            Xc = design(trc, levels)
            bc = np.tile(prior, (len(trc), 1)).astype(np.float32)
            bce = np.tile(prior, (len(te), 1)).astype(np.float32)
            try:
                cm = fit_multiclass(Xc, yc, wc, bc, Xte, bce, gpu, device, args.smoke, len(CAUSES))
            except Exception as e:
                log("multiclass failed", repr(e)); cm = None
        if cm is not None:
            for k, v in cm.items():
                for ci, cn in enumerate(CAUSES):
                    part[f"pc_{k}_{cn}"] = v[:, ci]
            part["p_ens_bust_from_cause"] = 1 - cm["ens"][:, 0]
        oos_parts.append(part)
        importances[fd["name"]] = imp
        fr = {"fold": fd["name"], "kind": fd["kind"], "test_start": fd["start"], "test_end": fd["end"],
              "train_aux_n": int(len(tr_aux)), "train_real_n": int(len(tr_real)), "train_protected_n": int((tr_real["protected"] == 1).sum()),
              "test_n": int(len(te)), "test_protected_n": int((te["protected"] == 1).sum()), "game_overlap": overlap,
              "train_max_date": str(tr["date"].max()), "secs": round(time.time() - t1, 1)}
        for sl_name, mask in [("main_all", te["sport"].isin(MAIN).values), ("main_protected", (te["sport"].isin(MAIN) & (te["protected"] == 1)).values),
                              ("ncaab_shadow", (te["sport"] == "NCAAB").values)]:
            if mask.sum() == 0:
                continue
            sub = part[mask]
            fr[sl_name] = {"n": int(len(sub)), "bust_rate": float(sub["bust"].mean())}
            for k in ["market", "xgb", "cat", "mlp", "ens"]:
                col = "p_market_bust" if k == "market" else f"p_{k}_bust"
                fr[sl_name][f"{k}_logloss"] = logloss(sub["bust"], sub[col]); fr[sl_name][f"{k}_auc"] = auc(sub["bust"], sub[col])
            if cm is not None and tec_mask.any():
                m2 = mask & tec_mask
                if m2.sum():
                    yk = te.loc[m2, "cause"].map(cause_idx).values.astype(int)
                    P = cm["ens"][m2]
                    fr[sl_name]["cause_n"] = int(m2.sum())
                    fr[sl_name]["cause_multiclass_logloss_ens"] = float(-np.mean(np.log(np.clip(P[np.arange(len(yk)), yk], 1e-6, 1))))
                    pr = np.bincount(trc["cause"].map(cause_idx).values.astype(int), minlength=len(CAUSES)).astype(float) + 1
                    pr /= pr.sum()
                    fr[sl_name]["cause_multiclass_logloss_prior"] = float(-np.mean(np.log(pr[yk])))
                    bust_m = yk != 0
                    if bust_m.sum():
                        Pc = P[bust_m][:, 1:]
                        pred_c = Pc.argmax(1) + 1
                        fr[sl_name]["cause_of_bust_accuracy"] = float((pred_c == yk[bust_m]).mean())
                        fr[sl_name]["cause_of_bust_n"] = int(bust_m.sum())
                        fr[sl_name]["cause_of_bust_pred_dist"] = {CAUSES[i]: int((pred_c == i).sum()) for i in range(1, len(CAUSES))}
                        fr[sl_name]["cause_of_bust_true_dist"] = {CAUSES[i]: int((yk[bust_m] == i).sum()) for i in range(1, len(CAUSES))}
        fold_reports.append(fr)
        log("fold", json.dumps(fr))
    oos = pd.concat(oos_parts, ignore_index=True)
    oos.to_parquet(os.path.join(args.out_dir, "stage2_oos_predictions.parquet"), index=False)

    # ---------------- alternatives for protected legs
    prot_all = legs[(legs["protected"] == 1) & legs["hit"].notna() & legs["ask"].notna()].copy()
    alts = find_alternatives(prot_all, pool)
    prot_all = prot_all.merge(alts, on="leg_key", how="left")
    alt_cov = {"protected_legs": int(len(prot_all)),
               "with_same_player_safer_line": int(prot_all["sp_ask"].notna().sum()) if "sp_ask" in prot_all else 0,
               "with_same_player_same_line_standard": int(prot_all["ss_ask"].notna().sum()) if "ss_ask" in prot_all else 0,
               "with_other_similar_price_same_game": int(prot_all["op_ask"].notna().sum()) if "op_ask" in prot_all else 0,
               "pool_size": int(len(pool)), "pool_graded": int(pool["graded"].sum())}
    for c in ["sp_ask", "ss_ask", "op_ask"]:
        if c not in prot_all:
            prot_all[c] = np.nan; prot_all[c.replace("ask", "hit")] = np.nan
    log("alt coverage", json.dumps(alt_cov))

    # ---------------- Stage 3
    prot_oos = oos[oos["protected"] == 1].drop_duplicates("leg_key").copy()
    prot_oos = prot_oos.merge(prot_all[["leg_key"] + [c for c in ["sp_key", "sp_ask", "sp_hit", "ss_key", "ss_ask", "ss_hit", "op_key", "op_ask", "op_hit"] if c in prot_all]],
                              on="leg_key", how="left")
    stage3 = strategy_eval(prot_oos)
    prot_oos.to_parquet(os.path.join(args.out_dir, "stage3_protected_legs_with_alternatives.parquet"), index=False)
    log("stage3 done", len(stage3), "candidates")

    # ---------------- Stage 3 gate
    cands = [r for r in stage3 if not (r["rule"] == "always" and r["strategy"] == "keep")]
    n_tests = max(1, len([r for r in cands if not r["slice"].endswith("shadow")]))
    gate_rows = []
    for r in cands:
        fw = r.get("forward", {"n": 0}); wf = r.get("wf", {"n": 0})
        # test improvement vs keep (delta), one-sided
        dt_f = fw.get("delta_t_min_cluster", float("nan")); dt_w = wf.get("delta_t_min_cluster", float("nan"))
        p_f = p_one_sided(dt_f, fw.get("delta_df")) if np.isfinite(dt_f) else float("nan")
        shadow = r["slice"].endswith("shadow")
        reasons = []
        if fw.get("played_n", 0) < GATE["forward_n_min"]: reasons.append("forward_n<50")
        if fw.get("wins", 0) < 3 or fw.get("losses", 0) < 3: reasons.append("forward_wins_or_losses<3")
        if not (np.isfinite(dt_w) and dt_w >= 2.0): reasons.append("wf_delta_cluster_t<2")
        if not (np.isfinite(dt_f) and dt_f >= 3.0): reasons.append("forward_delta_cluster_t<3")
        if not (fw.get("mean_pnl_per_contract", -1) > 0): reasons.append("forward_ev_after_fee<=0")
        if shadow: reasons.append("ncaab_shadow")
        gate_rows.append({"slice": r["slice"], "rule": r["rule"], "strategy": r["strategy"],
                          "forward_n_slice": fw.get("n_slice", 0), "forward_played_n": fw.get("played_n", 0),
                          "forward_actual_frac_flagged": fw.get("actual_frac_flagged"),
                          "forward_actual_frac_removed_or_replaced": fw.get("actual_frac_removed_or_replaced"),
                          "forward_wins": fw.get("wins", 0), "forward_losses": fw.get("losses", 0),
                          "forward_mean_pnl": fw.get("mean_pnl_per_contract"), "forward_keep_mean_pnl": fw.get("keep_mean_pnl"),
                          "forward_delta_vs_keep": fw.get("delta_vs_keep_mean"), "forward_delta_t": dt_f,
                          "wf_n_slice": wf.get("n_slice", 0), "wf_mean_pnl": wf.get("mean_pnl_per_contract"),
                          "wf_delta_vs_keep": wf.get("delta_vs_keep_mean"), "wf_delta_t": dt_w,
                          "wf_actual_frac_flagged": wf.get("actual_frac_flagged"),
                          "p_forward_delta": p_f, "shadow": shadow, "reasons": reasons})
    pv = [g["p_forward_delta"] if not g["shadow"] else np.nan for g in gate_rows]
    bonf = [min(1.0, p * n_tests) if np.isfinite(p) else np.nan for p in pv]
    qs = bh(pv)
    for g, b_, q_ in zip(gate_rows, bonf, qs):
        g["bonferroni_p"] = b_; g["bh_q"] = float(q_) if np.isfinite(q_) else None
        if not (np.isfinite(b_) and b_ < 0.05): g["reasons"].append("bonferroni>=0.05")
        if not (q_ is not None and np.isfinite(q_) and q_ < 0.05): g["reasons"].append("bh_q>=0.05")
        if not g["reasons"]:
            g["status"] = "PROMOTE"
        elif g["shadow"]:
            g["status"] = "SHADOW"
        elif (np.isfinite(g["forward_delta_vs_keep"] or np.nan) and (g["forward_delta_vs_keep"] or 0) > 0 and
              np.isfinite(g["forward_delta_t"]) and g["forward_delta_t"] >= 1.5):
            g["status"] = "SHADOW"
        else:
            g["status"] = "REJECT"
    gate_summary = {"n_tests_bonferroni": n_tests, "promote": sum(g["status"] == "PROMOTE" for g in gate_rows),
                    "shadow": sum(g["status"] == "SHADOW" for g in gate_rows), "reject": sum(g["status"] == "REJECT" for g in gate_rows)}
    log("gate", json.dumps(gate_summary))

    # ---------------- Stage 4 MC
    stage4 = run_mc(dd, raw, legs, prot_all, prot_oos, device, args, price_map)
    log("stage4 done", json.dumps({k: v for k, v in stage4.items() if k in ("tickets", "total_trials", "rhos")}))

    rep = {"version": VERSION, "smoke": bool(args.smoke), "gpu": gpu_name, "cuda_used": bool(gpu), "script_sha256": script_sha,
           "holdout_rule": "all inputs filtered and asserted date < 2026-12-27; forward window 2026-12-18..2026-12-26",
           "inputs": inputs, "date_ranges": date_ranges, "coverage": coverage,
           "features": feature_list, "excluded_leakage_columns_postgame_labels_only": LEAK_COLS,
           "model_weights": "aux book rows 1.0; real Kalshi rows 4.0; Protected real rows 16.0 (binary). Cause model: Protected x4.",
           "models": {"binary_bust": "XGBoost CUDA hist (market-logit base_margin), CatBoost GPU (baseline=market logit), PyTorch residual MLP seeds " + str(seeds),
                      "cause_multiclass": "XGBoost CUDA multi:softprob, CatBoost GPU MultiClass, PyTorch MLP; classes " + str(CAUSES),
                      "ensemble": "mean of xgb, cat, mlp"},
           "folds": folds, "stage1_diagnosis": stage1, "stage2_folds": fold_reports, "feature_importance": importances,
           "alternative_coverage": alt_cov, "alternative_rules": {
               "same_player_safer_line": "same base series/game/subject/side, standard (non-PROT) listing, YES: lower threshold, NO: higher threshold, ask >= protected ask - 0.02, graded",
               "other_similar_price": f"other nonprotected graded leg in same game, different subject, |ask - protected ask| <= {SIM_PRICE_BAND}",
               "standard_same_line": "same player/stat/threshold/side standard listing (switch protection off), graded",
               "existence": "alternatives must appear in exported real Kalshi legs/listings (ticket export, legs_all, combo legs, Dec 2 scout scan, injury-lag listings)"},
           "veto_thresholds": {"method": "within-slice quantile (1-frac) of ensemble bust scores from strictly earlier OOS folds, same slice", "fractions": DROP_FRACS},
           "stage3_strategies": [{k: v for k, v in r.items()} for r in stage3],
           "stage3_gate": {"gate": GATE, **gate_summary, "candidates": gate_rows},
           "stage4_parlay_mc": stage4,
           "runtime_secs": round(time.time() - T0, 1)}
    with open(os.path.join(args.out_dir, "batch08_protected_causes_report.json"), "w") as f:
        json.dump(rep, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    write_md(rep, os.path.join(args.out_dir, "batch08_protected_causes_report.md"))
    log("done", rep["runtime_secs"])
