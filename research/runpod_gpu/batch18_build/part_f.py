
def write_md(rep, path):
    L = []
    L.append(f"# Batch 18 — Teammate usage spillover, schedule/fatigue asymmetry & orthogonal signal stack ({rep['version']})")
    L.append("")
    L.append(f"Generated {rep['generated_pt']} PT. GPU: {rep['gpu']}. Smoke: {rep['smoke']}. Runtime {fmt(rep['runtime_s'],1)} s.")
    L.append(f"Script SHA-256: {rep['script_sha256']}")
    L.append(f"Date range: {rep['date_range']}. Cutoff OK (all < 2026-12-27): {rep['cutoff_ok']}. Forward start: {rep['forward_start']}.")
    L.append("")
    L.append(f"**Result: {rep['n_promoted']} promoted, {rep['n_paper']} paper leads, {rep['n_reject']} rejected** across {len(rep['strategies'])} predeclared strategies.")
    L.append("")
    L.append("## Universe & coverage")
    for k, v in rep["universe"].items():
        L.append(f"- {k}: {json.dumps(v, default=str)}")
    L.append("")
    L.append("## Injury / spillover coverage (pregame reports vs prior-game absence proxies)")
    for k, v in rep["coverage"].items():
        L.append(f"- {k}: {json.dumps(v, default=str)}")
    L.append("")
    L.append("## Stage A — spillover & fatigue mispricing audit (real asks, fee 0.07*P*(1-P))")
    L.append("| slice | side | n | games | hit | mean ask | hit - ask | EV after fee | t_min |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in rep["stage_a"]:
        L.append(f"| {r['slice']} | {r['side']} | {r['n']} | {r.get('n_games','')} | {fmt(r.get('hit_rate'))} | {fmt(r.get('mean_ask'))} | {fmt(r.get('hit_minus_ask'))} | {fmt(r.get('ev_after_fee'))} | {fmt(r.get('t_min_cluster'),2)} |")
    L.append("")
    B = rep["stage_b"]
    L.append(f"## Stage B — walk-forward OOS accuracy vs Kalshi ask ({B.get('oos_contracts')} OOS contracts)")
    L.append("Ablation table (ensemble of XGBoost CUDA base_margin, CatBoost GPU baseline, zero-init residual MLP). dll = log-loss(model) - log-loss(ask); negative = better than ask.")
    segs = ["overall", "NBA_props", "NHL_props", "team_markets", "mid_range_25_75c"]
    L.append("| ablation | " + " | ".join(f"{s} LL" for s in segs) + " | overall Brier | overall dll t |")
    L.append("|---|" + "---|" * (len(segs) + 2))
    for r in B.get("ablation_table", []):
        L.append(f"| {r['ablation']} | " + " | ".join(fmt(r.get(f"{s}_logloss")) for s in segs) + f" | {fmt(r.get('overall_brier'))} | {fmt(r.get('overall_dll_t'),2)} |")
    L.append("")
    L.append("Per-model overall OOS log-loss:")
    o = B.get("overall", {})
    for ab in ["market+fatigue", "market+spillover", "market+ladder", "market+sportsbook", "full_stack"]:
        L.append(f"- {ab}: " + ", ".join(f"{m} {fmt(o.get(f'logloss_{ab}_{m}'))}" for m in ["xgb", "cat", "nn", "ensemble"]))
    L.append("")
    L.append("Other segments (ensemble log-loss):")
    for s, r in B.get("segments", {}).items():
        L.append(f"- {s}: n={r.get('n')} ask LL {fmt(r.get('logloss_ask'))}, full_stack {fmt(r.get('logloss_full_stack_ensemble'))}, fatigue {fmt(r.get('logloss_market+fatigue_ensemble'))}, spillover {fmt(r.get('logloss_market+spillover_ensemble'))}, ladder {fmt(r.get('logloss_market+ladder_ensemble'))}, sportsbook {fmt(r.get('logloss_market+sportsbook_ensemble'))}")
    L.append("")
    L.append("## Stage C — strategies (real Kalshi asks + fee 0.07*P*(1-P))")
    L.append("| strategy | status | pricing | n all | EV all | n WF | EV WF | t WF | n fwd | W/L fwd | EV fwd | t fwd | Bonf p | BH q |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["strategies"]:
        s = r["summary"]; a = s.get("all", {}); w = s.get("wf", {}); f = s.get("forward", {})
        L.append(f"| {r['name']} | {r['status']} | {r['pricing']} | {a.get('n',0)} | {fmt(a.get('ev_per_contract'))} | {w.get('n',0)} | {fmt(w.get('ev_per_contract'))} | {fmt(w.get('t_min_cluster'),2)} | {f.get('n',0)} | {f.get('wins',0)}/{f.get('losses',0)} | {fmt(f.get('ev_per_contract'))} | {fmt(f.get('t_min_cluster'),2)} | {fmt(r.get('bonferroni_p'))} | {fmt(r.get('bh_q'))} |")
    L.append("")
    mc = rep["monte_carlo"]
    L.append(f"## Monte Carlo: {mc.get('trials_completed')} GPU trials completed (requested {mc.get('requested_trials')}) on {mc.get('device')}")
    for r in mc.get("strategies", []):
        L.append(f"- {r['name']}: n={r['n_bets']} boot mean {fmt(r['boot_mean'])} p05 {fmt(r['boot_p05'])} p95 {fmt(r['boot_p95'])} P(EV>0) {fmt(r['boot_prob_ev_positive'],3)} dd p95 {fmt(r['perm_drawdown_p95'],3)}")
    L.append("")
    L.append("## Notes")
    for n in rep["notes"]:
        L.append(f"- {n}")
    open(path, "w").write("\n".join(L) + "\n")

def build_dataset(dd, schema=False):
    cov = {}
    D, info = load_all_snapshots(dd)
    log("decision contracts", len(D), D.kind.value_counts().to_dict(), D.sport.value_counts().to_dict())
    boxes = load_boxes(dd)
    boxidx = BoxIndex(boxes)
    scores = load_scores(dd)
    scores = load_nfl_scores(dd, scores)
    graded = load_graded(dd)
    D = grade_all(D, dd, boxes, boxidx, scores, graded)
    log("graded", int(D.yes_hit.isin([0, 1]).sum()), D.grade_src.value_counts(dropna=False).to_dict())
    D = add_features(D, dd, boxes, cov)
    log("features added")
    D = add_ladder(D)
    log("ladder done", int(D.p_ladder_loo.notna().sum()))
    D = add_sportsbook(D, dd, boxes, cov)
    log("sportsbook done", int(D.p_book_yes.notna().sum()))
    D = prep_features(D)
    assert (D.date < CUTOFF).all(), "holdout violation"
    return D, info, cov

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch18/data")
    ap.add_argument("--out-dir", default="/root/batch18/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--schema-check", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    ap.add_argument("--forward-start", default="2026-12-20")
    args = ap.parse_args()
    dd = args.data_dir
    os.makedirs(args.out_dir, exist_ok=True)
    inputs = {}
    for f in sorted(os.listdir(dd)):
        p = os.path.join(dd, f)
        if os.path.isfile(p):
            inputs[f] = {"bytes": os.path.getsize(p), "sha256": sha256(p)}
    D, info, cov = build_dataset(dd)
    universe = dict(info)
    universe.update({
        "decision_contracts": int(len(D)),
        "by_sport": D.sport.value_counts().to_dict(),
        "by_kind": D.kind.value_counts().to_dict(),
        "graded_contracts": int(D.graded.sum()),
        "graded_by_sport": D[D.graded].sport.value_counts().to_dict(),
        "graded_by_kind": D[D.graded].kind.value_counts().to_dict(),
        "grade_sources": {str(k): int(v) for k, v in D.grade_src.value_counts(dropna=False).items()},
        "void_contracts": int(D.void.fillna(False).astype(bool).sum()),
        "date_min": str(D.date.min()), "date_max": str(D.date.max()),
        "ladder_loo_available": int(D.p_ladder_loo.notna().sum()),
        "protected_contracts": int(D.protected.sum()),
    })
    log("universe", json.dumps(universe, default=str)[:1200])
    log("coverage", json.dumps(cov, default=str)[:1500])
    if args.schema_check:
        print(json.dumps(jsafe({"universe": universe, "coverage": cov}), indent=1, default=str))
        cols = ["ticker", "sport", "kind", "date", "yes_ask", "no_ask", "yes_hit", "subj_team", "opp_team", "is_b2b", "opp_is_b2b", "rest_diff_days",
                "top2_absent_last1", "top2_out_pregame", "inj_report_available", "p_ladder_loo", "p_book_yes"]
        print(D[[c for c in cols if c in D]].sample(min(12, len(D)), random_state=1).to_string())
        print("SCHEMA_OK", "dates", D.date.min(), D.date.max())
        return
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log("device", device, gpu_name, "smoke" if args.smoke else "full")
    A = stage_a(D)
    log("stage A slices", len(A))
    GO, folds = walk_forward(D, device, gpu, smoke=args.smoke)
    log("walk-forward done", len(folds))
    B = stage_b_metrics(GO)
    results, thr = evaluate(GO, args.forward_start)
    trials = 300000 if args.smoke else max(args.mc_trials, 5000000)
    mc = mc_stage(results, device, trials)
    log("MC trials", mc.get("trials_completed"))
    statuses = [r["status"] for r in results]
    rep = {
        "version": VERSION, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "generated_pt": pd.Timestamp.now(tz="America/Los_Angeles").strftime("%Y-%m-%d %H:%M"),
        "script_sha256": sha256(os.path.abspath(__file__)), "gpu": gpu_name, "smoke": bool(args.smoke),
        "date_range": f"{D.date.min()} .. {D.date.max()}", "cutoff_ok": bool((D.date < CUTOFF).all()),
        "forward_start": args.forward_start, "inputs": inputs, "universe": universe, "coverage": cov,
        "features": {"base": BASE_FEATS, "groups": GROUPS, "ablations": ABLATIONS}, "thresholds": thr,
        "stage_a": A, "folds": folds, "stage_b": B,
        "strategies": [{k: v for k, v in r.items() if k != "_rows"} for r in results],
        "monte_carlo": mc,
        "gate": {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0, "forward_clustered_t_min": 3.0,
                 "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fee": True, "real_tradable_asks_only": True, "ncaab_never_promote": True},
        "n_promoted": statuses.count("PROMOTE"), "n_paper": sum(1 for s in statuses if s.startswith("PAPER")), "n_reject": statuses.count("REJECT"),
        "notes": [
            "Prices are recorded pregame Kalshi snapshot yes/no bids and asks only; no fabricated quotes and no fs_parlay_legs prices.",
            "Decision snapshot = latest pregame snapshot with >= 30 minutes to tip, else latest available pregame snapshot.",
            "Pregame injury reports: ESPN NBA injury snapshots with internal timestamps strictly earlier than the decision snapshot timestamp (and therefore before tip); latest snapshot must be <= 36h old. Statuses: Out/Suspension = OUT, Day-To-Day = questionable-like. No NHL pregame injury files were available, so NHL spillover uses only the prior-game absence proxy.",
            "Prior-game absence proxy: a regular teammate (>=2 appearances in the team's prior games) who did not play in the team's previous game; only games with date strictly < game_date are used. Current-game DNP/minutes are never used to define teammate absence.",
            "Usage shares come from the team's last 15 games strictly before game_date (minutes per team game + scoring/shots).",
            "Schedule features use team game logs with dates strictly < game_date; home/away and venue are known pregame.",
            "Sportsbook features use only sportsbook snapshots with timestamp <= the Kalshi decision snapshot timestamp (as-of). Spread/total book probabilities are normal approximations around the consensus main line; prop probabilities use the matching line or nearest line within 2.5.",
            "Ladder skew = leave-one-rung-out survival fit on the same player's other rungs at their decision quotes (>= 3 rungs).",
            "Walk-forward expanding date blocks; model strategies evaluated only on out-of-sample folds.",
            "CB35 combo is APPROXIMATE (product of leg asks); real Kalshi combo prices carry a markup.",
            "Monte Carlo = GPU date-cluster bootstrap and date-order drawdown permutations of real settled bets.",
            "No LightGBM. Research/paper only; no bets placed.",
        ],
        "runtime_s": time.time() - T0,
    }
    suffix = "_smoke" if args.smoke else ""
    jp = os.path.join(args.out_dir, f"batch18_spillover_fatigue_report{suffix}.json")
    mp = os.path.join(args.out_dir, f"batch18_spillover_fatigue_report{suffix}.md")
    json.dump(jsafe(rep), open(jp, "w"), indent=1, default=str)
    write_md(jsafe(rep), mp)
    cols = ["ticker", "sport", "kind", "series", "date", "game", "yes_ask", "yes_bid", "no_ask", "mid", "yes_hit", "fold", "is_b2b", "opp_is_b2b",
            "rest_diff_days", "top2_absent_last1", "top2_out_pregame", "inj_out_usage", "absent_last1_usage", "p_ladder_loo", "p_book_yes"] + \
           [c for c in GO.columns if c.startswith("p_") and c.endswith("_ensemble")]
    GO[[c for c in dict.fromkeys(cols) if c in GO.columns]].to_csv(os.path.join(args.out_dir, f"batch18_contracts_oos{suffix}.csv.gz"), index=False, compression="gzip")
    open(os.path.join(args.out_dir, f"batch18{suffix}.log"), "w").write("\n".join(LOG))
    log("wrote", jp, mp)
    print("PROMOTED", rep["n_promoted"], "PAPER", rep["n_paper"], "REJECT", rep["n_reject"])

if __name__ == "__main__":
    main()
