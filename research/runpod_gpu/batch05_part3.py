

# ============================================================================= metrics & gate
def eval_subset(d, pred_col, price_col="ask", split="wf_oos"):
    d = d[np.isfinite(pd.to_numeric(d[price_col], errors="coerce").astype(float))]
    n = len(d)
    out = dict(split=split, n=int(n))
    if n == 0:
        return out
    y = d.hit.values.astype(float); p = d[pred_col].values.astype(float); a = d[price_col].values.astype(float)
    db = brier_vec(y, a) - brier_vec(y, p)
    dl = ll_vec(y, a) - ll_vec(y, p)
    ev = (y - a) / a
    gid = d.gid.astype(str).values; dt = pd.to_datetime(d.date).dt.strftime("%Y-%m-%d").values
    tb_g, ng = clustered_t(db, gid); tb_d, nd = clustered_t(db, dt)
    te_g, _ = clustered_t(ev, gid); te_d, _ = clustered_t(ev, dt)
    vals = [t for t in (tb_g, tb_d) if t is not None]
    tmin = min(vals) if len(vals) == 2 else None
    out.update(wins=int(y.sum()), losses=int(n - y.sum()), hit=r5(y.mean()), mean_pred=r5(p.mean()), mean_ask=r5(a.mean()),
               brier_pred=r5(np.mean(brier_vec(y, p))), brier_ask=r5(np.mean(brier_vec(y, a))), brier_delta=r5(db.mean()),
               ll_delta=r5(dl.mean()), ev_per_dollar=r5(ev.mean()), pnl_per_contract=r5((y - a).mean()),
               t_brier_game=r5(tb_g), t_brier_date=r5(tb_d), t_brier_min=r5(tmin), t_ev_game=r5(te_g), t_ev_date=r5(te_d),
               n_games=int(ng), n_dates=int(nd), p_one_sided=r5(p_one_sided(tmin)) if tmin is not None else None)
    return out

def build_candidates(oos, fw, real):
    cands = []
    splits = {"wf_oos": oos, "forward": fw}
    if real is not None and len(real):
        for src, g in real.groupby("src"):
            splits["real_" + str(src)] = g
    def add(name, scope, fn, pred="p_ens"):
        entry = {}
        for sp, d in splits.items():
            if d is None or len(d) == 0:
                continue
            try:
                sub = fn(d, sp)
            except Exception:
                sub = d.iloc[0:0]
            pc = "price" if sp.startswith("real_") else "ask"
            entry[sp] = (sub, pred, pc)
        cands.append((name, scope, entry))
    S = lambda d: d.sport.astype(str)
    D = lambda d: d.side.astype(str).str.upper()
    B = lambda d: d.band.astype(str)
    add("ALL|ensemble_vs_ask", "ALL", lambda d, s: d)
    for fam in ("nn", "xgb", "cat"):
        add(f"ALL|{fam}_vs_ask", "ALL", lambda d, s: d, pred="p_" + fam)
    for sp_ in CORE:
        for sd_ in ("YES", "NO"):
            add(f"{sp_}|{sd_}|ensemble_vs_ask", sp_, lambda d, s, sp_=sp_, sd_=sd_: d[(S(d) == sp_) & (D(d) == sd_)])
    for b in BAND_NAMES[1:]:
        add(f"ALL|band {b}|ensemble_vs_ask", "ALL", lambda d, s, b=b: d[B(d) == b])
    for sp_ in CORE:
        for sd_ in ("YES", "NO"):
            add(f"{sp_}|{sd_}|band 0.80-0.85|ensemble_vs_ask", sp_,
                lambda d, s, sp_=sp_, sd_=sd_: d[(S(d) == sp_) & (D(d) == sd_) & (B(d) == "0.80-0.85")])
    for q in (10, 20, 30):
        add(f"FILTER|uncertainty_veto_drop_top{q}pct", "ALL", lambda d, s, q=q: d[d[f"keep_unc{q}"].astype(bool)])
        for sp_ in CORE:
            add(f"FILTER|{sp_}|uncertainty_veto_drop_top{q}pct", sp_,
                lambda d, s, q=q, sp_=sp_: d[d[f"keep_unc{q}"].astype(bool) & (S(d) == sp_)])
    add("FILTER|sport_side_band_floor_gap>=-0.01", "ALL", lambda d, s: d[d.floor_gap.values >= -0.01])
    add("FILTER|sport_side_band_floor_gap>=-0.02", "ALL", lambda d, s: d[d.floor_gap.values >= -0.02])
    nflnba = lambda d: ~((S(d).isin(["NFL", "NBA"])) & (D(d) == "NO") & (B(d) == "0.80-0.85"))
    add("FILTER|veto_NFL_NBA_NO_0.80-0.85", "ALL", lambda d, s: d[nflnba(d)])
    add("FILTER|veto_NFL_NBA_NO_0.80-0.85+unc20", "ALL", lambda d, s: d[nflnba(d) & d["keep_unc20"].astype(bool)])
    def ff(d, s):
        if s.startswith("real_"):
            return pd.to_numeric(d.fill_over_fair_real, errors="coerce").values.astype(float)
        return pd.to_numeric(d.fill_over_fair, errors="coerce").values.astype(float)
    for f_ in (0.60, 0.70, 0.80):
        add(f"FILTER|fill_over_fair>={f_:.2f}", "ALL", lambda d, s, f_=f_: d[np.nan_to_num(ff(d, s), nan=0.0) >= f_])
    add("FILTER|uncapped_fills_baseline", "ALL", lambda d, s: d)
    add("FILTER|edge_ensemble_gt_price", "ALL",
        lambda d, s: d[d.p_ens.values > (d["price"] if s.startswith("real_") else d["ask"]).values.astype(float)])
    add("FILTER|disagreement_model_below_market", "ALL", lambda d, s: d[d.disagree.values < 0])
    return cands

def gate(rows):
    tested = [r for r in rows if r["splits"].get("forward", {}).get("p_one_sided") is not None]
    m = len(tested)
    ps = np.array([r["splits"]["forward"]["p_one_sided"] for r in tested], float)
    qs = bh_adjust(ps) if m else ps
    for r, p, q in zip(tested, ps, qs):
        r["splits"]["forward"]["bonf_p"] = r5(min(1.0, p * m))
        r["splits"]["forward"]["bh_q"] = r5(q)
    for r in rows:
        f = r["splits"].get("forward", {}); w = r["splits"].get("wf_oos", {})
        reasons = []
        fn = f.get("n", 0) or 0
        if fn < 50:
            reasons.append(f"forward_n {fn} < 50")
        if (f.get("wins", 0) or 0) < 3:
            reasons.append(f"forward_wins {f.get('wins', 0)} < 3")
        if (f.get("losses", 0) or 0) < 3:
            reasons.append(f"forward_losses {f.get('losses', 0)} < 3")
        wt = w.get("t_brier_min"); ft = f.get("t_brier_min")
        if wt is None or wt < 2.0:
            reasons.append(f"wf_oos min clustered t {wt} < 2.0")
        if ft is None or ft < 3.0:
            reasons.append(f"forward min clustered t {ft} < 3.0")
        bp = f.get("bonf_p"); bq = f.get("bh_q")
        if bp is None or bp >= 0.05:
            reasons.append(f"Bonferroni p {bp} >= 0.05")
        if bq is None or bq >= 0.05:
            reasons.append(f"BH q {bq} >= 0.05")
        if f.get("brier_delta") is None or f.get("brier_delta") <= 0:
            reasons.append("forward Brier delta <= 0")
        shadow = []
        if r["scope"] in SHADOW_SPORTS:
            shadow.append("NCAAB shadow-only")
        if not r.get("real_ask", True):
            shadow.append("synthetic baseline")
        passed = len(reasons) == 0
        if passed and not shadow:
            dec = "PROMOTE"
        elif shadow or fn == 0:
            dec = "SHADOW"
        else:
            dec = "REJECT"
        r["decision"] = dec
        r["gate_fail_reasons"] = reasons + shadow
    return rows

def fmt(x):
    if x is None:
        return "-"
    if isinstance(x, float):
        return f"{x:.4f}"
    return str(x)

def write_reports(report, out_dir):
    jp = os.path.join(out_dir, "batch05_deep_ensemble_veto_report.json")
    mp = os.path.join(out_dir, "batch05_deep_ensemble_veto_report.md")
    atomic_save_json(report, jp)
    L = []
    meta = report["meta"]
    L.append("# Runpod GPU Batch 05 - Deep Ensemble, Market-Disagreement & Real-Kalshi Veto Backtest")
    L.append("")
    L.append(f"Generated: {meta['finished_local']} | mode: {'SMOKE' if meta['smoke'] else 'FULL'} | device: {meta['env'].get('device')} | runtime {meta['runtime_s']} s")
    L.append("")
    L.append("Core 6 sports only (NBA, NFL, NHL, NCAAB [shadow-only], NCAAF, MLB). Research only; safe exported inputs only.")
    L.append("")
    L.append("## Hardened promotion gate")
    L.append("")
    L.append("PROMOTE only if ALL hold: forward n >= 50 AND forward wins >= 3 AND forward losses >= 3; wf_oos min(game,date)-clustered t >= 2.0; "
             "forward min(game,date)-clustered t >= 3.0; Bonferroni p < 0.05; BH q < 0.05; forward Brier delta > 0; not NCAAB; real market asks only.")
    L.append("")
    dec = report["decision_counts"]
    L.append(f"Candidates evaluated: {len(report['candidates'])}; PROMOTE: {dec.get('PROMOTE', 0)}; SHADOW: {dec.get('SHADOW', 0)}; REJECT: {dec.get('REJECT', 0)}")
    L.append("")
    hdr = "| candidate | split | n | wins | losses | hit | mean pred | mean ask | Brier d vs ask | LL d vs ask | EV/$ | t Brier (game) | t Brier (date) | t min | Bonf p | BH q | decision |"
    sep = "|" + "---|" * 17
    def row(c, sp, m):
        return (f"| {c['candidate']} | {sp} | {fmt(m.get('n'))} | {fmt(m.get('wins'))} | {fmt(m.get('losses'))} | {fmt(m.get('hit'))} | "
                f"{fmt(m.get('mean_pred'))} | {fmt(m.get('mean_ask'))} | {fmt(m.get('brier_delta'))} | {fmt(m.get('ll_delta'))} | "
                f"{fmt(m.get('ev_per_dollar'))} | {fmt(m.get('t_brier_game'))} | {fmt(m.get('t_brier_date'))} | {fmt(m.get('t_brier_min'))} | "
                f"{fmt(m.get('bonf_p'))} | {fmt(m.get('bh_q'))} | {c['decision']} |")
    prom = [c for c in report["candidates"] if c["decision"] == "PROMOTE"]
    L.append("### Promoted candidates")
    L.append("")
    if prom:
        L.append(hdr); L.append(sep)
        for c in prom:
            for sp in ("wf_oos", "forward"):
                if sp in c["splits"]:
                    L.append(row(c, sp, c["splits"][sp]))
    else:
        L.append("None.")
    L.append("")
    L.append("## All candidates")
    L.append("")
    L.append(hdr); L.append(sep)
    for c in report["candidates"]:
        for sp, m in c["splits"].items():
            L.append(row(c, sp, m))
    L.append("")
    L.append("## Stage A ensemble summary")
    L.append("")
    L.append(json.dumps(report["stage_a"], indent=1, default=str))
    L.append("")
    L.append("## Stage B real-Kalshi coverage")
    L.append("")
    L.append(json.dumps(report["stage_b"], indent=1, default=str))
    L.append("")
    L.append("## Caveats")
    L.append("")
    for c in report["caveats"]:
        L.append(f"- {c}")
    tmp = mp + ".tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(L) + "\n")
    os.replace(tmp, mp)
    return jp, mp

# ============================================================================= main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--force", action="store_true", help="ignore checkpoints")
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = a.out_dir or os.path.join(here, "batch05_smoke_out" if a.smoke else "batch05_out")
    ckpt = os.path.join(out_dir, "ckpt"); os.makedirs(ckpt, exist_ok=True)
    CFG["smoke"] = a.smoke
    try:
        import torch
        cuda = torch.cuda.is_available() and not a.cpu
        env = dict(torch=torch.__version__, cuda=cuda, device_name=torch.cuda.get_device_name(0) if cuda else "cpu")
    except Exception as e:
        cuda = False; env = dict(torch_error=str(e))
    CFG["gpu"] = cuda; CFG["device"] = "cuda" if cuda else "cpu"
    env["device"] = CFG["device"]
    if a.smoke:
        CFG.update(n_estimators=150, es=20, nn_epochs=3, nn_width=128, batch=4096)
    import xgboost, catboost
    env.update(xgboost=xgboost.__version__, catboost=catboost.__version__, pandas=pd.__version__)
    log("Batch 05 start |", "SMOKE" if a.smoke else "FULL", "|", env)
    paths, missing = resolve_inputs(a.data_dir)
    log("inputs:", paths, "missing:", missing)
    for k in REQUIRED:
        if k not in paths:
            raise RuntimeError(f"missing required input {k}")
    status = {}
    hist, fwd, aux, train_all = prepare(paths, a.smoke)
    cols = feature_cols(train_all)
    log(f"history {len(hist)} aux {len(aux)} forward {len(fwd)} features {len(cols)}")
    log("p_model sources (history):", hist.p_model_src.value_counts().to_dict(), "| forward:", fwd.p_model_src.value_counts().to_dict())
    oos, fw, folds = stage_a(train_all, fwd, cols, ckpt, a.smoke, a.force)
    status["A"] = f"ok oos={len(oos)} forward={len(fw)}"
    log("Stage A done:", status["A"])
    oos = attach_floor_gap_wf(oos, train_all, folds)
    thr = unc_thresholds(oos, folds)
    oos = apply_unc_wf(oos, thr)
    fw, floors = attach_floor_gap_final(fw, train_all, fwd)
    fw = apply_unc_final(fw, oos)
    real = pd.DataFrame()
    try:
        R = load_real_kalshi(paths)
        log(f"real Kalshi legs (deduped, settled, core sports): {len(R)}",
            R.groupby(["src", "sport"]).size().to_dict() if len(R) else {})
        real = score_real_with_final(R, train_all, fwd, cols, ckpt, a.force)
        if len(real):
            real, _ = attach_floor_gap_final(real, train_all, fwd)
            real = apply_unc_final(real, oos)
        status["B"] = f"ok real={len(real)}"
    except Exception as e:
        traceback.print_exc(); status["B"] = f"FAILED {e}"
    log("Stage B done:", status["B"])
    cands = build_candidates(oos, fw, real)
    rows = []
    for name, scope, entry in cands:
        splits = {}
        for sp, (sub, pc, prc) in entry.items():
            splits[sp] = eval_subset(sub, pc, prc, sp)
        rows.append(dict(candidate=name, scope=scope, real_ask=True, splits=splits))
    rows = gate(rows)
    dec = pd.Series([r["decision"] for r in rows]).value_counts().to_dict() if rows else {}
    def ens_summary(d, name):
        if d is None or len(d) == 0:
            return {}
        price = "price" if name.startswith("real") else "ask"
        o = {"n": int(len(d))}
        for pc in ["p_ens", "p_nn", "p_xgb", "p_cat"]:
            o[pc] = eval_subset(d, pc, price, name)
        o["mean_unc_all"] = r5(d.unc_all.mean())
        try:
            t = pd.qcut(d.unc_all, 3, labels=["low", "mid", "high"], duplicates="drop")
            o["by_unc_tercile"] = {str(k): dict(n=int(len(g)), brier_delta=r5((brier_vec(g.hit, g[price]) - brier_vec(g.hit, g.p_ens)).mean()),
                                               hit=r5(g.hit.mean()), price=r5(g[price].mean())) for k, g in d.groupby(t, observed=True)}
        except Exception:
            pass
        return o
    stage_a_info = dict(features=cols, folds=[f[0] for f in folds], wf_oos=ens_summary(oos, "wf_oos"),
                        forward=ens_summary(fw, "forward"),
                        p_model_sources_history=hist.p_model_src.value_counts().to_dict(),
                        p_model_sources_forward=fwd.p_model_src.value_counts().to_dict(),
                        rows=dict(history=int(len(hist)), aux_mlb_ncaaf=int(len(aux)), forward=int(len(fwd))))
    sb = {}
    if len(real):
        for src, g in real.groupby("src"):
            sb[str(src)] = dict(ensemble=ens_summary(g, "real"), by_sport=g.sport.astype(str).value_counts().to_dict(),
                                fill_over_fair_quantiles={str(q): r5(g.fill_over_fair_real.quantile(q)) for q in (0.01, 0.05, 0.1, 0.5)},
                                fair_ref_coverage=r5(g.fair_ref.notna().mean()), model_coverage=r5(g.p_model.notna().mean()))
    sb["floor_gaps_final_model"] = {f"{k[0]}|{k[1]}|{k[2]}": r5(v) for k, v in floors.items()}
    sb["unc_thresholds_by_fold"] = thr
    caveats = [
        "Walk-forward folds are expanding quarterly windows with zero gid overlap between train and test; the final model trains on all history before the forward holdout start.",
        "MLB/NCAAF afl1 inputs have no market ask (p0 is a model probability); they are auxiliary training rows only and never enter evaluation or promotion.",
        "NBA base model probability = normal model from provided prior f_mean/f_sd (fallback strictly past-only backfill); NFL/NHL = mean of scored walk-forward model columns; NCAAB/forward = f_p_model.",
        "Real Kalshi legs are deduplicated per source by ticker+side; loss_autopsy 'ask' is treated as the fill price; fair reference = closing price, else cal_p, else model_p.",
        "fill/fair on historical/forward legs uses ask/fair (fair == ask for ~99% of forward Kalshi rows).",
        "Uncertainty veto thresholds come from strictly earlier OOS folds (forward/real thresholds from all wf OOS).",
        "NCAAB candidates are shadow-only and never promoted.",
    ]
    report = dict(meta=dict(smoke=a.smoke, env=env, inputs=paths, missing_inputs=missing, runtime_s=round(time.time() - T0, 1),
                            finished_local=time.strftime("%Y-%m-%d %H:%M:%S %Z"), status=status),
                  decision_counts=dec, candidates=rows, stage_a=stage_a_info, stage_b=sb, caveats=caveats)
    jp, mp = write_reports(report, out_dir)
    log(f"reports written: {jp} {mp}; candidates {len(rows)}; decisions {dec}; status {status}")
    if any("FAILED" in str(v) for v in status.values()) or not rows:
        log("DONE with failures"); return 1
    log("DONE"); return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(1)
