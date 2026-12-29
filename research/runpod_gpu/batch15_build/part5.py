
# ----------------------------------------------------------------------------- main
def schema_check(dd):
    need = ["kalshi_pregame_snapshots.parquet", "kalshi_combo_legs.parquet", "legs_all.jsonl", "real_ticket_legs_export.csv",
            "nba_games.parquet", "nhl_games.parquet", "nba_box_player_games.parquet", "nhl_box_player_games.parquet",
            "sharp_event_odds.parquet", "book_game_snapshots_dec.parquet"]
    out = {}
    for fn in need:
        p = os.path.join(dd, fn)
        assert os.path.exists(p), f"missing {fn}"
        out[fn] = os.path.getsize(p)
    import pyarrow.parquet as pq
    sch = pq.ParquetFile(os.path.join(dd, "kalshi_pregame_snapshots.parquet")).schema_arrow.names
    for c in ["snapshot_id", "ticker", "game_start_utc", "minutes_to_tip", "pregame", "side", "bid", "ask"]:
        assert c in sch, c
    sch2 = pq.ParquetFile(os.path.join(dd, "book_game_snapshots_dec.parquet")).schema_arrow.names
    for c in ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team", "bookmaker", "market", "outcome", "point", "price"]:
        assert c in sch2, c
    print(json.dumps({"schema_check": "ok", "files": out}))

def fmt(x, nd=4):
    if x is None: return "-"
    if isinstance(x, (float, np.floating)):
        return "-" if not np.isfinite(x) else f"{x:.{nd}f}"
    return str(x)

def write_md(rep, path):
    L = []
    A = L.append
    A(f"# Runpod GPU Batch 15 ({rep['version']}): Cross-Venue Sportsbook-to-Kalshi Steam/Lag & Passive Maker Limit-Order Execution with GPU Adverse-Selection Filtering")
    A("")
    A(f"Generated {rep['generated_utc']} UTC. Script SHA-256 `{rep['script_sha256']}`. Research / paper only. Runtime {rep['runtime_s']:.1f}s. Device: {rep['env'].get('gpu_name')} ({rep['env'].get('device_used')}). Smoke: {rep['smoke']}.")
    A("")
    au = rep["audit"]
    A("## Holdout, inputs, coverage")
    sn = au["snapshots"]
    A(f"- Kalshi snapshots: {sn['paired_quotes']} paired yes/no quotes, {sn['tickers']} tickers, ticker dates {sn['ticker_date_min']} to {sn['ticker_date_max']} (cutoff 2026-12-27, asserted). Dropped on/after cutoff: {sn['rows_dropped_on_or_after_cutoff_or_unparsed']}. Protected tickers in snapshots: {sn['protected_tickers_in_snapshots']}.")
    cv = au["coverage"]
    A(f"- Settled snapshot tickers with >= 2 pregame snapshots: {cv['settled_with_ge2_snaps']} of {cv['snapshot_tickers']} (settled total {cv['snapshot_tickers_settled']}). Settlement sources: {json.dumps(cv['settle_src_counts'])}.")
    A(f"- Settled by sport|kind: {json.dumps(cv['settled_by_sport_kind'])}")
    A(f"- Score/box settlement vs graded legs: {json.dumps(au['settlement_vs_graded'])}; event score match: {json.dumps(au['event_scores'])}; prop box settlement: {json.dumps(au['prop_box_settlement'])}.")
    bc = rep["book_coverage"]
    A(f"- Sportsbook as-of coverage: rows with contract-level book prob {bc['rows_with_book_contract_p']}, tickers {bc['tickers_with_book_contract_p']}, sources {json.dumps(bc['book_src_rows'])}, rows with a prior book observation {bc['rows_with_prev_book_obs']}. Lookahead violations: {bc['lookahead_violations']} (asserted 0). Match reasons (tickers): {json.dumps(bc['reasons'])}.")
    A(f"- Sportsbook game snapshots: {json.dumps(au['book_game_snapshots'])}; event odds: {json.dumps(au['book_event_odds'])}.")
    A("")
    A("## Stage A: sportsbook-minus-Kalshi gap and sportsbook movement vs subsequent Kalshi move and settlement")
    sa = rep["stage_a"]
    A(f"Decision rows with book prob and a later snapshot: {sa['decision_rows_with_book']} ({sa['tickers']} tickers). By sport|kind: {json.dumps(sa['by_sport_kind'])}.")
    A("")
    A("| slice | n | corr gap~next move | corr gap~close move | share next move toward book (gap>=2c) | Brier Kalshi mid | Brier book | Brier blend | logloss book - mid | min clustered t |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for k, v in sa.items():
        if not isinstance(v, dict) or "label" not in v: continue
        A(f"| {v['label']} | {v['n']} | {fmt(v.get('corr_gap_vs_next_move'))} | {fmt(v.get('corr_gap_vs_close_move'))} | {fmt(v.get('share_next_move_toward_book_when_gap_ge_2c'))} | {fmt(v.get('brier_kalshi_mid'))} | {fmt(v.get('brier_book'))} | {fmt(v.get('brier_blend_50_50'))} | {fmt(v.get('logloss_book_minus_kalshi_mid'))} | {fmt(v.get('logloss_diff_min_cluster_t'), 2)} |")
    A("")
    gb = sa.get("MAIN", {}).get("gap_buckets", {})
    if gb:
        A("MAIN gap buckets (gap = book no-vig - Kalshi mid):")
        A("")
        A("| gap bucket | n | yes rate | mean mid | mean book | mean next move | mean close move |")
        A("|---|---|---|---|---|---|---|")
        for k, v in gb.items():
            A(f"| {k} | {fmt(v['n'],0)} | {fmt(v['yes_rate'])} | {fmt(v['mid'])} | {fmt(v['book'])} | {fmt(v['next_move'])} | {fmt(v['close_move'])} |")
        A("")
    A("Steam-triggered taker (first decision per ticker x side, recorded ask + taker fee 0.07*P*(1-P)):")
    A("")
    for k, v in rep["steam_taker_summary"].items():
        A(f"- {k}: {json.dumps(v)}")
    A("")
    A("## Stage B: passive maker fills and adverse selection (MAIN sports; all decision snapshots with later paths)")
    A(f"Orders simulated: {rep['orders_summary']}")
    A("")
    A("| slice | fill def | orders | fill rate | filled | win filled | win unfilled | mean limit filled | limit - win filled (adverse) | EV filled maker fee | EV filled taker fee | taker EV same decisions |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for k, v in rep["stage_b"].items():
        for fd in ["fill_touch", "fill_through"]:
            if fd not in v: continue
            r = v[fd]
            A(f"| {k} | {fd} | {v['orders']} | {fmt(r['fill_rate'])} | {r['n_filled']} | {fmt(r['win_rate_filled'])} | {fmt(r['win_rate_unfilled'])} | {fmt(r['mean_limit_filled'])} | {fmt(r.get('adverse_selection_limit_minus_winrate_filled'))} | {fmt(r.get('ev_filled_maker_fee'))} | {fmt(r.get('ev_filled_taker_fee'))} | {fmt(r.get('taker_ev_same_decisions_taker_fee'))} |")
    A("")
    A("## Stage C: GPU walk-forward adverse-selection filter")
    A(f"Folds: {json.dumps(rep['folds'])}")
    A("")
    A(f"OOS accuracy: {json.dumps(rep['model_accuracy'])}")
    A("")
    A(f"Features: {', '.join(rep['features'])}")
    A("")
    A("## Predeclared paper strategies and promotion gate")
    A(f"Gate: {json.dumps(rep['gate'])}. Tests: {rep['n_tests']}. Promoted: {json.dumps(rep['promoted'])}. Status counts: {json.dumps(rep['status_counts'])}.")
    A("")
    A("| candidate | type | fill | fee | status | all n | all EV | WF n | WF EV | WF min t | FWD n | FWD W/L | FWD EV | FWD min t | Bonf p | BH q |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["candidates"]:
        a, w, f = r["all"], r["wf"], r["forward"]
        A(f"| {r['candidate']} | {r['type']} | {r['fill_def']} | {r['fee']} | {r['status']} | {a.get('n',0)} | {fmt(a.get('ev_per_contract'))} | {w.get('n',0)} | {fmt(w.get('ev_per_contract'))} | {fmt(w.get('min_clustered_t'),2)} | {f.get('n',0)} | {f.get('wins',0)}/{f.get('losses',0)} | {fmt(f.get('ev_per_contract'))} | {fmt(f.get('min_clustered_t'),2)} | {fmt(r.get('bonferroni_p'))} | {fmt(r.get('bh_q'))} |")
    A("")
    A("## GPU Monte Carlo (date-cluster bootstrap on real orders/tickets)")
    A(f"Total trials: {rep['mc_total_trials']} (target >= {rep['mc_target']}). Device {rep['env'].get('device_used')}.")
    A("")
    for k, v in rep["monte_carlo"].items():
        A(f"- {k}: {json.dumps(v)}")
    A("")
    A("## Notes")
    for n in rep["notes"]:
        A(f"- {n}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch15/data")
    ap.add_argument("--out-dir", default="/root/batch15/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--schema-check", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    ap.add_argument("--forward-start", default="2026-12-20")
    args = ap.parse_args()
    if args.schema_check:
        schema_check(args.data_dir); return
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
    dd = args.data_dir
    fwd_start = pd.Timestamp(args.forward_start)
    script_sha = b9.sha256_file(os.path.abspath(__file__))
    W, tick, metas, audit, la = assemble(dd, args.smoke)
    books = BookTimelines(dd)
    audit["book_game_snapshots"] = books.gs_info; audit["book_event_odds"] = books.od_info
    code_map, desc_col = college_code_map(la)
    audit["college_desc_col"] = desc_col
    W, bcov = attach_books(W, metas, books, code_map, la)
    log("book coverage", json.dumps(bcov))
    W = build_decisions(W)
    assert (W.tdate < CUTOFF).all()
    sa, A = stage_a(W, fwd_start)
    S = steam_taker_rows(A)
    log("stage A done", sa["decision_rows_with_book"], "steam rows", len(S))
    O = make_orders(W)
    log("orders", len(O))
    sb = stage_b(O)
    orders_summary = {"orders": int(len(O)), "tickers": int(O.ticker.nunique()), "by_placement": {str(k): int(v) for k, v in O.placement.value_counts().items()},
                      "fill_rate_touch": float(O.fill_touch.mean()), "fill_rate_through": float(O.fill_through.mean()),
                      "decision_snapshots_with_later_path": int((W.n_later >= 1).sum())}
    X = feat_frame(O, W)
    oos, folds, acc = wf_models(X, W, device, gpu, args.smoke, fwd_start)
    log("models done", len(oos))
    cands, M = build_strategies(oos, S[S.date.isin(set(oos.date))] if len(oos) else S, fwd_start)
    results = evaluate_candidates(cands, fwd_start)
    promoted = gate_eval(results, len(results))
    status_counts = {s: int(sum(r["status"] == s for r in results)) for s in ["PROMOTE", "PAPER", "REJECT"]}
    steam_summary = {}
    for r in results:
        if r["type"] == "steam_taker":
            steam_summary[r["candidate"]] = {"all": r["all"], "forward": r["forward"]}
    target = args.mc_trials if not args.smoke else min(args.mc_trials, 1000000)
    mc = {}; total = 0
    ranked = sorted([r for r in results if r["all"].get("n", 0) >= 5], key=lambda r: -(r["all"].get("ev_per_contract") or -9))
    pick = ranked[:6]
    per = int(math.ceil(target / max(1, len(pick))))
    cmap = {c["candidate"]: c["rows"] for c in cands}
    for i, r in enumerate(pick):
        d = cmap[r["candidate"]].copy()
        d["date"] = pd.to_datetime(d.date)
        try:
            m = mc_bankroll(d, per, device, 1500 + i)
        except Exception as e:
            m = {"error": f"{type(e).__name__}: {e}"}
        mc[r["candidate"]] = m
        total += int(m.get("trials", 0))
        log("mc", r["candidate"], m.get("trials"))
    if total < target and pick:
        d = cmap[pick[0]["candidate"]].copy(); d["date"] = pd.to_datetime(d.date)
        m = mc_bankroll(d, target - total + 1000, device, 99)
        mc[pick[0]["candidate"] + "|topup"] = m
        total += int(m.get("trials", 0))
    notes = [
        "Snapshot time = game_start_utc - minutes_to_tip; sportsbook values are the latest observation with snapshot_ts <= decision time (zero lookahead, asserted).",
        "Maker fill strict-touch: a strictly later pregame snapshot shows opposing ask <= limit OR same-side bid < limit. Conservative-through: opposing ask < limit OR same-side bid < limit.",
        "Placements: bid, bid+1c (requires spread >= 2c), mid rounded down to the cent (toward bid), ask-1c; limits restricted to 10-90c and strictly below the current ask (passive).",
        "Maker fee 0.0175*P*(1-P) and taker fee 0.07*P*(1-P) reported separately. Maker-only promotion requires conservative-through fills under the maker fee, or positive EV under the taker fee.",
        "Combo prices are products of leg limits/asks (combo quotes not recorded) -> approximate.",
        "Contract-level sportsbook probabilities: alternate ladders / player props from event odds (open ~T-12-24h, close ~T-5min) and h2h moneylines from game snapshots; main-line moves from game snapshots used as steam context.",
        "Protected series are absent from the snapshot export, so Protected maker paths are not observable here.",
        "NCAAB is shadow-only and never promoted. Dec 27+ outcomes and the Dec 28-Feb 25 holdout untouched. fs_parlay_legs never used as Kalshi prices.",
        "Strategy evaluation uses one order per ticker x side (first OOS decision) to limit overlap; Stage B descriptives use all decision snapshots.",
    ]
    rep = {"version": VERSION, "script_sha256": script_sha, "generated_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
           "runtime_s": time.time() - T0, "env": env, "smoke": bool(args.smoke), "forward_start": str(fwd_start.date()),
           "audit": audit, "book_coverage": bcov, "stage_a": sa, "steam_taker_summary": steam_summary, "orders_summary": orders_summary,
           "stage_b": sb, "folds": folds, "model_accuracy": acc, "features": FEATS, "gate": GATE, "n_tests": len(results),
           "promoted": promoted, "status_counts": status_counts, "candidates": results, "monte_carlo": mc, "mc_total_trials": total,
           "mc_target": target, "notes": notes}
    b9.jdump(rep, os.path.join(args.out_dir, "batch15_steam_maker_report.json"))
    write_md(rep, os.path.join(args.out_dir, "batch15_steam_maker_report.md"))
    cols = ["ticker", "sport", "kind", "side", "placement", "date", "limit", "fill_touch", "fill_through", "win", "p_fill_ens", "p_win_ens", "book_gap_side", "fold"]
    oos[[c for c in cols if c in oos.columns]].to_parquet(os.path.join(args.out_dir, "batch15_oos_orders.parquet"), index=False)
    pd.DataFrame([{"candidate": r["candidate"], "status": r["status"], "fwd_n": r["forward"].get("n"), "fwd_ev": r["forward"].get("ev_per_contract"),
                   "fwd_t": r["forward"].get("min_clustered_t"), "wf_t": r["wf"].get("min_clustered_t"), "bonf": r.get("bonferroni_p"), "bh_q": r.get("bh_q")}
                  for r in results]).to_csv(os.path.join(args.out_dir, "batch15_candidates.csv"), index=False)
    log("done", "promoted", promoted, status_counts, "mc", total)

if __name__ == "__main__":
    main()
