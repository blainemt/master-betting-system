
# -----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch09/data")
    ap.add_argument("--out-dir", default="/root/batch09/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    ap.add_argument("--forward-start", default="2026-12-20")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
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
    else: log("WARNING: CUDA not available")
    smoke = args.smoke
    script_sha = sha256_file(os.path.abspath(__file__))
    manifest = input_manifest(args.data_dir)
    fwd_start = pd.Timestamp(args.forward_start)
    dd = args.data_dir

    tk, lg, excl, desc = load_kalshi(dd)
    fwd = load_forward(dd, desc)
    od = load_odds(dd)
    idx = OddsIndex(od)
    idx.overround = estimate_overrounds(od)
    code_map = build_college_code_map(lg)
    log("odds rows", len(od), "events", len(idx.events), "college codes mapped", len(code_map), "overrounds", {f"{a}|{b}": round(v, 4) for (a, b), v in idx.overround.items()})
    books = od.bookmaker.value_counts().to_dict()

    # Stage 0 matching
    lg = attach_sharp(lg, idx, code_map)
    fwd_legs = build_forward_legs(fwd, desc)
    if len(fwd_legs):
        fwd_legs = attach_sharp(fwd_legs, idx, code_map)
    cov = [coverage_table(lg, "combo_legs")]
    if len(fwd_legs):
        cov.append(coverage_table(fwd_legs, "fs_forward_ticker_legs"))
    cov = pd.concat(cov, ignore_index=True)
    cov.to_csv(os.path.join(args.out_dir, "batch09_match_coverage.csv"), index=False)
    log("coverage combo matched", int(lg.sharp_matched.sum()), "/", len(lg))

    # unique graded real-ask legs for stage A
    a = lg[lg.outcome.isin(["hit", "miss"]) & lg.ask.notna()].copy()
    a["hit"] = (a.outcome == "hit").astype(int)
    a["src"] = "combo"
    legsA = a.sort_values("event_date").drop_duplicates(["market_ticker", "side"], keep="first")
    if len(fwd_legs):
        fl = fwd_legs[~fwd_legs.set_index(["market_ticker", "side"]).index.isin(legsA.set_index(["market_ticker", "side"]).index)]
        legsA = pd.concat([legsA, fl], ignore_index=True)
    legsA = legsA[(legsA.ask > 0.01) & (legsA.ask < 0.995)].reset_index(drop=True)
    assert (legsA.event_date < CUTOFF).all()
    log("stageA legs", len(legsA), "matched", int(legsA.sharp_matched.sum()), legsA.groupby("sport").size().to_dict())

    leg_oos, foldsA = stage_a(legsA, device, gpu, smoke, 2 if smoke else 6)
    if len(leg_oos):
        leg_oos.to_parquet(os.path.join(args.out_dir, "batch09_stageA_leg_oos.parquet"), index=False)
    slicesA = stage_a_eval(leg_oos, fwd_start)
    bust = bust_filter_tests(leg_oos, fwd_start) if len(leg_oos) else []
    pev = positive_ev_selection(leg_oos, fwd_start) if len(leg_oos) else []

    # Stage B
    agg, u, legs_u = build_tickets(tk, lg)
    legs_u = sharp_leg_prob(legs_u, leg_oos)
    F = ticket_features(legs_u)
    J, foldsB, jfeats = stage_b(u, F, device, gpu, smoke, 2 if smoke else 5)
    if len(J):
        J.to_csv(os.path.join(args.out_dir, "batch09_stageB_ticket_joint_oos.csv"), index=False)
    scoresB = joint_scores(J, fwd_start)
    hl = agg[(agg.ask_cov == 1.0) & (agg.n_legs >= 2)]
    headline = {"tickets_full_real_ask": int(len(hl)), "wins": int(hl.all_hit.sum()),
                "realized_all_hit": float(hl.all_hit.mean()) if len(hl) else None,
                "model_universe_tickets": int(len(u)), "exclusions": excl}
    log("stageB", headline)

    # Stage C
    pool = build_pool(lg, fwd_legs, leg_oos)
    pool = attach_pool_sharp_and_model(pool, idx, code_map, leg_oos)
    target = 60000 if smoke else args.mc_trials
    R, rules, trials, _ = stage_c(pool, device, smoke, target, fwd_start)
    if len(R):
        R.to_csv(os.path.join(args.out_dir, "batch09_stageC_constructed_tickets.csv"), index=False)
    cands, n_tests = evaluate_rules(R, rules, fwd_start)
    status_counts = {s: sum(c["status"] == s for c in cands) for s in ["PROMOTE", "SHADOW", "REJECT"]}
    order = {"PROMOTE": 0, "SHADOW": 1, "REJECT": 2}
    top = sorted(cands, key=lambda c: (order[c["status"]], -(c["forward_roi"] if c["forward_roi"] is not None else -9)))[:40]

    bonus = nhl_breakout_audit(dd)
    for v in AUDIT.values():
        if v["max_date"]: assert pd.Timestamp(v["max_date"]) < CUTOFF

    notes = [
        "LightGBM not imported. GPU models: XGBoost device=cuda, CatBoost task_type=GPU (binary; predict_proba shape checked == (n,2)), PyTorch residual nets with market-logit offset/base_margin.",
        "Sportsbook source: pre-extracted pregame subset of data/odds_api_historical/event_odds (snapshot_ts <= commence_time; commence < 2026-12-27 00:00 PT). Books present: " + ", ".join(sorted(map(str, books))) + ". Pinnacle is NOT present in this dataset, so p_pinnacle_novig is null; 'sharp' subset = betonlineag/lowvig/circasports when quoted, otherwise the consensus median.",
        "Sportsbook coverage: alternate spreads/totals for NBA/NFL/NHL span 2024-2026; player props exist only for games from ~2026-12-15/16 onward; NCAAB close_alts covers Nov-Dec 2024 plus Dec 15-24 2026; no MLB odds at all. Unmatched legs keep sharp features missing (never imputed as odds); models use ask fallbacks plus a sharp_matched flag.",
        "Devig: multiplicative and power devig on two-way quotes (both sides at the same line). One-sided alternate ladders (Over-only) and anytime-TD are adjusted by the median two-way overround of the same sport/market family and flagged in 'devig'.",
        "Kalshi player 'k+' maps to sportsbook Over (k-0.5); spread 'wins by over n-0.5' maps to team handicap -(n-0.5); totals ticker number n maps to Over n-0.5; moneyline uses alternate spread -0.5 where quoted (not available for NHL). NO sides take the opposite book side.",
        "Player identity: Kalshi selection encodes team code + first initial + last name + jersey; matched to sportsbook player names on the same sport and US/Eastern game date; ambiguous matches are left unmatched.",
        "Pregame only: closing snapshots are ~5 minutes before commence; open snapshots (where present) give the open-to-close move feature.",
        "Stage A/B walk-forward is strictly chronological by event/slate date; Stage A test legs whose game appears in training are dropped; Stage B training tickets are purged unless their last leg date precedes the test block.",
        "Stage C: every MC trial is a simulation of a REAL constructed ticket (real Kalshi legs and asks); independent leg draws under three probability sets (OOS leg model, ask, sharp-adjusted). No dummy top-up. Pricing P=prod(leg asks), fee=0.07*P*(1-P), pnl=1/(P+fee)-1 if all hit else -1. Counterfactual tickets replayed on realized outcomes.",
        "Stage C clustered t clusters by slate date and by n_games; min of the two. Promotion uses the hardened gate; NCAAB never promotes.",
        f"Forward segment = date >= {fwd_start.date()} and < 2026-12-27.",
        "NCAAB is excluded from main Stage A evaluation and reported separately as shadow-only.",
    ]
    rep = {
        "version": VERSION, "generated": time.strftime("%Y-%m-%d %H:%M:%S"), "script_sha256": script_sha, "env": env, "args": vars(args),
        "inputs": manifest,
        "holdout": {"cutoff": str(CUTOFF.date()), "audit": AUDIT},
        "headline": headline,
        "stage0": {"coverage": cov.to_dict("records"),
                   "match_reasons": {str(k): int(v) for k, v in lg.match_reason.value_counts().items()},
                   "devig_methods": {str(k): int(v) for k, v in lg[lg.sharp_matched == 1].devig.value_counts().items()},
                   "books": {str(k): int(v) for k, v in books.items()},
                   "overrounds": {f"{a}|{b}": v for (a, b), v in idx.overround.items()},
                   "college_codes_mapped": len(code_map),
                   "books_note": "Books in extract: " + ", ".join(f"{k} ({v})" for k, v in sorted(books.items(), key=lambda x: -x[1])) + ". Pinnacle absent."},
        "stageA": {"legs": int(len(legsA)), "legs_matched": int(legsA.sharp_matched.sum()), "folds": foldsA, "slices": slicesA,
                   "bust_filters": bust, "positive_ev": pev, "features": sanitize(LEG_FEATS), "models": LEG_MODELS},
        "stageB": {"folds": foldsB, "scores": scoresB, "features": jfeats, "models": JOINT_MODELS},
        "stageC": {"mc_trials_total": int(trials), "mc_trials_target": int(target), "mc_topup_trials": 0, "n_rules": len(cands),
                   "n_constructed_tickets": int(len(R)), "status_counts": status_counts, "pool_rows": int(len(pool)),
                   "pool_matched": int(pool.sharp_matched.sum()), "candidates": cands, "top_rules": top, "n_tests": n_tests},
        "bonus_nhl_player_breakout": bonus,
        "gate": GATE, "notes": notes, "runtime_sec": round(time.time() - T0, 1),
    }
    jdump(rep, os.path.join(args.out_dir, "batch09_sharp_vs_kalshi_report.json"))
    write_md(rep, os.path.join(args.out_dir, "batch09_sharp_vs_kalshi_report.md"))
    with open(os.path.join(args.out_dir, "batch09.done"), "w") as f:
        f.write("ok\n")
    log("DONE status", status_counts, "headline", headline, "mc", trials)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback_str = __import__("traceback").format_exc()
        print(traceback_str, flush=True)
        sys.exit(1)
