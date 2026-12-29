
    # ---------------- Stage D: MC
    target = 20000 if args.smoke else int(args.mc_trials)
    mc = {}
    total_trials = 0
    gen = torch.Generator(device=device); gen.manual_seed(13)
    strat_sets = {}
    if len(SS):
        for nm, g in SS.groupby("strategy"):
            if len(g) >= 5:
                strat_sets[nm] = g
    per_set = int(math.ceil(target * 0.6 / max(len(strat_sets), 1)))
    for nm, g in strat_sets.items():
        pnl = contract_pnl(g.win, g.price)
        dfc = pd.DataFrame({"pnl": pnl, "k": g.event_key.values})
        agg = dfc.groupby("k").pnl.agg(["sum", "count"])
        sums = torch.tensor(agg["sum"].values, dtype=torch.float32, device=device)
        cnts = torch.tensor(agg["count"].values, dtype=torch.float32, device=device)
        G = len(agg)
        means = []
        done = 0
        while done < per_set:
            B = min(2000, per_set - done)
            idx = torch.randint(0, G, (B, G), generator=gen, device=device)
            m = sums[idx].sum(1) / cnts[idx].sum(1)
            means.append(m)
            done += B
        mm_ = torch.cat(means)
        total_trials += int(len(mm_))
        mc[nm] = {"type": "game_cluster_bootstrap_realized_pnl", "trials": int(len(mm_)), "clusters": int(G),
                  "mean": float(mm_.mean()), "p05": float(torch.quantile(mm_, 0.05)), "p95": float(torch.quantile(mm_, 0.95)),
                  "prob_positive": float((mm_ > 0).float().mean())}
    sim_trials_target = target - total_trials
    sim_res = {}
    model_rows = S_all[S_all.p_ens.notna() & S_all.kind.isin(["moneyline", "spread", "total", "team_total"])].reset_index(drop=True)
    if len(model_rows) and sim_trials_target > 0:
        ev_keys = model_rows.event_key.unique()
        n_sims = int(max(1, sim_trials_target // max(len(ev_keys), 1)))
        n_sims = min(n_sims, 200000)
        hits_sim = np.full(len(model_rows), np.nan); sims_done = 0
        for ek in ev_keys:
            sport, event = ek.split(":", 1)
            pr = preds.get((sport, event)); hk = home_of.get((sport, event))
            if pr is None or hk is None: continue
            mu_h, mu_a = pr["ens"]; st = pr["stats"]["ens"]
            mean = torch.tensor([mu_h, mu_a], dtype=torch.float32, device=device)
            cov = torch.tensor([[st["sd_home"] ** 2, st["cov"]], [st["cov"], st["sd_away"] ** 2]], dtype=torch.float32, device=device) + torch.eye(2, device=device) * 1e-6
            L = torch.linalg.cholesky(cov)
            z = torch.randn((n_sims, 2), generator=gen, device=device)
            sims = torch.round(mean + z @ L.T)
            hs, as_ = sims[:, 0], sims[:, 1]
            idx = np.where(model_rows.event_key.values == ek)[0]
            for i in idx:
                r = model_rows.iloc[i]
                m = team_meta[r.ticker]
                if m["kind"] == "total":
                    y = (hs + as_) >= m["thr"]
                else:
                    team_home = (m["sel_team"] == hk[0])
                    ts, os_ = (hs, as_) if team_home else (as_, hs)
                    if m["kind"] == "moneyline": y = ts > os_
                    elif m["kind"] == "spread": y = (ts - os_) >= m["thr"]
                    else: y = ts >= m["thr"]
                if r.side == "no": y = ~y
                hits_sim[i] = float(y.float().mean())
            sims_done += n_sims
        total_trials += int(sims_done)
        model_rows["p_sim"] = hits_sim
        mr_ok = model_rows[model_rows.p_sim.notna()]
        if len(mr_ok):
            sim_res = {"type": "correlated_bivariate_normal_score_simulation_real_settled_legs", "events": int(len(ev_keys)), "sims_per_event": int(n_sims),
                       "trials": int(sims_done), "legs": int(len(mr_ok)),
                       "mean_sim_p": float(mr_ok.p_sim.mean()), "realized_hit": float(mr_ok.win.mean()),
                       "mean_kalshi_ask": float(mr_ok.ask.mean()),
                       "logloss_sim": logloss(mr_ok.win, mr_ok.p_sim), "logloss_kalshi_ask": logloss(mr_ok.win, mr_ok.ask)}
            e_sim = mr_ok.p_sim - mr_ok.ask - fee_of(mr_ok.ask)
            sel = mr_ok[e_sim >= 0.03]
            if len(sel):
                pnl = contract_pnl(sel.win, sel.ask)
                sim_res["sim_edge_ge3c_informational"] = {"n": int(len(sel)), "pnl_per_contract": float(np.mean(pnl)), "hit": float(sel.win.mean())}
    log("MC trials", total_trials)

    coverage = {
        "snapshot_team_events_by_sport": {k: int(v) for k, v in ev.groupby("sport").size().items()},
        "score_match": score_stats, "settled_team_tickers": len(settle),
        "settle_source_counts": {k: int(v) for k, v in pd.Series(list(settle_src.values())).value_counts().items()},
        "score_vs_graded": agree, "graded_conflicts": int(n_conflict),
        "decision_rows": int(len(D)), "decision_median_minutes_to_tip": float(D.minutes_to_tip.median()),
        "candidate_markets": int(len(C)), "candidates_with_model": int(C.p_ens.notna().sum()), "candidates_with_book_open": int(C.p_book.notna().sum()),
        "candidates_settled": int(C.yes_won.notna().sum()), "team_total_recorded_rows": int(len(TT)),
        "side_level_settled": int(len(S_all)), "book_snapshot_kinds": {str(k): int(v) for k, v in C.book_kind.value_counts(dropna=False).items()},
        "history_games": {k: int(v) for k, v in H.groupby("sport").size().items()},
        "history_date_ranges": {sp: [str(g.date.min().date()), str(g.date.max().date())] for sp, g in H.groupby("sport")},
        "graded_prop_side_rows_decision": int(len(PR)),
        "nfl_note": "No NFL/NCAAF historical score table in safe exports; NFL/NCAAF/NCAAB evaluated via settlement + consistency only (no score model).",
    }
    notes = [
        "Decision snapshot per event: snapshot with minutes_to_tip closest to 60 (prefer 15..360 min pregame).",
        "Sportsbook combination uses book ladders only when the book snapshot precedes the Kalshi decision snapshot; closing book snapshots are ~5 min pre-tip (after decision) and are not used.",
        "Model probabilities from bivariate normal joint scores with continuity correction; residual sd/cov from in-sample residuals inflated by sqrt(n/(n-p)).",
        "Constructed parlays priced at product of leg asks: APPROXIMATION (no combo quote exists). Real combos with team legs use actual combo price 1/multiplier.",
        "Executable arbitrage requires buying every leg at its recorded ask with fee 0.07*P*(1-P) per leg; midpoint monotonicity violations are reported as inconsistent-but-not-executable.",
        "NCAAB shadow-only. Forward window: game date >= 2026-12-18 and < 2026-12-27. Walk-forward strictly chronological; training games strictly earlier than test block start.",
        "MC: game-cluster bootstrap of realized PnL per strategy plus correlated bivariate-normal score simulation on real settled legs; no dummy trials.",
        "Home/away for NBA/NHL from box scores; when a snapshot event has no box match, ticker order away-then-home is assumed (verified on finals).",
    ]
    rep = {"version": VERSION, "generated_local": time.strftime("%Y-%m-%d %H:%M:%S"), "script_sha256": script_sha, "env": env, "args": vars(args),
           "inputs": manifest, "holdout": {"cutoff": str(CUTOFF.date()), "audit": AUDIT}, "coverage": coverage,
           "stageA": {"folds": fold_logs, "features": FEATS, "accuracy": acc_rows},
           "stageB": {"consistency": cons, "examples": cons_examples, "portfolios": port_rows[:60], "team_totals": tt_check},
           "stageC": {"n_predeclared": n_declared, "strategies": cands, "shadow_ncaab": shadow_ncaab,
                      "predeclared": {"singles": [s[0] for s in SINGLE_STRATS], "parlays": [s[0] for s in PARLAY_STRATS]}},
           "stageD": {"bootstrap": mc, "simulation": sim_res, "mc_trials_total": int(total_trials), "mc_trials_target": int(target), "dummy_trials": 0},
           "status_counts": status_counts, "gate": GATE, "notes": notes, "runtime_sec": round(time.time() - T0, 1)}
    jdump(rep, os.path.join(args.out_dir, "batch13_game_markets_report.json"))
    write_md(rep, os.path.join(args.out_dir, "batch13_game_markets_report.md"))
    try:
        C.to_parquet(os.path.join(args.out_dir, "batch13_decision_markets.parquet"), index=False)
    except Exception as e:
        log("parquet write failed", e)
    with open(os.path.join(args.out_dir, "batch13.done"), "w") as f:
        f.write("ok\n")
    log("DONE status", status_counts, "mc", total_trials)

def fmt(x, nd=4):
    if x is None: return "-"
    try:
        if not np.isfinite(x): return "-"
        return f"{x:.{nd}f}"
    except Exception:
        return str(x)

def write_md(rep, path):
    L = []
    L.append(f"# Runpod GPU Batch 13 ({rep['version']}): team-level Kalshi markets, joint score models, cross-market consistency\n")
    L.append(f"Generated {rep['generated_local']} PT. Script SHA-256 {rep['script_sha256']}. Device: {rep['env'].get('device_used')} ({rep['env'].get('gpu_name')}). Runtime {rep['runtime_sec']}s.\n")
    L.append("Research / paper only. Core 6 sports; NCAAB shadow-only. All dates < 2026-12-27.\n")
    L.append("## Holdout audit\n")
    for k, v in rep["holdout"]["audit"].items():
        L.append(f"- {k}: rows {v['rows_before_filter']} -> {v['rows_after_filter']}, dates {v['min_date']} .. {v['max_date']}")
    L.append("\n## Coverage\n")
    for k, v in rep["coverage"].items():
        L.append(f"- {k}: {json.dumps(v, default=_jd)}")
    L.append("\n## Stage A: joint team-score models (walk-forward)\n")
    L.append(f"Features: {', '.join(rep['stageA']['features'])}\n")
    for f in rep["stageA"]["folds"]:
        L.append(f"- {f['sport']} fold {f['fold']} test {f['test_start']}..{f['test_end']}: train games {f['train_games']} (max {f['train_max_date']}), test events {f['test_events']}, RMSE {json.dumps(f['score_rmse'], default=_jd)}")
    L.append("\n| sport | kind | part | n | events | LL Kalshi ask | LL ens | LL xgb | LL cat | LL torch | n book | LL book open | LL Kalshi (book subset) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["stageA"]["accuracy"]:
        L.append(f"| {r['sport']} | {r['kind']} | {r['part']} | {r['n']} | {r['events']} | {fmt(r['logloss_kalshi_ask'])} | {fmt(r.get('logloss_ens'))} | {fmt(r.get('logloss_xgb'))} | {fmt(r.get('logloss_cat'))} | {fmt(r.get('logloss_torch'))} | {r['n_book']} | {fmt(r.get('logloss_book_open'))} | {fmt(r.get('logloss_kalshi_ask_on_book_subset'))} |")
    L.append("\n## Stage B: cross-market consistency\n")
    c = rep["stageB"]["consistency"]
    for k in ["snapshots_scanned", "event_snapshots_scanned", "yes_no", "winners", "spread_ladder", "total_ladder", "ml_vs_spread", "team_total_vs_related", "by_sport", "executable_portfolios_distinct", "executable_portfolios_raw", "executable_settlement", "executable_by_type"]:
        L.append(f"- {k}: {json.dumps(c.get(k), default=_jd)}")
    L.append("\nExecutable examples:")
    for e in rep["stageB"]["examples"]["executable"][:15]:
        L.append(f"- {json.dumps(e, default=_jd)}")
    L.append("\nInconsistent but not executable examples:")
    for e in rep["stageB"]["examples"]["inconsistent_not_executable"][:15]:
        L.append(f"- {json.dumps(e, default=_jd)}")
    L.append("\n## Stage C: predeclared paper strategies\n")
    L.append(f"Predeclared strategies: {rep['stageC']['n_predeclared']}. Status counts: {json.dumps(rep['status_counts'])}\n")
    L.append("| strategy | n | hit | mean price | pnl/contract | WF n | WF t | fwd n | fwd W/L | fwd pnl | fwd t | bonf p | BH q | basis | status | failures |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in rep["stageC"]["strategies"]:
        L.append(f"| {s['strategy']} | {s['n']} | {fmt(s.get('hit'),3)} | {fmt(s.get('mean_price'),3)} | {fmt(s.get('pnl_per_contract'))} | {s.get('wf_n')} | {fmt(s.get('wf_clustered_t'),2)} | {s.get('forward_n')} | {s.get('forward_wins')}/{s.get('forward_losses')} | {fmt(s.get('forward_pnl'))} | {fmt(s.get('forward_clustered_t'),2)} | {fmt(s.get('bonferroni_p'),3)} | {fmt(s.get('bh_q'),3)} | {s.get('price_basis')} | {s.get('status')} | {','.join(s.get('gate_failures', []))} |")
    L.append(f"\nNCAAB shadow: {json.dumps(rep['stageC']['shadow_ncaab'])}\n")
    L.append("## Stage D: Monte Carlo\n")
    d = rep["stageD"]
    L.append(f"Total trials {d['mc_trials_total']} (target {d['mc_trials_target']}), dummy trials {d['dummy_trials']}.\n")
    for k, v in d["bootstrap"].items():
        L.append(f"- {k}: {json.dumps(v, default=_jd)}")
    L.append(f"- simulation: {json.dumps(d['simulation'], default=_jd)}")
    L.append("\n## Notes\n")
    for n in rep["notes"]:
        L.append(f"- {n}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        print(__import__("traceback").format_exc(), flush=True)
        sys.exit(1)
