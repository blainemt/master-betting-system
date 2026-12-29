
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch10/data")
    ap.add_argument("--out-dir", default="/root/batch10/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    import torch
    gpu = (not args.cpu) and torch.cuda.is_available()
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log(f"{VERSION} start smoke={args.smoke} gpu={gpu} device={gpu_name} torch={torch.__version__}")
    assert "lightgbm" not in sys.modules
    dd = args.data_dir
    inputs = {}
    for rel in ["freebuff_runs/fs_nba_base.parquet", "freebuff_runs/fs_nhl_dataset.parquet", "freebuff_runs/fs_parlay_legs.parquet",
                "freebuff_runs/fs_parlay_forward_legs.parquet", "box/nba_box_player_games.parquet", "box/nhl_box_player_games.parquet",
                "loss_autopsy/legs_all.jsonl", "claude_handoff/real_ticket_legs_export.csv", "claude_handoff/real_tickets_export.csv",
                "combo/kalshi_combo_legs.parquet"]:
        p = os.path.join(dd, rel)
        if os.path.exists(p):
            inputs[rel] = file_meta(p)
    script_sha = sha256(os.path.abspath(__file__))
    log("script sha256", script_sha)

    panels = load_panels(dd)
    for k in panels:
        t1 = time.time()
        panels[k] = add_history_features(panels[k])
        log("features", k, len(panels[k]), "rows", round(time.time() - t1, 1), "s")
    raw, legs, pm, names = load_real(dd)
    legs = map_legs_to_players(legs, panels)
    date_ranges = {f"panel_{k}": {"min": str(v["date"].min()), "max": str(v["date"].max()), "rows": int(len(v)),
                                  "by_src": {s: int(n) for s, n in v["src"].value_counts().items()}} for k, v in panels.items()}
    for s, g in raw.groupby("src"):
        date_ranges[s] = {"min": str(g["date"].min()), "max": str(g["date"].max()), "rows": int(len(g))}
    for k, v in date_ranges.items():
        assert v["max"] < CUTOFF, f"holdout violation {k}"
    log("date ranges", json.dumps(date_ranges))

    # attach box outcome info for mapped legs (labels only)
    box_lut = {}
    for sport in ["NBA", "NHL"]:
        p = panels[sport]
        for r in p.itertuples(index=False):
            box_lut[(sport, r.date, str(r.pid))] = r
    def lab(r):
        if r.pid is None or r.sport not in ("NBA", "NHL"):
            return pd.Series({"box_found": 0})
        b = box_lut.get((r.sport, r.date, str(r.pid)))
        if b is None:
            return pd.Series({"box_found": 0})
        d = {"box_found": 1, "box_played": float(b.played), "box_minutes": float(b.minutes) if pd.notna(b.minutes) else np.nan,
             "box_margin": float(b.margin) if pd.notna(b.margin) else np.nan, "box_game_id": b.game_id,
             "box_min_mean10": float(b.min_mean10) if pd.notna(b.min_mean10) else np.nan}
        st = r.stat
        if st == "pra":
            vals = [getattr(b, s, np.nan) for s in ["pts", "reb", "ast"]]
            d["box_stat"] = float(np.sum(vals)) if all(pd.notna(v) for v in vals) else np.nan
        else:
            v = getattr(b, st, np.nan) if st is not None else np.nan
            d["box_stat"] = float(v) if pd.notna(v) else np.nan
        return pd.Series(d)
    legs = pd.concat([legs, legs.apply(lab, axis=1)], axis=1)
    legs["box_found"] = legs["box_found"].fillna(0).astype(int)

    def cause_of(r):
        if r.hit != 0:
            return None
        if r.box_found != 1:
            return "unknown_no_box"
        if r.box_played == 0:
            return "dnp"
        if np.isfinite(r.box_minutes) and np.isfinite(r.box_min_mean10) and r.box_min_mean10 > 0 and r.box_minutes < 0.75 * r.box_min_mean10:
            return "reduced_minutes"
        thr_b = 20.0 if r.sport == "NBA" else 4.0
        if np.isfinite(r.box_margin) and abs(r.box_margin) >= thr_b:
            return "blowout"
        return "normal_shortfall"
    legs["cause"] = legs.apply(cause_of, axis=1)
    prop = legs[legs["stat"].notna()]
    coverage = {
        "dedup_legs": int(len(legs)), "prop_legs": int(len(prop)),
        "protected_legs_graded": int((legs["protected"] == 1).sum()),
        "protected_prop_legs": int(((legs["protected"] == 1) & legs["stat"].notna()).sum()),
        "protected_mapped_to_player": int(((legs["protected"] == 1) & legs["pid"].notna()).sum()),
        "protected_with_box": int(((legs["protected"] == 1) & (legs["box_found"] == 1)).sum()),
        "protected_busts": int(((legs["protected"] == 1) & (legs["hit"] == 0)).sum()),
        "protected_bust_causes": {k: int(v) for k, v in legs[(legs["protected"] == 1) & (legs["hit"] == 0)]["cause"].value_counts().items()},
        "nonprotected_prop_bust_causes": {k: int(v) for k, v in legs[(legs["protected"] == 0) & legs["stat"].notna() & (legs["hit"] == 0)]["cause"].value_counts().items()},
        "map_methods": {k: int(v) for k, v in legs["map_method"].value_counts().items()},
        "note_batch08": "Batch 08 had postgame explanations for 9 of 131 Protected busts (122 unknown).",
    }
    pb = coverage["protected_bust_causes"]
    coverage["protected_busts_with_explanation"] = int(sum(v for k, v in pb.items() if not k.startswith("unknown")))
    log("coverage", json.dumps(coverage))

    # ---------------- walk-forward folds on real Kalshi prop legs
    target = legs[legs["stat"].notna() & legs["pid"].notna() & legs["sport"].isin(["NBA", "NHL"])].copy()
    real_dates = sorted(target["date"].unique())
    pre_dates = [d for d in real_dates if d < FORWARD_START]
    nblocks = 2 if args.smoke else 4
    blocks = [list(b) for b in np.array_split(np.array(pre_dates), nblocks)] if pre_dates else []
    folds = [{"name": f"wf{i+1}", "start": b[0], "end": b[-1], "kind": "wf"} for i, b in enumerate(blocks) if len(b)]
    folds.append({"name": "forward", "start": FORWARD_START, "end": "2026-12-26", "kind": "forward"})
    for i, f in enumerate(folds):
        f["order"] = i
    log("folds", json.dumps(folds))
    total_trials_target = 300000 if args.smoke else max(args.mc_trials, 5000000)
    n_games_total = target.groupby(["sport", "date", "game_code"]).ngroups
    trials_per_game = int(math.ceil(total_trials_target / max(1, n_games_total)))
    trials_per_game = max(trials_per_game, 2000 if args.smoke else 5000)
    log("games", n_games_total, "trials_per_game", trials_per_game)

    scored_parts = []; fold_reports = []; model_info = {}
    trials_done = 0
    for fd in folds:
        te_legs = target[(target["date"] >= fd["start"]) & (target["date"] <= fd["end"])].copy()
        if len(te_legs) == 0:
            continue
        fr = {"fold": fd["name"], "kind": fd["kind"], "test_start": fd["start"], "test_end": fd["end"], "test_legs": int(len(te_legs)),
              "sports": {}}
        fold_sims = {}
        lookup = {}
        for sport in ["NBA", "NHL"]:
            tl = te_legs[te_legs["sport"] == sport]
            if len(tl) == 0:
                continue
            panel = panels[sport]
            train = panel[(panel["date"] < fd["start"]) & (panel["prior_games"] >= 3)]
            if args.smoke and len(train) > 40000:
                train = train.sample(40000, random_state=0)
            # target player-games: all panel rows on test dates for games containing target legs, so teammate competition is represented
            test_dates = set(tl["date"])
            tgt_players = panel[panel["date"].isin(test_dates)].copy()
            keys = set(zip(tl["date"], tl["pid"].astype(str)))
            games_needed = set()
            for r in tgt_players.itertuples(index=False):
                if (r.date, str(r.pid)) in keys:
                    games_needed.add(r.game_id)
            tgt_players = tgt_players[tgt_players["game_id"].isin(games_needed)].drop_duplicates(["game_id", "pid"])
            te_games = set(tgt_players["game_id"])
            train = train[~train["game_id"].isin(te_games)]
            assert len(train) == 0 or train["date"].max() < fd["start"]
            t1 = time.time()
            preds, disp = fit_hierarchy(train, tgt_players, sport, gpu, device, args.smoke)
            for c in preds.columns:
                tgt_players[c] = preds[c].values
            sims = simulate_games(tgt_players, None, sport, disp, trials_per_game, device, seed=fd["order"] * 100 + (1 if sport == "NBA" else 2))
            trials_done += trials_per_game * len(games_needed)
            for r in tgt_players.itertuples(index=False):
                fold_sims[(r.game_id, str(r.pid))] = sims.get((r.game_id, str(r.pid)))
            for r in tgt_players.itertuples(index=False):
                lookup[(r.date, str(r.pid))] = (r.game_id, str(r.pid))
            fr["sports"][sport] = {"train_rows": int(len(train)), "train_max_date": str(train["date"].max()) if len(train) else None,
                                   "target_player_games": int(len(tgt_players)), "games_simulated": int(len(games_needed)),
                                   "dispersion_var_over_mean": disp, "secs": round(time.time() - t1, 1),
                                   "game_overlap_train_test": int(len(set(train["game_id"]) & te_games))}
            # availability / minutes accuracy on test player-games (labels)
            tp = tgt_players
            fr["sports"][sport]["play_rate_actual"] = float(tp["played"].mean())
            fr["sports"][sport]["play_rate_pred"] = float(tp["p_play"].mean())
            fr["sports"][sport]["play_brier"] = brier(tp["played"], tp["p_play"])
            played_tp = tp[tp["played"] == 1]
            if len(played_tp):
                fr["sports"][sport]["minutes_mae_median_pred"] = float(np.mean(np.abs(played_tp["minutes"] - played_tp["min_q50"])))
                fr["sports"][sport]["minutes_mae_prior10"] = float(np.mean(np.abs(played_tp["minutes"] - played_tp["min_mean10"]))) if played_tp["min_mean10"].notna().any() else None
                inside = ((played_tp["minutes"] >= played_tp["min_q10"]) & (played_tp["minutes"] <= played_tp["min_q90"])).mean()
                fr["sports"][sport]["minutes_80pct_interval_coverage"] = float(inside)
        # score legs
        recs = []
        for r in te_legs.itertuples(index=False):
            key = lookup.get((r.date, str(r.pid)))
            s = fold_sims.get(key) if key is not None else None
            rec = {"leg_key": r.leg_key, "p_sim": np.nan, "p_sim_played": np.nan, "sim_play_prob": np.nan}
            if s is not None and r.stat in s and np.isfinite(r.thr):
                yes = s[r.stat] >= r.thr
                hitv = yes if r.side == "yes" else ~yes
                played = s["played"]
                rec["p_sim"] = float(hitv.mean())
                rec["p_sim_played"] = float(hitv[played].mean()) if played.any() else np.nan
                rec["sim_play_prob"] = float(played.mean())
            recs.append(rec)
        sc = pd.concat([te_legs.reset_index(drop=True), pd.DataFrame(recs).drop(columns=["leg_key"])], axis=1)
        sc["fold"] = fd["name"]; sc["kind"] = fd["kind"]; sc["fold_order"] = fd["order"]
        scored_parts.append(sc)
        ev = sc[sc["hit"].notna() & sc["ask"].notna() & sc["p_sim_played"].notna()]
        for sl, m in [("all_mapped_props", np.ones(len(ev), bool)), ("protected", (ev["protected"] == 1).values),
                      ("nonprotected", (ev["protected"] == 0).values)]:
            sub = ev[m]
            if len(sub) == 0:
                continue
            fr[sl] = {"n": int(len(sub)), "hit": float(sub["hit"].mean()), "mean_ask": float(sub["ask"].mean()),
                      "sim_logloss": logloss(sub["hit"], sub["p_sim_played"]), "market_logloss": logloss(sub["hit"], sub["ask"]),
                      "sim_brier": brier(sub["hit"], sub["p_sim_played"]), "market_brier": brier(sub["hit"], sub["ask"]),
                      "sim_auc": auc(sub["hit"], sub["p_sim_played"]), "market_auc": auc(sub["hit"], sub["ask"]),
                      "sim_mean_p": float(sub["p_sim_played"].mean())}
        fr["mapped_scored_legs"] = int(sc["p_sim_played"].notna().sum())
        fold_reports.append(fr)
        log("fold", json.dumps(fr, default=str)[:3000])
    scored = pd.concat(scored_parts, ignore_index=True)
    scored.to_parquet(os.path.join(args.out_dir, "scored_prop_legs.parquet"), index=False)
    log("simulation trials done", trials_done)

    # ---------------- single-leg paper strategies
    s = scored[scored["hit"].notna() & scored["ask"].notna() & (scored["ask"] > 0) & (scored["ask"] < 1) & scored["p_sim_played"].notna()].copy()
    s["fee"] = kalshi_fee(s["ask"])
    s["model_edge_after_fee"] = s["p_sim_played"] - s["ask"] - s["fee"]
    s["pnl"] = s["hit"] - s["ask"] - s["fee"]
    strat_rows = []
    def summ(df, pnl_col="pnl"):
        if len(df) == 0:
            return {"n": 0}
        x = df[pnl_col].values.astype(float)
        tm, dfree = min_cluster_t(x, df["game"].values, df["date"].values)
        return {"n": int(len(df)), "wins": int((x > 0).sum()), "losses": int((x < 0).sum()), "mean_pnl": float(x.mean()),
                "hit": float(df["hit"].mean()) if "hit" in df else None, "t_min_cluster": tm, "df": dfree}
    single_results = {}
    for name, cfg in SINGLE_STRATEGIES.items():
        if cfg["slice"] == "protected":
            base = s[s["protected"] == 1]
        elif cfg["slice"] == "nonprotected_props":
            base = s[s["protected"] == 0]
        else:
            base = s
        base = base[base["sport"].isin(MAIN)]
        if name == "S3_prot_skip_model_neg_edge":
            sel = base.copy()
            sel["pnl_s"] = np.where(sel["model_edge_after_fee"] < 0, 0.0, sel["pnl"])
            col = "pnl_s"
        elif "3c" in cfg["rule"]:
            sel = base[base["model_edge_after_fee"] > 0.03]; col = "pnl"
        else:
            sel = base[base["model_edge_after_fee"] > 0.0]; col = "pnl"
        rec = {"strategy": name, **cfg}
        for kind in ["wf", "forward"]:
            k_sel = sel[sel["kind"] == kind]; k_base = base[base["kind"] == kind]
            r = summ(k_sel, col)
            r["baseline_all_n"] = int(len(k_base)); r["baseline_all_mean_pnl"] = float(k_base["pnl"].mean()) if len(k_base) else None
            r["frac_of_slice_selected"] = float(len(k_sel) / len(k_base)) if len(k_base) else None
            if name == "S3_prot_skip_model_neg_edge":
                r["frac_skipped"] = float((k_sel["model_edge_after_fee"] < 0).mean()) if len(k_sel) else None
            rec[kind] = r
        single_results[name] = rec
    log("single strategies done")

    # ---------------- parlays and combos
    parlay = run_parlays_and_combos(dd, raw, legs, scored, pm, device, gpu, args, trials_per_game)
    log("parlays done", json.dumps({k: v for k, v in parlay.items() if k in ("tickets_evaluated", "sim_trials_parlay")}))

    # ---------------- gate
    cands = []
    for name, rec in single_results.items():
        cands.append(("single", name, rec.get("wf", {}), rec.get("forward", {})))
    for name, rec in parlay.get("strategy_results", {}).items():
        cands.append(("parlay", name, rec.get("wf", {}), rec.get("forward", {})))
    n_tests = len(cands)
    gate_rows = []
    for typ, name, wf, fw in cands:
        reasons = []
        if fw.get("n", 0) < 50: reasons.append("forward_n<50")
        if fw.get("wins", 0) < 3 or fw.get("losses", 0) < 3: reasons.append("forward_wins_or_losses<3")
        if not (np.isfinite(wf.get("t_min_cluster", np.nan)) and wf.get("t_min_cluster", 0) >= 2.0): reasons.append("wf_cluster_t<2")
        tf = fw.get("t_min_cluster", np.nan)
        if not (np.isfinite(tf) and tf >= 3.0): reasons.append("forward_cluster_t<3")
        if not ((fw.get("mean_pnl") or -1) > 0): reasons.append("ev_after_fee<=0")
        p = p_one_sided(tf, fw.get("df")) if np.isfinite(tf) else np.nan
        gate_rows.append({"type": typ, "strategy": name, "wf": wf, "forward": fw, "p_forward": p, "reasons": reasons})
    bonf = [min(1.0, g["p_forward"] * n_tests) if np.isfinite(g["p_forward"]) else np.nan for g in gate_rows]
    qs = bh([g["p_forward"] for g in gate_rows])
    for g, b_, q_ in zip(gate_rows, bonf, qs):
        g["bonferroni_p"] = b_; g["bh_q"] = float(q_) if np.isfinite(q_) else None
        if not (np.isfinite(b_) and b_ < 0.05): g["reasons"].append("bonferroni>=0.05")
        if not (np.isfinite(q_) and q_ < 0.05): g["reasons"].append("bh_q>=0.05")
        g["status"] = "PROMOTE" if not g["reasons"] else ("SHADOW" if (np.isfinite(g["forward"].get("t_min_cluster", np.nan)) and g["forward"].get("t_min_cluster", 0) >= 1.5 and (g["forward"].get("mean_pnl") or 0) > 0) else "REJECT")
    gate_summary = {"n_tests_bonferroni": n_tests, "promote": sum(g["status"] == "PROMOTE" for g in gate_rows),
                    "shadow": sum(g["status"] == "SHADOW" for g in gate_rows), "reject": sum(g["status"] == "REJECT" for g in gate_rows)}

    rep = {"version": VERSION, "smoke": bool(args.smoke), "gpu": gpu_name, "cuda_used": bool(gpu), "script_sha256": script_sha,
           "holdout_rule": "all inputs filtered and asserted date < 2026-12-27; forward window 2026-12-18..2026-12-26",
           "inputs": inputs, "date_ranges": date_ranges, "coverage": coverage,
           "features": FEATS, "feature_note": "all features computed from strictly earlier dates of the same player/team; teammate absences not used (no reliable pregame source for the Protected window)",
           "models": {"availability": "XGBoost CUDA binary + PyTorch MLP", "minutes": "PyTorch quantile MLP (taus " + str(TAUS) + ") + XGBoost/CatBoost GPU mean",
                      "production": "XGBoost CUDA Poisson rate with log-minutes offset; negative-binomial dispersion if var/mean > 1.05",
                      "shared_factors": SIM},
           "folds": folds, "trials_per_game": trials_per_game, "simulation_trials_total": int(trials_done + parlay.get("sim_trials_parlay", 0)),
           "fold_reports": fold_reports, "single_leg_strategies": single_results, "parlay_and_combo": parlay,
           "predeclared_strategies": {"single": SINGLE_STRATEGIES, "parlay": PARLAY_STRATEGIES},
           "gate": {"gate": GATE, **gate_summary, "candidates": gate_rows},
           "runtime_secs": round(time.time() - T0, 1)}
    with open(os.path.join(args.out_dir, "batch10_player_simulation_report.json"), "w") as f:
        json.dump(rep, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    write_md(rep, os.path.join(args.out_dir, "batch10_player_simulation_report.md"))
    log("done", rep["runtime_secs"])
