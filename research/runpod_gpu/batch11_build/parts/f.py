
# ----------------------------------------------------------------------------- reporting
def fmt(x, nd=4):
    if x is None: return "-"
    try:
        if not np.isfinite(x): return "-"
    except Exception:
        return str(x)
    return f"{x:.{nd}f}"

def write_md(rep, path):
    L = [f"# Batch 11 ({rep['version']}): Execution Timing, Adverse Selection & Execution Prices", "",
         f"Generated {rep['generated']} PT. Script SHA-256 `{rep['script_sha256']}`. Research/paper only. Smoke={rep['args']['smoke']}.",
         f"Runtime {rep['runtime_sec']} s. GPU: {rep['env'].get('gpu_name')} device={rep['env'].get('device_used')}.", "",
         "## Holdout audit (all inputs < 2026-12-27)", "", "| input | rows before | rows after | min date | max date |", "|---|---|---|---|---|"]
    for k, v in rep["holdout"]["audit"].items():
        L.append(f"| {k} | {v['rows_before_filter']} | {v['rows_after_filter']} | {v['min_date']} | {v['max_date']} |")
    L += ["", "## Coverage", "", "```", json.dumps(rep["coverage"], indent=1, default=_jd), "```", ""]
    L += ["## Stage 1: outcomes by timing and price movement", ""]
    for key in ["by_lead_time", "protected_by_lead_time", "by_entry_type", "by_price_movement"]:
        L += [f"### {key}", "", "| group | n | hit | mean ask | EV/contract after fee | ROI on cost | protected share |", "|---|---|---|---|---|---|---|"]
        for r in rep["stage1"][key]:
            L.append(f"| {r['group']} | {r['n']} | {fmt(r.get('hit'))} | {fmt(r.get('mean_ask'))} | {fmt(r.get('ev_after_fee_per_contract'))} | {fmt(r.get('roi_on_cost'))} | {fmt(r.get('protected_share'))} |")
        L.append("")
    L += ["Protected 80-95c: " + json.dumps(rep["stage1"]["protected_80_95"], default=_jd), "", "High-prob 80-95c: " + json.dumps(rep["stage1"]["high_prob_80_95"], default=_jd), ""]
    L += ["## Stage 2: GPU walk-forward models", "", "Bust model: " + json.dumps(rep["stage2"]["bust"], default=_jd), "",
          "Adverse-move model: " + json.dumps(rep["stage2"]["adverse"], default=_jd), "", "Features: " + ", ".join(rep["stage2"]["features"]), ""]
    L += ["## Stage 3: predeclared execution strategies (legs)", "",
          "| strategy | n | hit | mean price | PnL/contract | ROI on cost | fwd n | fwd W/L | fwd PnL | fwd t | real price | status |", "|" + "---|" * 12]
    for c in rep["stage3"]["strategies"]:
        L.append(f"| {c['strategy']} | {c['n']} | {fmt(c['hit'])} | {fmt(c['mean_price'])} | {fmt(c['pnl_per_contract'])} | {fmt(c['roi_on_cost'])} | {c['forward_n']} | {c['forward_wins']}/{c['forward_losses']} | {fmt(c['forward_pnl'])} | {fmt(c['forward_clustered_t'],2)} | {c['real_price']} | {c['status']} |")
    L += ["", "## Stage 4: real combos, price paid vs prod(leg asks); shortening/splitting", "",
          "```", json.dumps(rep["stage4"]["price_comparison"], indent=1, default=_jd), "```", "",
          "| mode | k | scope | tickets | wins | realized | mean price approx | ROI after fee | t | fwd n | fwd ROI |", "|" + "---|" * 11]
    for r in rep["stage4"]["shorten_split"]:
        L.append(f"| {r['mode']} | {r['k']} | {r['scope']} | {r['tickets']} | {r['wins']} | {fmt(r['realized_hit'])} | {fmt(r['mean_price_approx'])} | {fmt(r['roi_after_fee'])} | {fmt(r['clustered_t'],2)} | {r['forward_n']} | {fmt(r['forward_roi'])} |")
    L += ["", "## Stage 5: CUDA Monte Carlo bootstrap on real tickets", "",
          f"Total MC trials: {rep['stage5']['mc_trials_total']} (target {rep['stage5']['mc_trials_target']}); dummy trials: 0.", "",
          "```", json.dumps(rep["stage5"]["bootstrap"], indent=1, default=_jd), "```", "",
          "Gate: " + json.dumps(rep["gate"]), "", f"Status counts: {json.dumps(rep['status_counts'])}", "", "## Notes", ""]
    for n in rep["notes"]:
        L.append(f"- {n}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

# -----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch11/data")
    ap.add_argument("--out-dir", default="/root/batch11/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    smoke = args.smoke
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = "cuda" if gpu else "cpu"
    env = {"torch": torch.__version__, "cuda_available": torch.cuda.is_available(), "device_used": device,
           "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}
    for mod in ["xgboost", "catboost", "numpy", "pandas", "scipy", "sklearn", "pyarrow"]:
        try: env[mod] = __import__(mod).__version__
        except Exception as e: env[mod] = f"missing: {e}"
    log("env", json.dumps(env))
    assert "lightgbm" not in sys.modules
    if gpu: torch.zeros(8, device=device)
    dd = args.data_dir
    script_sha = sha256_file(os.path.abspath(__file__))
    manifest = input_manifest(dd)

    lg, excl = load_legs(dd)
    snaps = load_snapshots(dd)
    tkx = load_tickets_export(dd)
    lg = attach_paths(lg, snaps)
    b08p = os.path.join(dd, "batch08_stage2_oos_predictions.parquet")
    if os.path.exists(b08p):
        b8 = pd.read_parquet(b08p, columns=["ticker", "side", "p_ens_bust"]).drop_duplicates(["ticker", "side"])
        b8["side"] = b8.side.astype(str).str.lower()
        lg = lg.merge(b8.rename(columns={"ticker": "market_ticker", "p_ens_bust": "b08_bust"}), on=["market_ticker", "side"], how="left")
    else:
        lg["b08_bust"] = np.nan
    graded = lg[lg.outcome.isin(["hit", "miss"]) & lg.ask.notna()].copy()
    graded["hit"] = (graded.outcome == "hit").astype(int)
    graded = graded[(graded.ask > 0.01) & (graded.ask < 0.995)]
    legs = graded.sort_values("event_date").drop_duplicates(["market_ticker", "side"], keep="first").reset_index(drop=True)
    assert (legs.event_date < CUTOFF).all()
    coverage = {"exclusions": excl, "graded_leg_rows": int(len(graded)), "unique_legs": int(len(legs)),
                "unique_legs_by_sport": {str(k): int(v) for k, v in legs.sport.value_counts().items()},
                "legs_with_snapshot_market": int(legs.snap_found.sum()),
                "legs_with_entry_snapshot": int(legs.entry_snap_ask.notna().sum()),
                "legs_with_later_snapshot": int((legs.later_n > 0).sum()),
                "protected_legs": int(legs.prot.sum()), "protected_legs_with_base_proxy_snapshot": int(((legs.prot == 1) & (legs.snap_found == 1)).sum()),
                "legs_with_recorded_no_ask_at_entry": int(legs.no_entry_ask.notna().sum()),
                "legs_with_lead_time": int(legs.lead_h_use.notna().sum()), "legs_in_game_entry": int((legs.in_game == 1).sum()),
                "snapshot_rows": int(len(snaps)), "snapshot_tickers": int(snaps.ticker.nunique()),
                "snapshot_range": [str(snaps.snap_ts.min()), str(snaps.snap_ts.max())]}
    log("coverage", json.dumps(coverage, default=_jd))

    s1 = stage1(legs)

    # Stage 2
    nb = 2 if smoke else 6
    bust_oos, bust_folds = walk_forward_models(legs, "hit", "ask", device, gpu, smoke, nb, "p_hit")
    bust_scores = {}
    if len(bust_oos):
        for scope, d in [("main_ex_ncaab", bust_oos[bust_oos.sport != "NCAAB"]), ("protected", bust_oos[(bust_oos.sport != "NCAAB") & (bust_oos.prot == 1)]),
                         ("forward", bust_oos[(bust_oos.sport != "NCAAB") & (bust_oos.event_date >= FWD_START)]), ("ncaab_shadow_only", bust_oos[bust_oos.sport == "NCAAB"])]:
            if len(d):
                bust_scores[scope] = {"n": int(len(d)), "hit": float(d.hit.mean()), "brier_ask": brier(d.hit, d.ask),
                                      **{f"brier_{m}": brier(d.hit, d[f"p_hit_{m}"]) for m in ["xgb", "cat", "torch", "ens"]},
                                      "logloss_ask": logloss(d.hit, d.ask), "logloss_ens": logloss(d.hit, d.p_hit_ens)}
    adv = legs[legs.move_entry_to_close.notna() & (legs.later_n > 0)].copy()
    adv["adverse"] = (adv.move_entry_to_close < -0.01).astype(int)
    adv_scores = {"legs_with_post_entry_path": int(len(adv))}
    adv_folds = []
    if len(adv) >= 400:
        adv_oos, adv_folds = walk_forward_models(adv, "adverse", None, device, gpu, smoke, 2 if smoke else 4, "p_adv")
        if len(adv_oos):
            adv_scores.update({"oos_n": int(len(adv_oos)), "adverse_rate": float(adv_oos.adverse.mean()),
                               **{f"brier_{m}": brier(adv_oos.adverse, adv_oos[f"p_adv_{m}"]) for m in ["xgb", "cat", "torch", "ens"]},
                               "brier_baserate": brier(adv_oos.adverse, np.full(len(adv_oos), adv_oos.adverse.mean()))})
            # does predicted adverse movement identify busts?
            adv_scores["bust_rate_top_quartile_pred_adverse"] = float(1 - adv_oos[adv_oos.p_adv_ens >= adv_oos.p_adv_ens.quantile(0.75)].hit.mean())
            adv_scores["bust_rate_all"] = float(1 - adv_oos.hit.mean())
    log("stage2 done")

    # Stage 3
    S = strategy_rows(legs)
    strat, n_s = eval_strategy_table(S)
    strat = apply_gate(strat, n_s)
    log("stage3 strategies", {c["strategy"]: (c["n"], round(c["pnl_per_contract"], 4), c["status"]) for c in strat})

    # Stage 4
    C, g = build_combo_table(lg, tkx, None)
    pc = combo_price_comparison(C)
    rng = np.random.default_rng(5)
    R = shorten_split(g, C, rng, smoke)
    short = summarize_short(R)
    log("stage4 combos", len(C), "counterfactual small tickets", len(R))

    # Stage 5 MC
    pnl_sets = {}
    Cd = C[(C.ask_cov == 1.0) & C.price_paid.notna() & (C.ticket_result != "cashed_out")]
    if len(Cd):
        fee_paid = Cd.fee_paid_per_contract.fillna(pd.Series(fee_of(Cd.price_paid), index=Cd.index))
        pnl_sets["real_combos_at_paid_price"] = ((Cd.all_hit / (Cd.price_paid + fee_paid)) - 1.0).values
        pnl_sets["real_combos_at_prod_leg_asks"] = ((Cd.all_hit / (Cd.prod_ask + fee_of(Cd.prod_ask))) - 1.0).values
    for nm in S.strategy.unique() if len(S) else []:
        gg = S[S.strategy == nm]
        pnl_sets["legs|" + nm] = (contract_pnl(gg.win, gg.price) / (gg.price + fee_of(gg.price))).values
    if len(R):
        for (mode, k), gg in R.groupby(["mode", "k"]):
            pnl_sets[f"counterfactual|{mode}|k{k}"] = gg.pnl.values
    target = 100000 if smoke else args.mc_trials
    boot, trials = mc_bootstrap(pnl_sets, device, target)
    log("stage5 mc trials", trials)

    for v in AUDIT.values():
        if v["max_date"]: assert pd.Timestamp(v["max_date"]) < CUTOFF
    status_counts = {s: sum(c["status"] == s for c in strat) for s in ["PROMOTE", "SHADOW", "REJECT"]}
    notes = [
        "LightGBM not imported. GPU models: XGBoost device=cuda, CatBoost task_type=GPU (binary, proba shape checked), PyTorch residual nets.",
        "Kalshi pregame snapshots: recorded bid/ask for both sides, pregame only, snapshots Dec 3-26 2026; Protected series tickers are not snapshotted, so Protected legs use the underlying base-series market (PROT removed) as a price-path PROXY (snap_proxy=1).",
        "Limit orders: filled only if a later recorded pregame ask for that side is <= the limit; fill assumed at the limit; unfilled orders are no-trade. Queue position/size not recorded, so fills are an upper bound on fill probability only in the sense that displayed ask <= limit is required.",
        "Buy NO on Protected legs uses the recorded NO ask of the base-series market at/before placement (proxy); legs without a recorded NO ask use a hypothetical 1-(ask-1c) and are labelled hypothetical and not promotable.",
        "Combo price paid = 1 / fill_price_or_mult from real_tickets_export; fees paid per contract = fees_usd / (stake * mult). Cashed-out tickets excluded from realized comparisons.",
        "Shortening/splitting counterfactual tickets are priced at prod(leg asks) because no combo quotes exist for tickets that were never requested; labelled APPROXIMATION.",
        "Stage 5 MC: nonparametric bootstrap resamples of realized PnL of REAL tickets/legs (each trial = one real ticket draw); no dummy trials.",
        "NCAAB shadow-only: excluded from main strategy evaluation. Forward window: event date >= 2026-12-18 and < 2026-12-27.",
        "Walk-forward is strictly chronological by event date; test legs whose game appears in training are dropped.",
    ]
    rep = {"version": VERSION, "generated": time.strftime("%Y-%m-%d %H:%M:%S"), "script_sha256": script_sha, "env": env, "args": vars(args),
           "inputs": manifest, "holdout": {"cutoff": str(CUTOFF.date()), "audit": AUDIT}, "coverage": coverage,
           "stage1": s1,
           "stage2": {"bust": {"folds": bust_folds, "scores": bust_scores}, "adverse": {"folds": adv_folds, "scores": adv_scores},
                      "features": sanitize(FEATS)},
           "stage3": {"strategies": strat, "predeclared": {"limit_offsets": LIMIT_OFFSETS, "no_protected_min_ask": NO_PROT_MIN_ASK}},
           "stage4": {"price_comparison": pc, "shorten_split": short, "combos": int(len(C))},
           "stage5": {"bootstrap": boot, "mc_trials_total": int(trials), "mc_trials_target": int(target), "dummy_trials": 0},
           "status_counts": status_counts, "gate": GATE, "notes": notes, "runtime_sec": round(time.time() - T0, 1)}
    jdump(rep, os.path.join(args.out_dir, "batch11_execution_timing_report.json"))
    write_md(rep, os.path.join(args.out_dir, "batch11_execution_timing_report.md"))
    with open(os.path.join(args.out_dir, "batch11.done"), "w") as f:
        f.write("ok\n")
    log("DONE status", status_counts, "mc", trials)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        print(__import__("traceback").format_exc(), flush=True)
        sys.exit(1)
