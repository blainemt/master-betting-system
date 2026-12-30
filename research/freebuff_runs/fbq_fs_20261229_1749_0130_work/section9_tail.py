
# ---------------------------------------------------------------------------
# SECTION 9 (0130 completion): write outputs, Holm, leakage audit, verdict
# ---------------------------------------------------------------------------
log("SECTION9 writing outputs to", str(OUT_DIR), "ledger", len(ledger))

ledger_df = pd.DataFrame(ledger)
if len(ledger_df) and "p_value" in ledger_df.columns:
    _p = pd.to_numeric(ledger_df["p_value"], errors="coerce").values.astype(float)
    _bh, _holm = bh_holm(_p)
    ledger_df["p_bh"] = _bh
    ledger_df["p_holm"] = _holm
else:
    ledger_df["p_bh"] = np.nan
    ledger_df["p_holm"] = np.nan
ledger_df.to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)

pd.DataFrame(cal_summary_rows).to_csv(OUT_DIR / "calibration_summary.csv", index=False)
pd.DataFrame(cal_bin_rows).to_csv(OUT_DIR / "calibration_bins.csv", index=False)
pd.DataFrame(event_rows).to_csv(OUT_DIR / "event_study_summary.csv", index=False)
pd.DataFrame(ll_summary_rows).to_csv(OUT_DIR / "leadlag_summary.csv", index=False)
pd.DataFrame(var_rows).to_csv(OUT_DIR / "var_summary.csv", index=False)
pd.DataFrame(grid_results).to_csv(OUT_DIR / "rule_grid_summary.csv", index=False)
pd.DataFrame(selected_results).to_csv(OUT_DIR / "selected_rule_summary.csv", index=False)
pd.DataFrame(model_rows).to_csv(OUT_DIR / "model_oos_summary.csv", index=False)

_near_rows = [r for r in (list(grid_results) + list(selected_results)) if r.get("panel") == "near"]
pd.DataFrame(_near_rows).to_csv(OUT_DIR / "near_miss_summary.csv", index=False)

if oos_frames:
    _oos = pd.concat(oos_frames, ignore_index=True)
else:
    _oos = pd.DataFrame(columns=["variant", "date", "gid", "outcome", "p_market", "p_model", "sport", "market", "mtt", "ticker"])
_oos.to_parquet(OUT_DIR / "oos_preds.parquet", index=False)

# --- leakage / guardrail audits (defensive) ---
leakage = {}
try:
    leakage["max_slate_date_et_kt_m"] = str(kt_m["slate_date_et"].astype(str).max()) if len(kt_m) else None
    leakage["frac_kalshi_snap_before_tip"] = float((kt_m["snap_ns"] < kt_m["start_ns"]).mean()) if len(kt_m) else None
    leakage["frac_valid_quote_rows"] = float(kt_m["valid_quote"].mean()) if len(kt_m) else None
    leakage["n_kt_m_rows"] = int(len(kt_m))
except Exception as e:
    leakage["kt_m_audit_error"] = str(e)
try:
    leakage["frac_book_snap_before_commence"] = float((bt["snap_ns"] < bt["comm_ns"]).mean()) if len(bt) else None
    leakage["n_book_rows"] = int(len(bt))
except Exception as e:
    leakage["bt_audit_error"] = str(e)
try:
    leakage["score_vs_results_agreement"] = float(agree) if agree is not None else None
except Exception:
    leakage["score_vs_results_agreement"] = None
try:
    leakage["panel_counts"] = {f"{r.panel}": int(r.n) for r in panel_counts.itertuples(index=False)}
except Exception as e:
    leakage["panel_counts_error"] = str(e)
try:
    _fb = fix_base.copy()
    _fb["date_str"] = _fb["slate_date_et"].astype(str).str.slice(0, 10)
    leakage["fix_base_train_n"] = int((_fb["date_str"] <= TRAIN_END).sum())
    leakage["fix_base_test_n"] = int((_fb["date_str"] >= TEST_START).sum())
    leakage["fix_base_n"] = int(len(_fb))
    leakage["fix_base_by_panel"] = {str(k): int(v) for k, v in _fb.groupby("panel").size().to_dict().items()}
except Exception as e:
    leakage["fix_base_error"] = str(e)
try:
    _agg = bs[bs["source"].isin(["pin", "sharp_cons"])].groupby(["sp", "event_id", "market"])["book_point"].agg(["first", "median"])
    _agg = _agg.dropna()
    leakage["panel_median_vs_earliest_share_within_0p51"] = float((( _agg["first"] - _agg["median"]).abs() <= 0.51).mean()) if len(_agg) else None
    leakage["panel_median_limitation"] = "main/near panel uses median sharp book_point over full pregame window (known only at tip); earliest-vs-median stability reported here, panel is a stratification not an entry-time signal"
except Exception as e:
    leakage["panel_stability_error"] = str(e)
leakage["sigma_train_only"] = f"sigmas fit on scores date_et <= {TRAIN_END} only (0130 fix vs 0082 full-period sigma)"
leakage["alignment"] = "merge_asof backward (book snapshot <= Kalshi snapshot), tolerance 90min; entry requires prev Kalshi tick < book snapshot and gap_to_book<=45min, gap_prev<=90min"
leakage["asks"] = "real Kalshi yes_ask/no_ask from quote_time_log staged ticks only; no translated_main_fair / synthetic zero-vig asks; spread<=0.05 valid_quote gate"
leakage["maker"] = "no maker ROI/EDGE claim made; taker ROI at real asks with exact ceil fee only, therefore FBQ-400 maker simulator not triggered"

def _find_row(rows, **kw):
    for r in rows:
        ok = True
        for k, v in kw.items():
            if k == "no_group":
                if "group_type" in r:
                    ok = False
                continue
            if r.get(k) != v:
                ok = False
        if ok:
            return r
    return None

def _gate(row):
    if row is None:
        return False
    try:
        return bool(int(row.get("n") or 0) >= 20 and int(row.get("n_dates") or 0) >= 3
                    and (row.get("roi_post") is not None) and float(row["roi_post"]) > 0
                    and row.get("ci_date") and row["ci_date"][0] is not None and float(row["ci_date"][0]) > 0
                    and row.get("ci_game") and row["ci_game"][0] is not None and float(row["ci_game"][0]) > 0)
    except Exception:
        return False

primary_row = _find_row(selected_results, source="pin", panel="main", side="follow", sample="test", no_group=1)
near_follow_row = _find_row(selected_results, source="pin", panel="near", side="follow", sample="test", no_group=1)
near_inverse_row = _find_row(selected_results, source="pin", panel="near", side="inverse", sample="test", no_group=1)
main_inverse_row = _find_row(selected_results, source="pin", panel="main", side="inverse", sample="test", no_group=1)

def _holm_for(vid):
    try:
        m = ledger_df[ledger_df["variant_id"] == vid]
        return float(m.iloc[0]["p_holm"]) if len(m) else None
    except Exception:
        return None

edge_primary = _gate(primary_row)
edge_near_follow = _gate(near_follow_row)
edge_near_inverse = _gate(near_inverse_row)

_n_tests = int(ledger_df["p_value"].notna().sum()) if len(ledger_df) else 0
_n_holm_sig = int((pd.to_numeric(ledger_df["p_holm"], errors="coerce") < 0.05).sum()) if len(ledger_df) else 0

results_core = {
    "study_id": STUDY_ID,
    "family": FAMILY,
    "seed": SEED,
    "focus_sport": "ALL",
    "cutoff_et": CUTOFF_ET,
    "train_end": TRAIN_END,
    "test_start": TEST_START,
    "sharp_books": SHARP_BOOKS,
    "soft_books": SOFT_BOOKS,
    "sources": SOURCES,
    "rule_sources": RULE_SOURCES,
    "near_by_sport": NEAR_BY_SPORT,
    "X_grid": X_GRID,
    "G_grid": G_GRID,
    "selected_threshold": {"X": float(X_sel), "G": float(G_sel), "note": sel_note},
    "staging_audit": audit,
    "sigmas_train_only_le_2026_12_07": sigmas,
    "leakage_checks": leakage,
    "guardrails": {
        "research_only_no_bets_no_apis": True,
        "no_protected_sqlite_dbs_opened": True,
        "et_slate_dates_used": True,
        "f3_coverage_gate_15dates_23klegs": bool(audit.get("f3_coverage", {}).get("f3_gate_15_dates_23k_legs")),
        "no_synthetic_ask_roi": "taker ROI only at real Kalshi asks (yes_ask/no_ask), spread<=0.05, exact ceil(0.07*C*p*(1-p)) fee; translated_main_fair never used",
        "no_maker_claim": True,
        "max_date": CUTOFF_ET,
    },
    "multiple_testing": {
        "n_variants_total_in_ledger": int(len(ledger_df)),
        "n_variants_with_pvalue": _n_tests,
        "n_holm_significant_lt_0p05": _n_holm_sig,
        "correction": "Holm and BH over all ledger p_values (full ledger; primary gate also requires both cluster CIs >0)",
    },
    "primary_oos_pin_main_follow_test": primary_row,
    "primary_p_holm": _holm_for("SEL_pin_main_follow_test") if primary_row else None,
    "near_follow_oos_pin_near_follow_test": near_follow_row,
    "near_inverse_oos_pin_near_inverse_test": near_inverse_row,
    "main_inverse_oos_pin_main_inverse_test": main_inverse_row,
    "EDGE_primary_taker": bool(edge_primary),
    "EDGE_near_follow_taker": bool(edge_near_follow),
    "EDGE_near_inverse_taker": bool(edge_near_inverse),
    "EDGE_any": bool(edge_primary or edge_near_follow or edge_near_inverse),
    "edge_gate": "n>=20 and n_dates>=3 and roi_post_fee>0 and date-cluster CI lo>0 and game-cluster CI lo>0 (primary pre-registered taker rule at train-selected X,G)",
    "calibration_summary": cal_summary_rows,
    "model_oos": model_rows,
    "leadlag_summary": ll_summary_rows,
    "var_summary": var_rows,
    "event_study_summary": event_rows,
    "selected_rule_summary": selected_results,
    "oos_preds_n": int(len(_oos)),
    "elapsed_s": float(time.time() - T0),
}
with open(OUT_DIR / "results_core.json", "w") as fh:
    json.dump(sanitize(results_core), fh, indent=1)
log("SECTION9 done", "ledger", len(ledger_df), "holm_sig", _n_holm_sig,
    "EDGE_primary", edge_primary, "EDGE_near_follow", edge_near_follow,
    "EDGE_near_inverse", edge_near_inverse, "elapsed_s", round(float(time.time() - T0), 1))
print(json.dumps({"study_id": STUDY_ID, "n_ledger": int(len(ledger_df)), "n_holm_sig": _n_holm_sig,
                  "EDGE_primary": bool(edge_primary), "EDGE_near_follow": bool(edge_near_follow),
                  "EDGE_near_inverse": bool(edge_near_inverse),
                  "primary": primary_row, "near_follow": near_follow_row,
                  "near_inverse": near_inverse_row}, default=str)[:4000], flush=True)
