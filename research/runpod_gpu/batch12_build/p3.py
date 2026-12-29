
def mc_bankroll(payoff, p_est, cost, date_inv, n_dates, trials, device, seed, kelly_enabled=True):
    """Date-cluster bootstrap bankroll simulation on GPU over REAL graded bets. payoff = profit per $1 staked."""
    import torch
    dev = device
    g = torch.Generator(device=dev); g.manual_seed(int(seed))
    payoff_t = torch.tensor(payoff, dtype=torch.float32, device=dev)
    order = np.argsort(date_inv, kind="stable")
    counts = np.bincount(date_inv, minlength=n_dates)
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    maxc = int(counts.max())
    pad_idx = np.zeros((n_dates, maxc), dtype=np.int64)
    pad_mask = np.zeros((n_dates, maxc), dtype=np.float32)
    for dc in range(n_dates):
        ids = order[starts[dc]:starts[dc] + counts[dc]]
        pad_idx[dc, :len(ids)] = ids
        pad_mask[dc, :len(ids)] = 1.0
    PI = torch.tensor(pad_idx, device=dev)
    PM = torch.tensor(pad_mask, device=dev)
    if kelly_enabled:
        b = (1.0 - cost) / cost
        fk = (p_est * (b + 1.0) - 1.0) / b
        fk = np.where(np.isfinite(fk), fk, 0.0)
        fk = np.clip(fk, 0.0, None)
    else:
        fk = np.zeros(len(cost))
    FK = torch.tensor(fk, dtype=torch.float32, device=dev)
    schemes = {"flat": None, "quarter_kelly": 0.25, "eighth_kelly": 0.125} if kelly_enabled else {"flat": None}
    acc = {s: {"roi": [], "dd": []} for s in schemes}
    done = 0
    chunk_paths = int(max(200, min(20000, 3e7 // max(1, n_dates * maxc))))
    while done < trials:
        c = min(chunk_paths, trials - done)
        samp = torch.randint(0, n_dates, (c, n_dates), generator=g, device=dev)
        ids = PI[samp].reshape(c, -1)
        msk = PM[samp].reshape(c, -1)
        pf = payoff_t[ids]
        for s, mult in schemes.items():
            if mult is None:
                pnl = msk * pf
                cum = torch.cumsum(pnl, dim=1)
                staked = torch.clamp(msk.sum(dim=1), min=1.0)
                roi = cum[:, -1] / staked
                equity = 1.0 + cum / staked[:, None]
            else:
                frac = torch.clamp(FK[ids] * mult, max=0.10) * msk
                equity = torch.cumprod(1.0 + frac * pf, dim=1)
                roi = equity[:, -1] - 1.0
            peak = torch.cummax(equity, dim=1).values
            dd = ((peak - equity) / torch.clamp(peak, min=1e-6)).max(dim=1).values
            acc[s]["roi"].append(roi.cpu().numpy()); acc[s]["dd"].append(dd.cpu().numpy())
        done += c
    out = {"trials": int(done), "kelly_enabled": bool(kelly_enabled)}
    for s in schemes:
        roi = np.concatenate(acc[s]["roi"]); dd = np.concatenate(acc[s]["dd"])
        out[s] = {"median_roi": float(np.median(roi)), "mean_roi": float(np.mean(roi)), "p05_roi": float(np.quantile(roi, 0.05)),
                  "p95_roi": float(np.quantile(roi, 0.95)), "p_profit": float((roi > 0).mean()),
                  "median_max_drawdown": float(np.median(dd)), "p95_max_drawdown": float(np.quantile(dd, 0.95))}
    if kelly_enabled:
        out["kelly_bet_share_positive_edge"] = float((fk > 0).mean())
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch12/data")
    ap.add_argument("--out-dir", default="/root/batch12/out")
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
    dd = args.data_dir
    fwd_start = pd.Timestamp(args.forward_start)
    script_sha = b9.sha256_file(os.path.abspath(__file__))
    manifest = []
    for fn in sorted(os.listdir(dd)):
        p = os.path.join(dd, fn)
        if os.path.isfile(p) and not fn.endswith((".db", ".sqlite", "-wal", "-shm")):
            manifest.append({"file": fn, "bytes": os.stat(p).st_size, "sha256": b9.sha256_file(p)})

    L, Fc, F6, audit, sinfo, cov = build_universe(dd)
    log("universe legs", len(L), "fade close", len(Fc), "fade t60", len(F6), json.dumps(audit))
    od = b9.load_odds(dd)
    idx = b9.OddsIndex(od)
    idx.overround = b9.estimate_overrounds(od)
    code_map = b9.build_college_code_map(L)
    L = attach_sharp(L, idx, code_map)
    Fc = attach_sharp(Fc, idx, code_map)
    F6 = attach_sharp(F6, idx, code_map)
    log("sharp matched legs", int(L.sharp_matched.sum()), "/", len(L), "fade close", int(Fc.sharp_matched.sum()), "/", len(Fc),
        "college codes", len(code_map))
    sharp_cov = {"legs": int(len(L)), "legs_sharp_matched": int(L.sharp_matched.sum()),
                 "by_sport_side": [{k: (int(v) if k in ("size", "sum") else str(v)) for k, v in r.items()} for r in
                                   L.groupby(["sport", "side"]).sharp_matched.agg(["size", "sum"]).reset_index().to_dict("records")],
                 "fade_close": int(len(Fc)), "fade_close_sharp_matched": int(Fc.sharp_matched.sum()),
                 "fade_t60": int(len(F6)), "fade_t60_sharp_matched": int(F6.sharp_matched.sum()),
                 "match_reasons": {str(k): int(v) for k, v in L.match_reason.value_counts().items()},
                 "books": {str(k): int(v) for k, v in od.bookmaker.value_counts().items()},
                 "college_codes_mapped": len(code_map)}

    L["mid"] = (L.ask >= 0.20) & (L.ask < 0.80)
    def pmasks(d):
        mid = (d.ask >= 0.20) & (d.ask < 0.80)
        return {"NO_all": d.side == "NO", "NO_NHL": (d.side == "NO") & (d.sport == "NHL"), "NO_NBA": (d.side == "NO") & (d.sport == "NBA"),
                "NO_NFL": (d.side == "NO") & (d.sport == "NFL"), "mid_underdog_20_79": mid,
                "mid_underdog_20_79_YES": mid & (d.side == "YES"), "mid_underdog_20_79_NO": mid & (d.side == "NO")}
    def pdesc(d):
        return {"n": int(len(d)), "n_main_ex_ncaab": int(d.sport.isin(MAIN).sum()), "hit_rate": float(d.hit.mean()) if len(d) else None,
                "mean_ask": float(d.ask.mean()) if len(d) else None, "ev_after_fee": float(d.pnl.mean()) if len(d) else None,
                "by_sport": {str(a): int(b) for a, b in d.sport.value_counts().items()}, "sharp_matched": int(d.sharp_matched.sum())}
    part_desc = {k: pdesc(L[m]) for k, m in pmasks(L).items()}
    part_desc["real_no_fade_of_overpriced_yes_close"] = pdesc(Fc)
    part_desc["real_no_fade_of_overpriced_yes_t60"] = pdesc(F6)
    log("partitions", json.dumps({k: v["n"] for k, v in part_desc.items()}))

    nb = 2 if smoke else 6
    oosL, foldsL = wf_models(L, device, gpu, smoke, nb, 0, "legs")
    oosF, foldsF = wf_models(Fc, device, gpu, smoke, nb, 1, "fade_close") if len(Fc) > 80 else (Fc.iloc[0:0].copy(), [])
    oos6, folds6 = wf_models(F6, device, gpu, smoke, nb, 1, "fade_t60") if len(F6) > 80 else (F6.iloc[0:0].copy(), [])
    slices = []
    if len(oosL):
        slices.append(score_slice(oosL[oosL.sport.isin(MAIN)], "ALL_recorded_legs_main"))
        for k, m in pmasks(oosL).items():
            slices.append(score_slice(oosL[m & oosL.sport.isin(MAIN)], k))
        slices.append(score_slice(oosL[oosL.ask >= 0.80], "favorites_80plus_reference"))
        slices.append(score_slice(oosL[oosL.sport == "NCAAB"], "NCAAB_shadow_all"))
        slices.append(score_slice(oosL[(oosL.sport == "NCAAB") & (oosL.ask >= 0.20) & (oosL.ask < 0.80)], "NCAAB_shadow_mid_20_79"))
        for sp in MAIN:
            slices.append(score_slice(oosL[(oosL.sport == sp) & (oosL.ask >= 0.20) & (oosL.ask < 0.80)], f"mid_20_79_{sp}"))
        for seg, mm in [("wf_segment", oosL.date < fwd_start), ("forward_segment", oosL.date >= fwd_start)]:
            slices.append(score_slice(oosL[mm & oosL.sport.isin(MAIN) & (oosL.side == "NO")], f"NO_all_{seg}"))
            slices.append(score_slice(oosL[mm & oosL.sport.isin(MAIN) & (oosL.ask >= 0.20) & (oosL.ask < 0.80)], f"mid_20_79_{seg}"))
    if len(oosF):
        slices.append(score_slice(oosF[oosF.sport.isin(MAIN)], "real_no_fade_close"))
        slices.append(score_slice(oosF[oosF.sport.isin(MAIN) & (oosF.yes_ask_ref >= 0.80)], "real_no_fade_close_yes_ref_ge_80"))
        slices.append(score_slice(oosF[oosF.sport.isin(MAIN) & (oosF.prot == 1)], "real_no_fade_close_protected"))
        slices.append(score_slice(oosF[oosF.sport == "NCAAB"], "NCAAB_shadow_fade_close"))
    if len(oos6):
        slices.append(score_slice(oos6[oos6.sport.isin(MAIN)], "real_no_fade_t60"))
    log("stage A slices", len(slices))

    for d in (oosL, oosF, oos6):
        if len(d):
            d["model_edge"] = d.p_ens - d.ask
            d["cost"] = d.ask + d.fee
            d["pnl_eval"] = d.pnl
    grid = []
    universes = []
    if len(oosL):
        M = oosL[oosL.sport.isin(MAIN)]
        mid = (M.ask >= 0.20) & (M.ask < 0.80)
        universes = [
            ("U1_NO_all", M[M.side == "NO"]),
            ("U2_NO_NHL", M[(M.side == "NO") & (M.sport == "NHL")]),
            ("U3_NO_NBA", M[(M.side == "NO") & (M.sport == "NBA")]),
            ("U4_NO_NFL", M[(M.side == "NO") & (M.sport == "NFL")]),
            ("U5_band_20_50", M[(M.ask >= 0.20) & (M.ask < 0.50)]),
            ("U6_band_50_79", M[(M.ask >= 0.50) & (M.ask < 0.80)]),
            ("U7_mid_20_79_NO", M[mid & (M.side == "NO")]),
            ("U8_mid_20_79_YES", M[mid & (M.side == "YES")]),
        ]
    filters = [("all", lambda d: np.ones(len(d), bool))]
    for t in (0.02, 0.04, 0.06):
        filters.append((f"sharp_minus_kalshi_ge_{t:.2f}", lambda d, t=t: ((d.sharp_matched == 1) & (d.sharp_minus_kalshi >= t)).values))
    for t in (0.02, 0.04, 0.06):
        filters.append((f"model_minus_ask_ge_{t:.2f}", lambda d, t=t: (d.model_edge >= t).values))
    for un, ud in universes:
        for fn, ff in filters:
            grid.append((f"{un}|{fn}", "single", ud[ff(ud)].copy()))
    if len(oosF):
        Fm = oosF[oosF.sport.isin(MAIN)]
        dis = (Fm.sharp_matched == 1) & (Fm.sharp_minus_yes_ask <= -0.04)
        grid.append(("FADE_close|all_snapshot_no", "fade", Fm))
        grid.append(("FADE_close|yes_ref_ge_80", "fade", Fm[Fm.yes_ask_ref >= 0.80]))
        grid.append(("FADE_close|protected", "fade", Fm[Fm.prot == 1]))
        grid.append(("FADE_close|sharp_minus_yes_ask_le_-0.04", "fade", Fm[dis]))
        grid.append(("FADE_close|protected_and_sharp_minus_yes_ask_le_-0.04", "fade", Fm[dis & (Fm.prot == 1)]))
        grid.append(("FADE_close|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04", "fade", Fm[dis & (Fm.yes_ask_ref >= 0.80)]))
        grid.append(("FADE_close|model_minus_no_ask_ge_0.02", "fade", Fm[Fm.model_edge >= 0.02]))
    if len(oos6):
        F6m = oos6[oos6.sport.isin(MAIN)]
        dis6 = (F6m.sharp_matched == 1) & (F6m.sharp_minus_yes_ask <= -0.04)
        grid.append(("FADE_t60|sharp_minus_yes_ask_le_-0.04", "fade", F6m[dis6]))
        grid.append(("FADE_t60|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04", "fade", F6m[dis6 & (F6m.yes_ask_ref >= 0.80)]))
    rng = np.random.default_rng(12)
    combos = {}
    if len(oosL):
        M = oosL[oosL.sport.isin(MAIN)]
        mid = (M.ask >= 0.20) & (M.ask < 0.80)
        pools = {
            "sharp_edge_ge_0.02": M[(M.sharp_matched == 1) & (M.sharp_minus_kalshi - M.fee >= 0.02)],
            "model_edge_ge_0.02": M[M.model_edge - M.fee >= 0.02],
            "mid_NO_sharp_or_model_edge_gt_0": M[mid & (M.side == "NO") & (((M.sharp_matched == 1) & (M.sharp_minus_kalshi > 0)) | (M.model_edge > 0))],
        }
        if len(oosF):
            Fm = oosF[oosF.sport.isin(MAIN)]
            pools["fade_sharp_disagree"] = Fm[(Fm.sharp_matched == 1) & (Fm.sharp_minus_yes_ask <= -0.04)]
        per_day = 5 if smoke else 25
        for pn, pool in pools.items():
            for k in (2, 3):
                cb = build_combos(pool, k, rng, per_day=per_day)
                nm = f"COMBO{k}|{pn}"
                combos[nm] = cb
                grid.append((nm, "combo", cb))
    n_tests = len(grid)
    log("stage B candidates", n_tests)
    assert n_tests <= 80, f"candidate grid too large: {n_tests}"

    results = []
    for name, typ, d in grid:
        wf = d[d.date < fwd_start] if len(d) else d
        fw = d[d.date >= fwd_start] if len(d) else d
        results.append({"candidate": name, "type": typ, "all": summ(d), "wf": summ(wf), "forward": summ(fw),
                        "price_basis": "product of real leg asks + Kalshi fee (approx; combo quote not recorded)" if typ == "combo" else "real Kalshi ask/fill/snapshot ask + fee",
                        "contains_ncaab": bool(len(d) and ((d.ncaab.max() > 0) if typ == "combo" else (d.sport == "NCAAB").any()))})
    praw = []
    for r in results:
        p = r["forward"].get("p_one")
        if p is None: p = r["all"].get("p_one")
        praw.append(np.nan if p is None else p)
    praw = np.array(praw, float)
    q = b9.bh_qvalues(praw)
    bonf = np.minimum(1.0, praw * max(1, n_tests))
    promoted = []
    for i, r in enumerate(results):
        f = r["forward"]; w = r["wf"]
        r["p_raw_forward"] = None if not np.isfinite(praw[i]) else float(praw[i])
        r["bonferroni_p"] = None if not np.isfinite(bonf[i]) else float(bonf[i])
        r["bh_q"] = None if not np.isfinite(q[i]) else float(q[i])
        checks = {
            "forward_n_ge_50": f.get("n", 0) >= 50,
            "forward_wins_ge_3": f.get("wins", 0) >= 3,
            "forward_losses_ge_3": f.get("losses", 0) >= 3,
            "wf_min_clustered_t_ge_2": w.get("min_clustered_t") is not None and w.get("min_clustered_t") >= 2.0,
            "forward_min_clustered_t_ge_3": f.get("min_clustered_t") is not None and f.get("min_clustered_t") >= 3.0,
            "bonferroni_p_lt_0.05": r["bonferroni_p"] is not None and r["bonferroni_p"] < 0.05,
            "bh_q_lt_0.05": r["bh_q"] is not None and r["bh_q"] < 0.05,
            "forward_ev_positive": (f.get("ev_per_contract") or -1) > 0,
            "wf_ev_positive": (w.get("ev_per_contract") or -1) > 0,
            "not_ncaab": not r["contains_ncaab"],
        }
        r["gate_checks"] = checks
        if all(checks.values()):
            r["status"] = "PROMOTE"
        elif f.get("n", 0) >= 20 and (f.get("ev_per_contract") or -1) > 0 and (w.get("ev_per_contract") or -1) > 0:
            r["status"] = "PAPER"
        else:
            r["status"] = "REJECT"
        if r["status"] == "PROMOTE": promoted.append(r["candidate"])
    status_counts = {s: sum(r["status"] == s for r in results) for s in ["PROMOTE", "PAPER", "REJECT"]}
    log("stage B status", status_counts)

    target = 60000 if smoke else args.mc_trials
    mc_sets = [(name, typ, d) for name, typ, d in grid if len(d) >= 20]
    per_set = int(math.ceil(target / max(1, len(mc_sets))))
    mc_rows = []; trials_total = 0
    for name, typ, d in mc_sets:
        d = d.sort_values("date")
        hit = d.hit.values.astype(np.float64)
        if typ == "combo":
            cost = d.cost.values.astype(np.float64)
            payoff = d.pnl_eval.values.astype(np.float64)
            p_est = np.zeros(len(d))
        else:
            cost = (d.ask + d.fee).values.astype(np.float64)
            payoff = np.where(hit == 1, (1.0 - cost) / cost, -1.0)
            p_est = d.p_ens.values.astype(np.float64)
        uniq, inv = np.unique(d.date.values, return_inverse=True)
        seed = int(hashlib.md5(name.encode()).hexdigest()[:8], 16)
        res = mc_bankroll(payoff, p_est, cost, inv, len(uniq), per_set, device, seed, kelly_enabled=(typ != "combo"))
        t, p = clustered(d.pnl_eval.values, d.game.values, d.date.values)
        res.update({"candidate": name, "type": typ, "n_bets": int(len(d)), "n_dates": int(len(uniq)), "realized_min_clustered_t": t,
                    "realized_mean_pnl": float(d.pnl_eval.mean())})
        mc_rows.append(res); trials_total += res["trials"]
    log("stage C trials", trials_total, "sets", len(mc_rows))

    keep_cols = ["leg_key", "ticker", "side", "sport", "date", "game", "series", "kind", "prot", "ask", "ask_source", "hit", "pnl", "fee",
                 "sharp_matched", "p_sharp_novig", "sharp_minus_kalshi", "sharp_minus_yes_ask", "book_dispersion_std", "n_books", "fold", "p_ask",
                 "p_ask_recal", "p_sharp_blend", "p_xgb_cuda", "p_cat_gpu", "p_torch_resid", "p_ens", "ev_pred_xgb_reg", "model_edge",
                 "universe", "yes_ask_ref", "quote_time"]
    oo = []
    for d, lab in [(oosL, "recorded"), (oosF, "fade_close"), (oos6, "fade_t60")]:
        if len(d):
            x = d.copy(); x["universe"] = lab; oo.append(x)
    if oo:
        O = pd.concat(oo, ignore_index=True)
        O["date"] = O.date.astype(str)
        O[[c for c in keep_cols if c in O.columns]].to_parquet(os.path.join(args.out_dir, "batch12_oos_predictions.parquet"), index=False)
    cc = [c.assign(candidate=k) for k, c in combos.items() if len(c)]
    if cc:
        C = pd.concat(cc, ignore_index=True); C["date"] = C.date.astype(str)
        C.to_parquet(os.path.join(args.out_dir, "batch12_constructed_combos.parquet"), index=False)
    pd.DataFrame([{k: v for k, v in r.items() if k not in ("gate_checks", "all", "wf", "forward")}
                  | {f"{seg}_{k}": v for seg in ("all", "wf", "forward") for k, v in r[seg].items()}
                  | {f"gate_{k}": v for k, v in r["gate_checks"].items()} for r in results]).to_csv(
        os.path.join(args.out_dir, "batch12_stageB_candidates.csv"), index=False)

    for v in b9.AUDIT.values():
        if v.get("max_date"): assert pd.Timestamp(v["max_date"]) < CUTOFF
    assert audit["date_max"] < "2026-12-27"
    notes = [
        "LightGBM not imported. GPU models: XGBoost device=cuda (binary logistic with market-logit base_margin, plus squared-error regression of realized post-fee EV), CatBoost task_type=GPU, PyTorch residual MLP with market-logit offset.",
        "Real prices only: combo side_ask, legs_all recorded ask, real-ticket fill_price, or the recorded snapshot close side ask when no recorded leg price exists. fs_parlay_legs historical rows are sportsbook-translated/consensus prices, not Kalshi asks, and were not used as prices; fs_parlay_forward_legs has no Kalshi ticker for most rows and was not merged.",
        "NO-fade universe uses only recorded snapshot no_ask (close and ~T-60 quotes); coverage reported; no fabricated NO asks and no zero-spread assumption. Fade outcome = NO wins on that ticker (graded NO leg hit, or YES leg missed).",
        "Sharp features from the Batch 09 matcher on pre-extracted pregame sportsbook odds (Pinnacle absent in extract). For NO fades p_sharp_novig is the NO-side probability; sharp_minus_yes_ask = (1 - p_sharp_novig) - yes_ask_ref.",
        "Walk-forward is strictly chronological by event date with game-overlap purge. Strategy tests use walk-forward OOS rows only. Forward segment = date >= " + str(fwd_start.date()) + " and < 2026-12-27; WF segment = OOS rows before forward start.",
        "Combo prices are products of real leg asks plus Kalshi fee on the product: APPROXIMATION because combo quotes are not recorded. Combo legs are cross-game (distinct games), sampled per date with a fixed seed. Combo PnL is per $1 staked.",
        "Single/fade PnL is per contract: hit - ask - 0.07*ask*(1-ask).",
        "Monte Carlo: date-cluster bootstrap of REAL graded bets/combos with realized outcomes (no dummy trials). Flat = 1 unit per bet, ROI = total pnl / total staked. Quarter/eighth Kelly use the walk-forward ensemble probability, stake capped at 10% of bankroll, bankroll starts at 1. Combos: Kelly disabled (no joint model probability); flat only.",
        "Clustered t = min of game-clustered and date-clustered t of per-bet PnL. Bonferroni/BH across all predeclared candidates using the forward one-sided p (all-period p if forward p undefined).",
        "NCAAB is shadow-only and excluded from all candidate strategies.",
    ]
    rep = {
        "version": VERSION, "generated_local": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "script_sha256": script_sha,
        "batch09_lib_sha256": b9.sha256_file(b9.__file__), "env": env, "args": vars(args), "inputs": manifest,
        "holdout": {"cutoff": "2026-12-27", "leg_audit": audit, "snapshot_audit": sinfo, "batch09_audit": b9.AUDIT},
        "universe": {"partitions": part_desc, "no_fade_coverage": cov, "sharp_coverage": sharp_cov,
                     "ask_sources": {str(k): int(v) for k, v in L.ask_source.value_counts().items()}},
        "stageA": {"features": b9.sanitize(FEATS), "folds_legs": foldsL, "folds_fade_close": foldsF, "folds_fade_t60": folds6,
                   "oos_legs": int(len(oosL)), "oos_fade_close": int(len(oosF)), "oos_fade_t60": int(len(oos6)), "slices": slices},
        "stageB": {"n_tests": n_tests, "status_counts": status_counts, "promoted": promoted, "candidates": results,
                   "forward_start": str(fwd_start.date())},
        "stageC": {"mc_trials_total": int(trials_total), "mc_trials_target": int(target), "dummy_trials": 0, "sets": mc_rows},
        "gate": GATE, "notes": notes, "runtime_sec": round(time.time() - T0, 1),
    }
    b9.jdump(rep, os.path.join(args.out_dir, "batch12_nonfav_no_value_report.json"))
    write_md(rep, os.path.join(args.out_dir, "batch12_nonfav_no_value_report.md"))
    with open(os.path.join(args.out_dir, "batch12.done"), "w") as f:
        f.write("ok\n")
    log("DONE", status_counts, "mc", trials_total)
