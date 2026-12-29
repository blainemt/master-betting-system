
# ============================================================================
# PART A2: FBQ-314
# ============================================================================
def part_a_fbq314(ft):
    out = {}
    src = (ROOT / "research/freebuff_runs/fbq314_focal_asymmetric_residual_market_logit_conformal_abstain.py").read_text().splitlines()
    forensic = {}
    forensic["x_fwd_loaded_lines"] = [i + 1 for i, l in enumerate(src) if "X_fwd" in l]
    forensic["xte_assignment_lines"] = [i + 1 for i, l in enumerate(src) if "Xte = Xmat[idx_te]" in l]
    forensic["conformal_uses_test_label_lines"] = [i + 1 for i, l in enumerate(src) if "models[name][\"test\"] - yte" in l]
    forensic["x_fwd_bug"] = ("X_fwd is loaded in main() but never passed to run_group_fold; line with Xte = Xmat[idx_te] indexes the "
                             "HISTORICAL common-feature matrix with forward-row indices, so F3 predictions use 2023-24 feature rows "
                             "(hist dates 2023-09-07..2023-10-08 at those indices) while y/fair/ask/offset come from Dec-2026 rows.")
    forensic["market_code_bug"] = ("load_forward builds market codes from forward names ('points','rebounds','assists','threes','points') "
                                   "with fill_unseen -> every forward row gets unseen market code 9; historical vocabulary is pts/reb/ast/tpm/player_points.")
    forensic["conformal_lookahead"] = ("conf_ok = |p_test - y_test| <= q95(|p_cal - y_cal|): the abstain gate uses the TEST OUTCOME, "
                                       "so any conformal-gated ROI is not executable.")
    forensic["forward_fair_eq_ask"] = "forward parquet fair == ask on 100% of FBQ-314 F3 rows (fair is the Kalshi ask)"
    j = json.loads((ROOT / "research/freebuff_runs/fbq314_focal_asymmetric_residual_market_logit_conformal_abstain.json").read_text())
    cells = j["gates"].get("edge_cells", [])
    forensic["edge_cells"] = [f"{c['group']} {c['strategy']}" for c in cells]
    forensic["edge_cells_maker_stress"] = sum("maker" in c["strategy"] for c in cells)
    forensic["edge_cells_baseline_bce"] = sum("_bce_" in c["strategy"] for c in cells)
    forensic["multiplicity"] = j.get("multiplicity")
    hist = pd.read_parquet(ROOT / "research/freebuff_runs/fs_parlay_legs.parquet", columns=["sport", "ask", "fair"])
    forensic["historical_ask_eq_fair_by_sport"] = {s: float(np.mean(np.isclose(g["ask"], g["fair"]))) for s, g in hist.groupby("sport")}
    out["forensic"] = forensic

    pp = HERE / "fbq314_f3_fixed_preds.parquet"
    if not pp.exists():
        out["f3_rerun"] = "missing fbq314_f3_fixed_preds.parquet"
        return out
    P = pd.read_parquet(pp)
    variants = [c[3:] for c in P.columns if c.startswith("va_")]
    runs = {}
    for run, PR in P.groupby("variant_run"):
        rr = {}
        for grp, G in PR.groupby("group"):
            y = G["y"].to_numpy(float); ask = G["ask"].to_numpy(float); fair = G["fair"].to_numpy(float)
            gid = G["gid"].to_numpy(); date = G["date"].to_numpy()
            fc = fee_ceil(ask)
            g = {"n": int(len(G)), "market_brier": float(np.mean((fair - y) ** 2)), "market_logloss": float(np.mean(ll_row(fair, y))),
                 "models": {}}
            for v in variants:
                pv = G["va_" + v].to_numpy(float)
                sel = pv > ask + fc
                rb = roi_block(y, ask, sel, gid, date)
                # published conformal gate (lookahead) and causal alternative: VA width gates only
                sel_conf = sel & G["conf_" + v].to_numpy(bool)
                sel_q80 = sel & G["g80_" + v].to_numpy(bool)
                g["models"][v] = {"brier": float(np.mean((pv - y) ** 2)), "logloss": float(np.mean(ll_row(pv, y))),
                                  "d_brier_vs_market": float(np.mean((pv - y) ** 2) - np.mean((fair - y) ** 2)),
                                  "taker_ungated": rb,
                                  "taker_published_conformal_lookahead": roi_block(y, ask, sel_conf, gid, date),
                                  "taker_va_q80_causal": roi_block(y, ask, sel_q80, gid, date),
                                  "conformal_keep_rate": float(G["conf_" + v].mean()),
                                  "conformal_keep_hit": float(y[G["conf_" + v].to_numpy(bool)].mean()) if G["conf_" + v].any() else None,
                                  "conformal_drop_hit": float(y[~G["conf_" + v].to_numpy(bool)].mean()) if (~G["conf_" + v].to_numpy(bool)).any() else None}
            rr[grp] = g
        runs[run] = rr
    out["f3_parquet_reruns"] = runs
    # published numbers for reproduction check
    out["tracker_transfer"] = fbq314_tracker_transfer(ft, P)
    pub = {}
    for k, res in j.get("f3_forward_reduced", {}).items():
        rows = res.get("metric_rows") or res.get("metrics") or []
        pub[k] = rows if isinstance(rows, list) else str(type(rows))
    out["published_f3_keys"] = {k: list(v.keys()) if isinstance(v, dict) else None for k, v in j.get("f3_forward_reduced", {}).items()}
    return out


def _norm_name(x):
    import unicodedata, re
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", x)


def fbq314_tracker_transfer(ft, P):
    # Attach corrected F3 predictions (parquet rows, Dec 1-16) to forward_tracker legs by (event, player, market, side, line).
    f = pd.read_parquet(ROOT / "research/freebuff_runs/fs_parlay_forward_legs.parquet")
    f = f[f["sport"].isin(["NBA", "NHL"])].copy()
    f["date"] = f["date"].astype(str).str[:10]
    f = f[f["hit"].isin([0, 1]) & f["ask"].between(0.01, 0.995) & f["fair"].between(0.005, 0.995) & (f["date"] >= "2026-12-01")]
    f = f[~f["date"].str[-5:].isin(["11-28", "11-29"])]
    f = f.sort_values(["date", "gid", "ask"]).reset_index(drop=True)
    mk = np.where(f["sport"] == "NBA", "player_" + f["market"].astype(str),
                  f["market"].astype(str).map({"points": "player_points", "goals": "player_goals", "assists": "player_assists"}).fillna(f["market"].astype(str)))
    ent = np.where(f["sport"] == "NBA", f["entity"].map(_norm_name), f["entity"].astype(str))
    f["k"] = f["gid"].astype(str) + "|" + pd.Series(ent, index=f.index).astype(str) + "|" + pd.Series(mk, index=f.index) + "|" + f["side"].str.upper() + "|" + f["line"].round(1).astype(str)
    f["rowid"] = np.arange(len(f))
    t = ft[ft["sport"].isin(["NBA", "NHL"])].copy()
    t["ev"] = t["ticker"].str.split("-").str[1]
    code = t["ticker"].str.split("-").str[2].astype(str)
    ent = np.where(t["sport"] == "NBA", t["player"].map(_norm_name), code)
    t["k"] = t["ev"] + "|" + pd.Series(ent, index=t.index).astype(str) + "|" + t["market"] + "|" + t["side"] + "|" + t["line"].round(1).astype(str)
    f_all = f.copy()
    f = f.drop_duplicates("k")
    t = t.merge(f[["k", "rowid", "ask"]].rename(columns={"ask": "ask_f"}), on="k", how="left")
    res = {"tracker_nba_nhl_legs": int(len(t)), "matched": int(t["rowid"].notna().sum()),
           "matched_by_sport": t[t["rowid"].notna()].groupby("sport").size().to_dict(),
           "matched_ask_close_frac": float(np.isclose(t.loc[t["rowid"].notna(), "ask"], t.loc[t["rowid"].notna(), "ask_f"], atol=1e-6).mean()),
           "unmatched_by_date_sport": t[t["rowid"].isna()].groupby(["sport", "date"]).size().to_dict().__repr__()}
    t = t[t["rowid"].notna() & np.isclose(t["ask"], t["ask_f"], atol=1e-6)].copy()
    t["rowid"] = t["rowid"].astype(int)
    out = {}
    for run in ["published_bug_hist_rows", "xfwd_market_mapped"]:
        rr = {}
        for grp in ["NBA", "NHL", "POOLED"]:
            pos = f_all[["rowid", "sport"]].copy()
            pos["pos_pooled"] = np.arange(len(pos))
            pos["pos_sport"] = pos.groupby("sport").cumcount()
            pmap = pos.set_index("rowid")
            Pg = P[(P["variant_run"] == run) & (P["group"] == grp)].reset_index(drop=True)
            sub = t[t["sport"] == grp] if grp != "POOLED" else t
            if len(sub) == 0:
                continue
            pp = pmap.loc[sub["rowid"].to_numpy(), "pos_pooled" if grp == "POOLED" else "pos_sport"].to_numpy()
            G = Pg.iloc[pp]
            assert np.allclose(G["ask"].to_numpy(float), sub["ask_f"].to_numpy(float))
            yagree = float(np.mean(G["y"].to_numpy(float) == sub["y"].to_numpy(float)))
            y = sub["y"].to_numpy(float); ask = sub["ask"].to_numpy(float); fc = fee_ceil(ask)
            gid = sub["gid"].to_numpy(); date = sub["date"].to_numpy()
            g = {"n": int(len(sub)), "dates": int(sub["date"].nunique()), "market_ask_brier": float(np.mean((ask - y) ** 2)), "parquet_vs_tracker_outcome_agree": yagree, "models": {}}
            for v in [c[3:] for c in P.columns if c.startswith("va_")]:
                pv = G["va_" + v].to_numpy(float)
                sel = pv > ask + fc
                conf = G["conf_" + v].to_numpy(bool)
                g["models"][v] = {"brier": float(np.mean((pv - y) ** 2)),
                                  "d_brier_vs_ask": delta_block(y, pv, ask, gid, date),
                                  "taker_causal_no_conformal": roi_block(y, ask, sel, gid, date),
                                  "taker_published_conformal_lookahead": roi_block(y, ask, sel & conf, gid, date),
                                  "taker_va_q80_causal": roi_block(y, ask, sel & G["g80_" + v].to_numpy(bool), gid, date)}
            rr[grp] = g
        out[run] = rr
    res["scores"] = out
    return res
