
# =============================================================================
# Stage C: predeclared strategies (<= 35), real asks, fee 0.07*P*(1-P)
# =============================================================================
def strategies_def():
    S = []
    def add(name, desc, fn):
        S.append({"name": name, "desc": desc, "fn": fn})
    inj = lambda d: d.shock_type == "injury"
    bk = lambda d: d.shock_type == "book"
    fp = lambda d: d.is_first_post == 1
    team = lambda d: d.kind.isin(["moneyline", "spread"])
    stale1 = lambda d: (d.has_pre == 1) & (d.kalshi_move_since_pre < 0.01)
    stale2 = lambda d: (d.has_pre == 1) & (d.kalshi_move_since_pre < 0.02)
    add("I01_inj_first_team_ml", "Injury flip: beneficiary side of team ML at first post-flip snapshot", lambda d: inj(d) & fp(d) & (d.kind == "moneyline"))
    add("I02_inj_first_team_spread", "Injury flip: beneficiary side of team spreads at first post-flip snapshot", lambda d: inj(d) & fp(d) & (d.kind == "spread"))
    add("I03_inj_first_total", "Injury flip: totals (under after downgrade / over after upgrade) at first post-flip snapshot", lambda d: inj(d) & fp(d) & (d.kind == "total"))
    add("I04_inj_first_teammate_props", "Injury flip: teammate prop spillover/fade at first post-flip snapshot", lambda d: inj(d) & fp(d) & (d.role == "teammate_prop"))
    add("I05_inj_first_own_props", "Injury flip: injured player's own props (fade after downgrade) at first post-flip snapshot", lambda d: inj(d) & fp(d) & (d.role == "own_prop"))
    add("I06_inj_first_team_stale1", "Injury flip team ML/spread, first post-flip, Kalshi moved <1c since pre-flip", lambda d: inj(d) & fp(d) & team(d) & stale1(d))
    add("I07_inj_first_team_stale2", "Injury flip team ML/spread, first post-flip, Kalshi moved <2c since pre-flip", lambda d: inj(d) & fp(d) & team(d) & stale2(d))
    add("I08_inj_first_props_stale1", "Injury flip props, first post-flip, Kalshi moved <1c since pre-flip", lambda d: inj(d) & fp(d) & (d.kind == "prop") & stale1(d))
    add("I09_inj_first_props_stale2", "Injury flip props, first post-flip, Kalshi moved <2c since pre-flip", lambda d: inj(d) & fp(d) & (d.kind == "prop") & stale2(d))
    add("I10_inj_neg_top2_team", "Negative injury shock to top-2 player: team ML/spread beneficiary, first post-flip", lambda d: inj(d) & fp(d) & team(d) & (d.direction == "neg") & (d.top2 == 1))
    add("I11_inj_neg_top2_team_stale2", "Negative top-2 shock team ML/spread, first post-flip, stale <2c", lambda d: inj(d) & fp(d) & team(d) & (d.direction == "neg") & (d.top2 == 1) & stale2(d))
    add("I12_inj_neg_top4_teammate_props", "Negative top-4 shock: teammate props YES (spillover), first post-flip", lambda d: inj(d) & fp(d) & (d.role == "teammate_prop") & (d.direction == "neg") & (d.top4 == 1))
    add("I13_inj_neg_to_out_team", "Downgrade to OUT: team ML/spread beneficiary, first post-flip", lambda d: inj(d) & fp(d) & team(d) & (d.new_status == "Out"))
    add("I14_inj_pos_team", "Positive shock (upgrade/return): team ML/spread beneficiary, first post-flip", lambda d: inj(d) & fp(d) & team(d) & (d.direction == "pos"))
    add("I15_inj_pos_top2_team", "Positive top-2 shock: team ML/spread beneficiary, first post-flip", lambda d: inj(d) & fp(d) & team(d) & (d.direction == "pos") & (d.top2 == 1))
    add("I16_inj_team_latency_le30", "Injury flip team ML/spread, post-flip snapshots within 30 min of flip", lambda d: inj(d) & team(d) & (d.latency_min <= 30))
    add("I17_inj_team_latency_30_120", "Injury flip team ML/spread, post-flip snapshots 30-120 min after flip", lambda d: inj(d) & team(d) & (d.latency_min > 30) & (d.latency_min <= 120))
    add("I18_inj_all_post_team_stale2", "Injury flip team ML/spread, any post-flip snapshot with Kalshi moved <2c since pre-flip", lambda d: inj(d) & team(d) & stale2(d))
    add("I19_inj_neg_top2_total_under", "Negative top-2 shock: totals NO (under), first post-flip", lambda d: inj(d) & fp(d) & (d.kind == "total") & (d.direction == "neg") & (d.top2 == 1))
    add("B01_book_first_team", "Sportsbook h2h shock >=2c: beneficiary ML/spread at first post-shock snapshot", lambda d: bk(d) & fp(d) & team(d))
    add("B02_book_first_team_ge4", "Sportsbook h2h shock >=4c: beneficiary ML/spread at first post-shock snapshot", lambda d: bk(d) & fp(d) & team(d) & (d.book_jump_ge4 == 1))
    add("B03_book_first_team_stale1", "Sportsbook shock >=2c ML/spread, first post-shock, Kalshi moved <1c", lambda d: bk(d) & fp(d) & team(d) & stale1(d))
    add("B04_book_first_team_stale2", "Sportsbook shock >=2c ML/spread, first post-shock, Kalshi moved <2c", lambda d: bk(d) & fp(d) & team(d) & stale2(d))
    add("B05_book_first_props", "Sportsbook shock >=2c: props of both teams in shock direction, first post-shock", lambda d: bk(d) & fp(d) & (d.kind == "prop"))
    add("B06_book_first_props_stale2", "Sportsbook shock >=2c props, first post-shock, Kalshi moved <2c", lambda d: bk(d) & fp(d) & (d.kind == "prop") & stale2(d))
    add("B07_book_nba_team", "NBA sportsbook shock >=2c ML/spread, first post-shock", lambda d: bk(d) & fp(d) & team(d) & (d.sport == "NBA"))
    add("B08_book_nhl_team", "NHL sportsbook shock >=2c ML/spread, first post-shock", lambda d: bk(d) & fp(d) & team(d) & (d.sport == "NHL"))
    add("B09_book_nfl_team", "NFL sportsbook shock >=2c ML/spread, first post-shock", lambda d: bk(d) & fp(d) & team(d) & (d.sport == "NFL"))
    add("B10_book_ge4_team_stale2", "Sportsbook shock >=4c ML/spread, first post-shock, Kalshi moved <2c", lambda d: bk(d) & fp(d) & team(d) & (d.book_jump_ge4 == 1) & stale2(d))
    add("B11_book_all_post_team_stale1", "Sportsbook shock >=2c ML/spread, any post-shock snapshot, Kalshi moved <1c", lambda d: bk(d) & team(d) & stale1(d))
    add("B12_book_latency_le30_team", "Sportsbook shock >=2c ML/spread, post-shock snapshots within 30 min", lambda d: bk(d) & team(d) & (d.latency_min <= 30))
    add("M01_model_stale_prob", "Model-filtered: OOS stale-repricing ensemble prob >= 0.55, Kalshi moved <2c, first post-flip", lambda d: fp(d) & stale2(d) & (d.p_stale_ensemble >= 0.55))
    add("M02_model_settle_edge", "Model-filtered: OOS settlement ensemble exceeds entry ask + fee by >= 2c", lambda d: fp(d) & (d.p_settle_ensemble >= d.entry_ask + d.fee + 0.02))
    add("M03_model_settle_edge_stale2", "Model-filtered: settlement ensemble edge >= 2c and Kalshi moved <2c since pre-flip", lambda d: fp(d) & stale2(d) & (d.p_settle_ensemble >= d.entry_ask + d.fee + 0.02))
    add("M04_model_inj_team_edge", "Model-filtered injury team ML/spread: settlement ensemble edge >= 1c, first post-flip", lambda d: inj(d) & fp(d) & team(d) & (d.p_settle_ensemble >= d.entry_ask + d.fee + 0.01))
    assert len(S) <= 35
    return S

def dedupe(d):
    # one bet per ticker per snapshot per side (multiple flips can hit the same quote)
    return d.sort_values(["date", "snap_ns"]).drop_duplicates(["ticker", "snap_ns", "side"])

def summarize(d, forward_start):
    out = {}
    for seg, dd in (("all", d), ("wf", d[d.date < forward_start]), ("forward", d[d.date >= forward_start])):
        n = len(dd)
        r = {"n": int(n)}
        if n:
            r["wins"] = int((dd.pnl > 0).sum()); r["losses"] = int((dd.pnl <= 0).sum())
            r["mean_price"] = float(dd.price.mean()); r["mean_cost_allin"] = float(dd.cost_allin.mean())
            r["ev_per_contract"] = float(dd.pnl.mean())
            r["ev_maker_fee"] = float(dd.pnl_maker.mean())
            r["mean_clv"] = float(dd.clv.mean())
            r["roi_on_cost"] = float(dd.pnl.sum() / dd.cost_allin.sum())
            t, df = min_cluster_t(dd.pnl.values, dd.game.values, dd.date.values)
            tg, _ = clustered_t(dd.pnl.values, dd.game.values); td, _ = clustered_t(dd.pnl.values, dd.date.values)
            r.update({"t_game": tg, "t_date": td, "t_min_cluster": t, "p_one_sided": p_one_sided(t, df),
                      "n_games": int(dd.game.nunique()), "n_dates": int(dd.date.nunique()), "hit_rate": float(dd.win.mean())})
            eq = np.cumsum(dd.sort_values(["date", "game"], kind="mergesort").pnl.values)
            r["max_drawdown"] = float(np.max(np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])))
        out[seg] = r
    return out

def evaluate(E, forward_start):
    SDEF = strategies_def()
    results = []
    base = E[E.graded]
    for S in SDEF:
        mask = S["fn"](E)
        d = dedupe(E[mask & E.graded])
        model = S["name"].startswith("M")
        if model:
            d = d[d.fold.notna()]
        rec = {"name": S["name"], "desc": S["desc"], "pricing": "REAL_KALSHI_ASK", "uses_model": model,
               "summary": summarize(d, forward_start) if len(d) else {"all": {"n": 0}, "wf": {"n": 0}, "forward": {"n": 0}}}
        fs = {}
        for mult, lab in ((0.25, "maker_0.0175"), (1.0, "taker_0.07"), (1.5, "fee_x1.5")):
            if len(d):
                pnl = d.hit - d.entry_ask - mult * d.fee
                fs[lab] = {"ev_all": float(pnl.mean()), "ev_forward": float(pnl[d.date >= forward_start].mean()) if (d.date >= forward_start).any() else None}
        rec["fee_sensitivity"] = fs
        rec["ncaab_share"] = float((d.sport == "NCAAB").mean()) if len(d) else 0.0
        rec["sports"] = d.sport.value_counts().to_dict() if len(d) else {}
        rec["_rows"] = d
        results.append(rec)
    m = len(results)
    pv = [r["summary"].get("forward", {}).get("p_one_sided", np.nan) for r in results]
    q = bh(pv)
    for r, p, qq in zip(results, pv, q):
        r["forward_p"] = p
        r["bonferroni_p"] = min(1.0, p * m) if np.isfinite(p) else np.nan
        r["bh_q"] = qq
        fw = r["summary"].get("forward", {}); wf = r["summary"].get("wf", {})
        ok = (fw.get("n", 0) >= 50 and fw.get("wins", 0) >= 3 and fw.get("losses", 0) >= 3
              and np.nan_to_num(wf.get("t_min_cluster", np.nan), nan=-99) >= 2.0 and np.nan_to_num(fw.get("t_min_cluster", np.nan), nan=-99) >= 3.0
              and np.nan_to_num(r["bonferroni_p"], nan=1) < 0.05 and np.nan_to_num(qq, nan=1) < 0.05
              and fw.get("ev_per_contract", -1) > 0 and r["summary"].get("all", {}).get("ev_per_contract", -1) > 0
              and r["pricing"] == "REAL_KALSHI_ASK" and r["ncaab_share"] < 0.5)
        r["status"] = "PROMOTE" if ok else ("PAPER_LEAD" if fw.get("n", 0) >= 10 and fw.get("ev_per_contract", -1) > 0 else "REJECT")
    return results

def mc_stage(results, device, trials_total):
    """GPU date-cluster bootstrap + date-order drawdown permutations on real settled bets."""
    import torch
    gen = torch.Generator(device=device).manual_seed(1919)
    active = [r for r in results if len(r["_rows"]) >= 3]
    out = {"requested_trials": int(trials_total), "device": str(device), "strategies": []}
    done = 0
    if not active:
        out["trials_completed"] = 0
        return out
    per = int(math.ceil(trials_total / len(active)))
    for r in active:
        d = r["_rows"]
        pnl = torch.tensor(d.pnl.values, dtype=torch.float32, device=device)
        n = len(d)
        codes, uniq = pd.factorize(d.date.values)
        Gd = len(uniq)
        idx_lists = [np.where(codes == g)[0] for g in range(Gd)]
        maxc = max(len(x) for x in idx_lists)
        pad = np.full((Gd, maxc), -1)
        for g, x in enumerate(idx_lists):
            pad[g, :len(x)] = x
        padt = torch.tensor(pad, dtype=torch.long, device=device)
        B = max(1000, per // max(1, n))
        B = min(B, 400000)
        means = []
        chunk = max(1, int(2e7 // max(1, Gd * maxc)))
        for s0 in range(0, B, chunk):
            bb = min(chunk, B - s0)
            pick = torch.randint(0, Gd, (bb, Gd), generator=gen, device=device)
            ii = padt[pick].reshape(bb, -1)
            valid = ii >= 0
            vals = pnl[ii.clamp(min=0)] * valid
            means.append(vals.sum(1) / valid.sum(1).clamp(min=1))
            done += bb * n
        means = torch.cat(means)
        sd = float(means.std())
        rec = {"name": r["name"], "n_bets": int(n), "n_date_clusters": int(Gd), "bootstrap_reps": int(len(means)),
               "boot_mean": float(means.mean()), "boot_sd": sd,
               "boot_p05": float(torch.quantile(means, 0.05)), "boot_p95": float(torch.quantile(means, 0.95)),
               "boot_prob_ev_positive": float((means > 0).float().mean()),
               "boot_t": float(means.mean() / sd) if sd > 0 else None}
        P = min(2000, max(200, B // 10))
        order = torch.argsort(torch.rand((P, Gd), generator=gen, device=device), dim=1)
        sums = torch.tensor([float(pnl[torch.tensor(x, device=device)].sum()) for x in idx_lists], device=device)
        cs = torch.cumsum(sums[order], dim=1)
        peak = torch.cummax(torch.cat([torch.zeros(P, 1, device=device), cs], dim=1), dim=1).values[:, 1:]
        dd_ = (peak - cs).max(dim=1).values
        rec["perm_drawdown_median"] = float(dd_.median()); rec["perm_drawdown_p95"] = float(torch.quantile(dd_, 0.95))
        done += P * n
        fee = torch.tensor(d.fee.values, dtype=torch.float32, device=device)
        rec["boot_mean_maker_fee"] = float(means.mean() + 0.75 * fee.mean())
        out["strategies"].append(rec)
    if done < trials_total and active:
        r = max(active, key=lambda r: len(r["_rows"]))
        d = r["_rows"]
        pnl = torch.tensor(d.pnl.values, dtype=torch.float32, device=device)
        n = len(d)
        reps = int(math.ceil((trials_total - done) / n))
        chunk = max(1, int(2e7 // n))
        acc = 0.0; cnt = 0
        for s0 in range(0, reps, chunk):
            bb = min(chunk, reps - s0)
            ii = torch.randint(0, n, (bb, n), generator=gen, device=device)
            acc += float(pnl[ii].mean(1).sum()); cnt += bb
            done += bb * n
        out["topup"] = {"strategy": r["name"], "reps": cnt, "mean_of_means": acc / max(cnt, 1)}
    out["trials_completed"] = int(done)
    return out

def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        if not np.isfinite(float(x)):
            return "-"
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)

def _row(name, r):
    return (f"| {name} | {r.get('n_settled', 0)} | {r.get('n_games', 0)} | {fmt(r.get('mean_entry_ask'))} | {fmt(r.get('mean_kalshi_move_since_pre'))} | "
            f"{fmt(r.get('mean_clv_final_mid_minus_ask'))} | {fmt(r.get('hit'))} | {fmt(r.get('ev_after_fee'))} | {fmt(r.get('t_min_cluster'), 2)} |")

HDR = "| slice | n settled | games | mean ask | Kalshi move since pre | CLV (final mid - ask) | hit | EV after fee | t_min |\n|---|---|---|---|---|---|---|---|---|"

def write_md(rep, path):
    L = []
    L.append(f"# Batch 19 — Pregame injury-flip information arrival, Kalshi repricing latency & stale-quote execution ({rep['version']})")
    L.append("")
    L.append(f"Generated {rep['generated_pt']} PT. GPU: {rep['gpu']}. Smoke: {rep['smoke']}. Runtime {rep['runtime_s']:.1f} s.")
    L.append(f"Script SHA-256: {rep['script_sha256']}")
    L.append(f"Date range: {rep['date_range']}. Cutoff OK (all < 2026-12-27): {rep['cutoff_ok']}. Forward start: {rep['forward_start']}.")
    L.append("")
    L.append(f"**Result: {rep['n_promoted']} promoted, {rep['n_paper']} paper leads, {rep['n_reject']} rejected** across {len(rep['strategies'])} predeclared strategies. MC trials completed: {rep['monte_carlo'].get('trials_completed')}.")
    L.append("")
    L.append("## Flip reconstruction & anti-lookahead")
    for k, v in rep["coverage"].items():
        L.append(f"- {k}: {json.dumps(v, default=str)}")
    L.append("")
    for tag in ("injury", "book"):
        A = rep["stage_a"].get(tag, {})
        L.append(f"## Stage A — {tag} shocks: latency, CLV, realized EV (beneficiary side, real asks)")
        if A.get("empty"):
            L.append("- no events"); L.append(""); continue
        L.append(HDR)
        L.append(_row("first post-flip snapshot", A["first_post_flip_all"]))
        L.append(_row("all post-flip snapshots", A["all_post_flip_snapshots"]))
        for b, r in A["latency_curve_all_post_snapshots"].items():
            L.append(_row(f"latency {b} (all post)", r))
        for b, r in A["latency_curve_first_post_snapshot"].items():
            L.append(_row(f"first post, latency {b}", r))
        for grp in ("first_post_by_role", "first_post_by_kind", "first_post_by_direction", "first_post_by_importance", "first_post_by_transition",
                    "first_post_by_sport", "stale_filter_first_post", "stale_filter_all_post_snapshots"):
            if grp in A:
                for k, r in A[grp].items():
                    L.append(_row(f"{grp}: {k}", r))
        if "first_post_ge4c" in A:
            L.append(_row("first post, book jump >= 4c", A["first_post_ge4c"]))
        L.append("")
        L.append(f"Reprice path (mean beneficiary mid change from pre-flip quote by latency bucket): {json.dumps(A['reprice_path_mid_change_from_pre'])}")
        L.append("")
    L.append("## Stage B — walk-forward GPU models (OOS)")
    for nm, r in rep["stage_b"].items():
        L.append(f"- {nm}: " + ", ".join(f"{k}={fmt(v) if not isinstance(v, (bool, int)) else v}" for k, v in r.items()))
    L.append("")
    L.append("## Stage C — strategies (real Kalshi asks, taker fee 0.07*P*(1-P))")
    L.append("| strategy | status | n all | EV all | CLV all | n fwd | wins/losses fwd | EV fwd | EV fwd maker fee | t_min wf | t_min fwd | bonf p | BH q |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in rep["strategies"]:
        a = s["summary"].get("all", {}); w = s["summary"].get("wf", {}); f = s["summary"].get("forward", {})
        mk = s.get("fee_sensitivity", {}).get("maker_0.0175", {}).get("ev_forward")
        L.append(f"| {s['name']} | {s['status']} | {a.get('n', 0)} | {fmt(a.get('ev_per_contract'))} | {fmt(a.get('mean_clv'))} | {f.get('n', 0)} | {f.get('wins', 0)}/{f.get('losses', 0)} | "
                 f"{fmt(f.get('ev_per_contract'))} | {fmt(mk)} | {fmt(w.get('t_min_cluster'), 2)} | {fmt(f.get('t_min_cluster'), 2)} | {fmt(s.get('bonferroni_p'))} | {fmt(s.get('bh_q'))} |")
    L.append("")
    L.append("## Monte Carlo (GPU date-cluster bootstrap of real settled bets)")
    for r in rep["monte_carlo"].get("strategies", []):
        L.append(f"- {r['name']}: n={r['n_bets']} boot_mean={fmt(r['boot_mean'])} p05={fmt(r['boot_p05'])} p95={fmt(r['boot_p95'])} P(EV>0)={fmt(r['boot_prob_ev_positive'], 3)} dd_p95={fmt(r['perm_drawdown_p95'], 3)}")
    L.append("")
    L.append("## Notes")
    for n in rep["notes"]:
        L.append(f"- {n}")
    open(path, "w").write("\n".join(L) + "\n")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch19/data")
    ap.add_argument("--out-dir", default="/root/batch19/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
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
    cov = {}
    W, info = load_quote_panel(dd)
    log("panel", json.dumps(info, default=str)[:600])
    boxes = load_boxes(dd)
    boxidx = BoxIndex(boxes)
    scores = load_nfl_scores(dd, load_scores(dd))
    graded = load_graded(dd)
    T = W.drop_duplicates("ticker")[["ticker", "series", "sport", "kind", "date", "teams", "subj", "thr", "sel_team"]]
    G = grade_tickers(T, dd, boxes, boxidx, scores, graded)
    cov["tickers"] = int(len(G)); cov["graded_tickers"] = int(G.yes_hit.notna().sum()); cov["void_tickers"] = int(G.void.fillna(False).astype(bool).sum())
    log("graded", cov["graded_tickers"], "of", cov["tickers"])
    P = build_player_hist(boxes)
    mapper = PropMapper(boxes)
    FI = injury_flips(dd, W, P, cov)
    log("injury flips", len(FI))
    FB, BS, ev2book = book_shocks(dd, W, cov)
    log("book shocks", len(FB))
    EI = build_events(W, FI, G, mapper, BS, ev2book, cov, "injury")
    log("injury event rows", len(EI))
    EB = build_events(W, FB, G, mapper, BS, ev2book, cov, "book")
    log("book event rows", len(EB))
    E = pd.concat([x for x in (EI, EB) if x is not None and len(x)], ignore_index=True)
    E = prep(E)
    assert (E.flip_ns <= E.snap_ns).all() and (E.snap_ns < E.tip_ns).all()
    assert (E.date < CUTOFF).all()
    cov["event_rows_total"] = int(len(E)); cov["event_rows_settled"] = int(E.graded.sum())
    cov["event_date_min"] = str(E.date.min()); cov["event_date_max"] = str(E.date.max())
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log("device", device, gpu_name, "smoke" if args.smoke else "full")
    A = {"injury": stage_a(EI, "injury"), "book": stage_a(EB, "book")}
    log("stage A done")
    EO, folds = walk_forward(E, device, gpu, smoke=args.smoke)
    log("walk-forward done", len(folds))
    B = stage_b_metrics(EO)
    results = evaluate(EO, args.forward_start)
    trials = 300000 if args.smoke else max(args.mc_trials, 5000000)
    mc = mc_stage(results, device, trials)
    log("MC trials", mc.get("trials_completed"))
    statuses = [r["status"] for r in results]
    flip_counts = {k: v for k, v in cov.items() if "flip" in k or "shock" in k or "transition" in k}
    rep = {
        "version": VERSION, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "generated_pt": pd.Timestamp.now(tz="America/Los_Angeles").strftime("%Y-%m-%d %H:%M"),
        "script_sha256": sha256(os.path.abspath(__file__)), "gpu": gpu_name, "smoke": bool(args.smoke),
        "date_range": f"{E.date.min()} .. {E.date.max()}", "cutoff_ok": bool((E.date < CUTOFF).all() and (W.date < CUTOFF).all()),
        "forward_start": args.forward_start, "inputs": inputs, "universe": info, "coverage": cov, "flip_counts": flip_counts,
        "features": FEATS, "latency_buckets": [b for _, _, b in LAT_BUCKETS],
        "thresholds": {"book_shock_min_jump": 0.02, "book_shock_big_jump": 0.04, "book_shock_max_gap_h": 6.0, "injury_flip_max_hours_to_tip": 36,
                       "stale_filters_c": [1, 2], "taker_fee": "0.07*P*(1-P)", "maker_fee_sensitivity": "0.0175*P*(1-P)"},
        "stage_a": A, "folds": folds, "stage_b": B,
        "strategies": [{k: v for k, v in r.items() if k != "_rows"} for r in results],
        "monte_carlo": mc,
        "gate": {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0, "forward_clustered_t_min": 3.0,
                 "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fee": True, "real_tradable_asks_only": True, "ncaab_never_promote": True},
        "n_promoted": statuses.count("PROMOTE"), "n_paper": sum(1 for s in statuses if s.startswith("PAPER")), "n_reject": statuses.count("REJECT"),
        "notes": [
            "Injury flips: consecutive ESPN NBA injury snapshots (statuses Out / Day-To-Day / Suspension; unlisted = Healthy). Flip time = timestamp of the snapshot in which the new status is first observed (conservative; the true news time lies between the previous and current snapshot). Only flips strictly before tipoff of the team's next game (<= 36h ahead) and before 2026-12-27 00:00 PT are used.",
            "Negative shock = severity increase (Healthy->Day-To-Day/Out, Day-To-Day->Out); positive shock = severity decrease (Out->Day-To-Day/Healthy, Day-To-Day->Healthy).",
            "Player importance rank/share from the team's last 15 games strictly before game date.",
            "Beneficiary side: negative shock -> opponent ML/spread YES, hurt-team ML/spread NO, totals NO, hurt player's own props NO, teammate props YES; positive shock reversed. Sportsbook shock: team whose consensus no-vig h2h prob rose is the beneficiary.",
            "Sportsbook shocks: consecutive per-event sportsbook snapshots (gap <= 6h) with |consensus no-vig home h2h prob change| >= 2c; NBA/NHL/NFL mapped by team codes (NCAAB not mapped).",
            "Kalshi snapshot time = game_start_utc - minutes_to_tip. Decision snapshot = first Kalshi snapshot at or after the flip timestamp and before tip; pre-flip quote = last Kalshi snapshot strictly before the flip.",
            "Anti-lookahead asserted in UTC nanoseconds: flip_ts <= decision_ts < tipoff and pre_snapshot_ts < flip_ts on 100% of rows.",
            "CLV = final pregame beneficiary-side mid - entry ask. Realized EV = settlement - ask - 0.07*P*(1-P); maker fee 0.0175*P*(1-P) reported as sensitivity only.",
            "Voided contracts (player DNP) excluded from settlement EV.",
            "Walk-forward expanding date blocks; model strategies evaluated only on out-of-sample folds. Settlement models anchored on logit(entry_ask); stale-repricing models use zero baseline.",
            "Monte Carlo = GPU date-cluster bootstrap and date-order drawdown permutations of real settled bets.",
            "No LightGBM. Research/paper only; no bets placed.",
        ],
        "runtime_s": time.time() - T0,
    }
    suffix = "_smoke" if args.smoke else ""
    jp = os.path.join(args.out_dir, f"batch19_injury_latency_report{suffix}.json")
    mp = os.path.join(args.out_dir, f"batch19_injury_latency_report{suffix}.md")
    json.dump(jsafe(rep), open(jp, "w"), indent=1, default=str)
    write_md(jsafe(rep), mp)
    cols = ["flip_id", "shock_type", "sport", "kind", "role", "ticker", "date", "game", "side", "direction", "prev_status", "new_status", "imp_rank",
            "is_first_post", "latency_min", "latency_bucket", "entry_ask", "entry_mid", "pre_mid", "kalshi_move_since_pre", "final_mid", "clv", "hit", "pnl",
            "fold", "p_settle_ensemble", "p_stale_ensemble"]
    EO[[c for c in cols if c in EO.columns]].to_csv(os.path.join(args.out_dir, f"batch19_events{suffix}.csv.gz"), index=False, compression="gzip")
    if FI is not None and len(FI):
        FI.drop(columns=[c for c in [] if c in FI]).to_csv(os.path.join(args.out_dir, f"batch19_injury_flips{suffix}.csv"), index=False)
    open(os.path.join(args.out_dir, f"batch19{suffix}.log"), "w").write("\n".join(LOG))
    log("wrote", jp, mp)
    print("PROMOTED", rep["n_promoted"], "PAPER", rep["n_paper"], "REJECT", rep["n_reject"])

if __name__ == "__main__":
    main()
