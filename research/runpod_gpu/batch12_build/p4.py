
def fmt(x, nd=4):
    if x is None: return "-"
    if isinstance(x, (bool, np.bool_)): return str(bool(x))
    if isinstance(x, (int, np.integer)): return str(int(x))
    try:
        if not np.isfinite(x): return "-"
        return f"{x:.{nd}f}"
    except Exception:
        return str(x)

def write_md(rep, path):
    L = []
    A = L.append
    A(f"# Runpod GPU Batch 12 ({rep['version']}): Non-Favorite Value (20c-79c), NO-Side Prop Fades & Sharp-Discrepancy Single / 2-3 Leg Portfolio")
    A("")
    A(f"Generated {rep['generated_local']} (machine clock). Script SHA-256 `{rep['script_sha256']}`. Research / paper only. Runtime {rep['runtime_sec']}s. Device: {rep['env'].get('gpu_name')} ({rep['env'].get('device_used')}).")
    A("")
    la = rep["holdout"]["leg_audit"]
    A("## Holdout and inputs")
    A(f"- Leg dates {la.get('date_min')} to {la.get('date_max')} (cutoff 2026-12-27, asserted). Unique graded legs {la.get('unique_graded_legs')}, with recorded price {la.get('unique_graded_legs_with_recorded_price')}, filled from snapshot close ask {la.get('unpriced_legs_filled_from_snapshot_close_ask')}, dropped without real price {la.get('legs_without_any_real_price_dropped')}.")
    A(f"- Rows dropped on/after cutoff: {la.get('rows_on_or_after_cutoff_dropped')}; non-core dropped: {la.get('rows_noncore_dropped')}; conflicting outcomes: {la.get('legs_with_conflicting_outcomes')}.")
    sa = rep["holdout"]["snapshot_audit"]
    A(f"- Snapshots: {sa.get('snapshot_rows')} rows, tickers {sa.get('tickers')}, dates {sa.get('ticker_date_min')} to {sa.get('ticker_date_max')}, max |no_ask - (1 - yes_bid)| = {sa.get('max_abs_no_ask_minus_1_minus_yes_bid')}.")
    A(f"- Ask sources: {json.dumps(rep['universe']['ask_sources'])}")
    A(f"- Recorded vs snapshot close ask check: {json.dumps(la.get('recorded_vs_snapshot_close_ask_check'))}")
    A("")
    A("## Universe partitions")
    A("| partition | n | n ex-NCAAB | hit rate | mean ask | EV after fee | sharp matched | by sport |")
    A("|---|---|---|---|---|---|---|---|")
    for k, v in rep["universe"]["partitions"].items():
        A(f"| {k} | {v['n']} | {v['n_main_ex_ncaab']} | {fmt(v['hit_rate'])} | {fmt(v['mean_ask'])} | {fmt(v['ev_after_fee'])} | {v['sharp_matched']} | {json.dumps(v['by_sport'])} |")
    A("")
    cv = rep["universe"]["no_fade_coverage"]
    A("## Real-quote NO-fade coverage")
    A(f"- Graded tickers {cv['graded_tickers']}; with snapshot {cv['graded_tickers_with_snapshot']}; valid close no_ask {cv['graded_tickers_with_valid_close_no_ask']} ({fmt(cv['coverage_close_no_ask'])}); valid T-60 no_ask {cv['graded_tickers_with_valid_t60_no_ask']}.")
    A(f"- By sport: {json.dumps(cv['by_sport'])}")
    A(f"- {cv['note']}")
    sc = rep["universe"]["sharp_coverage"]
    A(f"- Sharp matched legs {sc['legs_sharp_matched']} / {sc['legs']}; fade close matched {sc['fade_close_sharp_matched']} / {sc['fade_close']}; fade t60 matched {sc['fade_t60_sharp_matched']} / {sc['fade_t60']}. Books: {json.dumps(sc['books'])}")
    A("")
    A("## Stage A: walk-forward OOS scores (Brier / logloss)")
    A("| slice | n | hit | ask | EV | Brier ask | Brier ens | Brier xgb | Brier cat | Brier torch | n sharp | Brier sharp (matched) | Brier ask (matched) | Brier ens (matched) |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in rep["stageA"]["slices"]:
        if s.get("n", 0) == 0:
            A(f"| {s['slice']} | 0 | | | | | | | | | | | | |"); continue
        A(f"| {s['slice']} | {s['n']} | {fmt(s['hit_rate'])} | {fmt(s['mean_ask'])} | {fmt(s['realized_ev_after_fee'])} | {fmt(s.get('brier_p_ask'))} | {fmt(s.get('brier_p_ens'))} | {fmt(s.get('brier_p_xgb_cuda'))} | {fmt(s.get('brier_p_cat_gpu'))} | {fmt(s.get('brier_p_torch_resid'))} | {s.get('n_sharp_matched')} | {fmt(s.get('matched_brier_sharp_novig'))} | {fmt(s.get('matched_brier_p_ask'))} | {fmt(s.get('matched_brier_p_ens'))} |")
    A("")
    A("## Stage B: predeclared candidates")
    sb = rep["stageB"]
    A(f"Tests: {sb['n_tests']}. Status: {json.dumps(sb['status_counts'])}. Forward start {sb['forward_start']}. Promoted: {', '.join(sb['promoted']) if sb['promoted'] else 'none'}.")
    A("")
    A("| candidate | type | status | WF n | WF EV | WF t | Fwd n | Fwd W/L | Fwd EV | Fwd t | Bonf p | BH q |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    order = {"PROMOTE": 0, "PAPER": 1, "REJECT": 2}
    for r in sorted(sb["candidates"], key=lambda r: (order[r["status"]], -(r["forward"].get("ev_per_contract") or -9))):
        w, f = r["wf"], r["forward"]
        A(f"| {r['candidate']} | {r['type']} | {r['status']} | {w.get('n', 0)} | {fmt(w.get('ev_per_contract'))} | {fmt(w.get('min_clustered_t'), 2)} | {f.get('n', 0)} | {f.get('wins', 0)}/{f.get('losses', 0)} | {fmt(f.get('ev_per_contract'))} | {fmt(f.get('min_clustered_t'), 2)} | {fmt(r['bonferroni_p'])} | {fmt(r['bh_q'])} |")
    A("")
    A("Combo EV is per $1 staked; single/fade EV is per contract. Combo prices are approximate (product of real leg asks).")
    A("")
    A("## Stage C: CUDA Monte Carlo bankroll (date-cluster bootstrap of real graded bets)")
    st = rep["stageC"]
    A(f"Trials total {st['mc_trials_total']} (target {st['mc_trials_target']}, dummy {st['dummy_trials']}).")
    A("")
    A("| candidate | bets | trials | flat median ROI | flat P(profit) | flat median maxDD | 1/4 Kelly median ROI | 1/4 Kelly P(profit) | 1/8 Kelly median ROI | 1/8 Kelly P(profit) | realized clustered t |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for m in st["sets"]:
        fl = m.get("flat", {}); qk = m.get("quarter_kelly", {}); ek = m.get("eighth_kelly", {})
        A(f"| {m['candidate']} | {m['n_bets']} | {m['trials']} | {fmt(fl.get('median_roi'))} | {fmt(fl.get('p_profit'), 3)} | {fmt(fl.get('median_max_drawdown'))} | {fmt(qk.get('median_roi'))} | {fmt(qk.get('p_profit'), 3)} | {fmt(ek.get('median_roi'))} | {fmt(ek.get('p_profit'), 3)} | {fmt(m.get('realized_min_clustered_t'), 2)} |")
    A("")
    A("## Gate")
    A("```"); A(json.dumps(rep["gate"], indent=1)); A("```")
    A("")
    A("## Notes")
    for n in rep["notes"]:
        A(f"- {n}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        print(traceback.format_exc(), flush=True)
        sys.exit(1)
