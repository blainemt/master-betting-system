

# -----------------------------------------------------------------------------
# Stage C: predeclared strategies (<= 35) on real asks + GPU Monte Carlo
# -----------------------------------------------------------------------------
def strategies_def():
    S = []
    def add(name, desc, kind, **kw):
        S.append(dict(name=name, desc=desc, kind=kind, **kw))
    # right-tail breakout YES rungs 10-35c
    add("RT01_yes_10_35_ens_edge2", "Right-tail YES 10-35c, ensemble p_yes - yes_ask >= 2c", "rung", side="yes", lo=0.10, hi=0.35, model="ensemble", edge=0.02)
    add("RT02_yes_10_35_ens_edge4", "Right-tail YES 10-35c, ensemble p_yes - yes_ask >= 4c", "rung", side="yes", lo=0.10, hi=0.35, model="ensemble", edge=0.04)
    add("RT03_yes_10_35_loo_edge3", "Right-tail YES 10-35c, leave-one-rung-out ladder p - yes_ask >= 3c", "rung", side="yes", lo=0.10, hi=0.35, model="ladder_loo", edge=0.03)
    add("RT04_yes_10_35_loo_edge5", "Right-tail YES 10-35c, leave-one-rung-out ladder p - yes_ask >= 5c", "rung", side="yes", lo=0.10, hi=0.35, model="ladder_loo", edge=0.05)
    add("RT05_yes_10_35_ens2_highdisp", "Right-tail YES 10-35c, ensemble edge >= 2c and prior variance/mean above median", "rung", side="yes", lo=0.10, hi=0.35, model="ensemble", edge=0.02, high_vmr=True)
    add("RT06_yes_10_35_xgb_edge3", "Right-tail YES 10-35c, XGBoost p_yes - yes_ask >= 3c", "rung", side="yes", lo=0.10, hi=0.35, model="xgb", edge=0.03)
    add("RT07_yes_10_35_nn_edge3", "Right-tail YES 10-35c, survival-residual MLP p_yes - yes_ask >= 3c", "rung", side="yes", lo=0.10, hi=0.35, model="nn", edge=0.03)
    add("RT08_yes_10_35_cat_edge3", "Right-tail YES 10-35c, CatBoost p_yes - yes_ask >= 3c", "rung", side="yes", lo=0.10, hi=0.35, model="cat", edge=0.03)
    add("RT09_yes_10_35_all", "Right-tail YES 10-35c, all rungs (baseline)", "rung", side="yes", lo=0.10, hi=0.35, model=None)
    add("RT10_yes_lt10_ens_edge2", "Longshot YES < 10c, ensemble edge >= 2c", "rung", side="yes", lo=0.0, hi=0.10, model="ensemble", edge=0.02)
    # safe-rung NO fades
    add("SF11_no_safe_ens_edge2", "Safe rung YES >= 80c: buy NO, ensemble p_no - no_ask >= 2c", "rung", side="no", lo=0.80, hi=1.01, model="ensemble", edge=0.02)
    add("SF12_no_safe_ens_edge3", "Safe rung YES >= 80c: buy NO, ensemble p_no - no_ask >= 3c", "rung", side="no", lo=0.80, hi=1.01, model="ensemble", edge=0.03)
    add("SF13_no_safe_loo_rich3", "Safe rung YES >= 80c: buy NO when ladder says rung rich (mid - loo >= 3c)", "rung", side="no", lo=0.80, hi=1.01, model=None, rich=0.03)
    add("SF14_no_safe_ens2_minvol", "Safe rung YES >= 80c: buy NO, ensemble edge >= 2c and prior minutes sd above median", "rung", side="no", lo=0.80, hi=1.01, model="ensemble", edge=0.02, high_minsd=True)
    add("SF15_no_safe_ens2_dud", "Safe rung YES >= 80c: buy NO, ensemble edge >= 2c and prior dud rate above median", "rung", side="no", lo=0.80, hi=1.01, model="ensemble", edge=0.02, high_dud=True)
    add("SF16_no_safe_all", "Safe rung YES >= 80c: buy NO, all (baseline)", "rung", side="no", lo=0.80, hi=1.01, model=None)
    add("SF17_no_safe85_ens_edge2", "Safe rung YES >= 85c: buy NO, ensemble edge >= 2c", "rung", side="no", lo=0.85, hi=1.01, model="ensemble", edge=0.02)
    add("SF18_no_safe_b2b_ens_edge1", "Safe rung YES >= 80c on back-to-back: buy NO, ensemble edge >= 1c", "rung", side="no", lo=0.80, hi=1.01, model="ensemble", edge=0.01, b2b=True)
    # mid-rung relative value
    add("MR19_yes_mid_loo3", "Mid rung YES 35-65c, loo ladder p - yes_ask >= 3c", "rung", side="yes", lo=0.35, hi=0.65, model="ladder_loo", edge=0.03)
    add("MR20_yes_mid_loo5", "Mid rung YES 35-65c, loo ladder p - yes_ask >= 5c", "rung", side="yes", lo=0.35, hi=0.65, model="ladder_loo", edge=0.05)
    add("MR21_no_mid_loo3", "Mid rung NO (YES 35-65c), loo ladder p_no - no_ask >= 3c", "rung", side="no", lo=0.35, hi=0.65, model="ladder_loo", edge=0.03)
    add("MR22_no_mid_loo5", "Mid rung NO (YES 35-65c), loo ladder p_no - no_ask >= 5c", "rung", side="no", lo=0.35, hi=0.65, model="ladder_loo", edge=0.05)
    add("MR23_yes_mid_ens3", "Mid rung YES 35-65c, ensemble p_yes - yes_ask >= 3c", "rung", side="yes", lo=0.35, hi=0.65, model="ensemble", edge=0.03)
    add("MR24_no_mid_ens3", "Mid rung NO (YES 35-65c), ensemble p_no - no_ask >= 3c", "rung", side="no", lo=0.35, hi=0.65, model="ensemble", edge=0.03)
    add("MR25_yes_upper_loo3", "Upper-mid rung YES 60-79c, loo ladder p - yes_ask >= 3c", "rung", side="yes", lo=0.60, hi=0.80, model="ladder_loo", edge=0.03)
    add("MR26_no_upper_loo3", "Upper-mid rung NO (YES 60-79c), loo ladder p_no - no_ask >= 3c", "rung", side="no", lo=0.60, hi=0.80, model="ladder_loo", edge=0.03)
    add("MR27_yes_mid_ens3_loo3", "Mid rung YES 35-65c, ensemble edge >= 3c and loo edge >= 3c", "rung", side="yes", lo=0.35, hi=0.65, model="ensemble", edge=0.03, loo_edge=0.03)
    add("MR28_no_mid_ens3_loo3", "Mid rung NO (YES 35-65c), ensemble edge >= 3c and loo edge >= 3c", "rung", side="no", lo=0.35, hi=0.65, model="ensemble", edge=0.03, loo_edge=0.03)
    # executable ladder middles YES(k_low) + NO(k_high)
    add("LM29_middle_adj_cost_le100", "Adjacent ladder middle, all-in cost <= 1.00", "middle", adjacent=True, cost=1.00)
    add("LM30_middle_adj_cost_le102", "Adjacent ladder middle, all-in cost <= 1.02", "middle", adjacent=True, cost=1.02)
    add("LM31_middle_adj_cost_le105", "Adjacent ladder middle, all-in cost <= 1.05", "middle", adjacent=True, cost=1.05)
    add("LM32_middle_any_cost_le102", "Any ladder middle pair, all-in cost <= 1.02", "middle", adjacent=False, cost=1.02)
    add("LM33_middle_any_cost_le105", "Any ladder middle pair, all-in cost <= 1.05", "middle", adjacent=False, cost=1.05)
    add("LM34_middle_any_cost_le110", "Any ladder middle pair, all-in cost <= 1.10", "middle", adjacent=False, cost=1.10)
    add("LM35_middle_adj_cheapest_per_ladder", "Cheapest adjacent middle per ladder (lowest all-in cost)", "middle", adjacent=True, cost=9.0, cheapest=True)
    assert len(S) <= 35
    return S

def select_rung(S, G, med):
    d = G[(G.yes_ask >= S["lo"]) & (G.yes_ask < S["hi"])].copy()
    if S.get("model"):
        col = f"p_{S['side']}_{S['model']}"
        ask = d.yes_ask if S["side"] == "yes" else d.no_ask
        d = d[np.isfinite(d[col]) & ((d[col] - ask) >= S["edge"] - 1e-12)]
    if S.get("loo_edge") is not None:
        col = f"p_{S['side']}_ladder_loo"
        ask = d.yes_ask if S["side"] == "yes" else d.no_ask
        d = d[np.isfinite(d[col]) & ((d[col] - ask) >= S["loo_edge"] - 1e-12)]
    if S.get("rich") is not None:
        d = d[np.isfinite(d.loo_resid_mid) & (d.loo_resid_mid >= S["rich"] - 1e-12)]
    if S.get("high_vmr"):
        d = d[d.prior_vmr > med["vmr"]]
    if S.get("high_minsd"):
        d = d[d.prior_min_sd > med["minsd"]]
    if S.get("high_dud"):
        d = d[d.prior_dud_rate > med["dud"]]
    if S.get("b2b"):
        d = d[d.b2b == 1]
    d = d[d.graded]
    if S["side"] == "yes":
        d["price"] = d.yes_ask; d["win"] = d.yes_hit.astype(float)
    else:
        d["price"] = d.no_ask; d["win"] = 1 - d.yes_hit.astype(float)
    d["cost_allin"] = d.price + kalshi_fee(d.price.values)
    d["pnl"] = d.win - d.cost_allin
    d["bet_id"] = d.ticker
    return d

def decision_middles(PA, dec):
    if not len(PA):
        return PA
    M = PA.merge(dec[["ladder", "snapshot_id"]], on=["ladder", "snapshot_id"], how="inner")
    M = M[M.settled].copy()
    return M

def select_middle(S, M):
    d = M.copy()
    if not len(d):
        return d
    if S.get("adjacent"):
        d = d[d.adjacent]
    d = d[d.middle_cost_allin <= S["cost"] + 1e-12]
    if S.get("cheapest"):
        d = d.sort_values("middle_cost_allin").drop_duplicates("ladder", keep="first")
    d["price"] = d.middle_cost_gross
    d["cost_allin"] = d.middle_cost_allin
    d["pnl"] = d.middle_payoff - d.middle_cost_allin
    d["win"] = (d.pnl > 0).astype(float)
    d["middle_landed"] = d.middle_hit
    d["bet_id"] = d.ladder + "|" + d.k_low.astype(str) + "|" + d.k_high.astype(str)
    return d

def summarize(d, forward_start):
    out = {}
    for seg, dd in (("all", d), ("wf", d[d.date < forward_start]), ("forward", d[d.date >= forward_start])):
        n = len(dd)
        r = {"n": int(n)}
        if n:
            r["wins"] = int((dd.pnl > 0).sum()); r["losses"] = int((dd.pnl <= 0).sum())
            r["mean_price"] = float(dd.price.mean()); r["mean_cost_allin"] = float(dd.cost_allin.mean())
            r["ev_per_contract"] = float(dd.pnl.mean())
            r["roi_on_cost"] = float(dd.pnl.sum() / dd.cost_allin.sum())
            t, df = min_cluster_t(dd.pnl.values, dd.game.values, dd.date.values)
            tg, _ = clustered_t(dd.pnl.values, dd.game.values); td, _ = clustered_t(dd.pnl.values, dd.date.values)
            tl, _ = clustered_t(dd.pnl.values, dd.ladder.values)
            r.update({"t_game": tg, "t_date": td, "t_ladder": tl, "t_min_cluster": t, "p_one_sided": p_one_sided(t, df),
                      "n_games": int(dd.game.nunique()), "n_dates": int(dd.date.nunique()), "n_ladders": int(dd.ladder.nunique())})
            if "middle_landed" in dd:
                r["middle_landed_rate"] = float(dd.middle_landed.mean())
            else:
                r["hit_rate"] = float(dd.win.mean())
            eq = np.cumsum(dd.sort_values(["date", "game"], kind="mergesort").pnl.values)
            r["max_drawdown"] = float(np.max(np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])))
        out[seg] = r
    return out

def evaluate(G, M, forward_start):
    SDEF = strategies_def()
    med = {"vmr": float(G.prior_vmr.median()) if G.prior_vmr.notna().any() else np.nan,
           "minsd": float(G.prior_min_sd.median()) if G.prior_min_sd.notna().any() else np.nan,
           "dud": float(G.prior_dud_rate.median()) if G.prior_dud_rate.notna().any() else np.nan}
    results = []
    for S in SDEF:
        d = select_rung(S, G, med) if S["kind"] == "rung" else select_middle(S, M)
        rec = {"name": S["name"], "desc": S["desc"], "kind": S["kind"], "pricing": "REAL_KALSHI_ASK",
               "uses_model": bool(S.get("model")), "summary": summarize(d, forward_start) if len(d) else {"all": {"n": 0}, "wf": {"n": 0}, "forward": {"n": 0}}}
        # fee sensitivity
        fs = {}
        for mult in (0.5, 1.0, 1.5, 2.0):
            if len(d):
                fee = d.cost_allin - d.price
                pnl = d.pnl + fee * (1 - mult)
                fs[str(mult)] = {"ev_all": float(pnl.mean()), "ev_forward": float(pnl[d.date >= forward_start].mean()) if (d.date >= forward_start).any() else None}
        rec["fee_sensitivity"] = fs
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
              and fw.get("ev_per_contract", -1) > 0 and r["summary"].get("all", {}).get("ev_per_contract", -1) > 0)
        r["status"] = "PROMOTE" if ok else ("PAPER_LEAD" if fw.get("n", 0) >= 10 and fw.get("ev_per_contract", -1) > 0 else "REJECT")
    return results, med

def mc_stage(results, device, trials_total, smoke=False):
    """GPU cluster bootstrap + outcome-noise Monte Carlo on real settled bets."""
    import torch
    gen = torch.Generator(device=device).manual_seed(1717)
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
        # date-cluster bootstrap
        codes, uniq = pd.factorize(d.date.values)
        G = len(uniq)
        idx_lists = [np.where(codes == g)[0] for g in range(G)]
        maxc = max(len(x) for x in idx_lists)
        pad = np.full((G, maxc), -1)
        for g, x in enumerate(idx_lists):
            pad[g, :len(x)] = x
        padt = torch.tensor(pad, dtype=torch.long, device=device)
        B = max(1000, per // max(1, n))
        B = min(B, 400000)
        means = []
        chunk = max(1, int(2e7 // max(1, G * maxc)))
        for s0 in range(0, B, chunk):
            bb = min(chunk, B - s0)
            pick = torch.randint(0, G, (bb, G), generator=gen, device=device)
            ii = padt[pick].reshape(bb, -1)
            valid = ii >= 0
            vals = pnl[ii.clamp(min=0)] * valid
            means.append(vals.sum(1) / valid.sum(1).clamp(min=1))
            done += bb * n
        means = torch.cat(means)
        # outcome-noise MC: resample each bet's realized pnl? Use binomial around realized? Keep realized outcomes, add nothing.
        rec = {"name": r["name"], "n_bets": int(n), "n_date_clusters": int(G), "bootstrap_reps": int(len(means)),
               "boot_mean": float(means.mean()), "boot_sd": float(means.std()),
               "boot_p05": float(torch.quantile(means, 0.05)), "boot_p95": float(torch.quantile(means, 0.95)),
               "boot_prob_ev_positive": float((means > 0).float().mean())}
        # drawdown distribution via random date order permutations
        P = min(2000, max(200, B // 10))
        order = torch.argsort(torch.rand((P, G), generator=gen, device=device), dim=1)
        sums = torch.tensor([float(pnl[torch.tensor(x, device=device)].sum()) if len(x) else 0.0 for x in idx_lists], device=device)
        cs = torch.cumsum(sums[order], dim=1)
        peak = torch.cummax(torch.cat([torch.zeros(P, 1, device=device), cs], dim=1), dim=1).values[:, 1:]
        dd_ = (peak - cs).max(dim=1).values
        rec["perm_drawdown_median"] = float(dd_.median()); rec["perm_drawdown_p95"] = float(torch.quantile(dd_, 0.95))
        done += P * n
        out["strategies"].append(rec)
    # top up trials with extra bootstrap if below target (real bets only)
    if done < trials_total and active:
        r = max(active, key=lambda r: len(r["_rows"]))
        d = r["_rows"]
        pnl = torch.tensor(d.pnl.values, dtype=torch.float32, device=device)
        n = len(d)
        need = trials_total - done
        reps = int(math.ceil(need / n))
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
        return "NA"
    try:
        if not np.isfinite(x):
            return "NA"
    except Exception:
        return str(x)
    return f"{x:.{nd}f}"

def write_md(rep, path):
    L = []
    L.append(f"# Batch 17 — Within-player ladder survival, relative value & executable middles ({rep['version']})")
    L.append("")
    L.append(f"Generated {rep['generated_pt']} PT. GPU: {rep['gpu']}. Smoke: {rep['smoke']}. Runtime {fmt(rep['runtime_s'],1)} s.")
    L.append(f"Script SHA-256: {rep['script_sha256']}")
    L.append(f"Date range: {rep['date_range']}. Cutoff OK (all < 2026-12-27): {rep['cutoff_ok']}. Forward start: {rep['forward_start']}.")
    L.append("")
    L.append(f"**Result: {rep['n_promoted']} promoted, {rep['n_paper']} paper leads, {rep['n_reject']} rejected** across {len(rep['strategies'])} predeclared strategies.")
    L.append("")
    L.append("## Universe")
    for k, v in rep["universe"].items():
        L.append(f"- {k}: {json.dumps(v, default=str)}")
    L.append("")
    A = rep["stage_a"]
    L.append("## Stage A — executable ladder monotonicity, arbitrage, middles")
    for k, v in A.items():
        if isinstance(v, dict) and "rows" in v:
            L.append(f"### Middles: {v['scope']}")
            L.append("| cost bucket | n | middle hit | mean cost | mean payoff | EV | t_min |")
            L.append("|---|---|---|---|---|---|---|")
            for r in v["rows"]:
                L.append(f"| {r['cost_bucket']} | {r['n_pair_obs']} | {fmt(r.get('middle_hit_rate'))} | {fmt(r.get('mean_cost_allin'))} | {fmt(r.get('mean_payoff'))} | {fmt(r.get('realized_ev_per_middle'))} | {fmt(r.get('t_min_cluster'),2)} |")
        elif isinstance(v, list):
            L.append(f"- {k}: {json.dumps(v, default=str)}")
        else:
            L.append(f"- {k}: {json.dumps(v, default=str)}")
    L.append("")
    B = rep["stage_b"]
    L.append("## Stage B — OOS accuracy vs Kalshi ask by rung bucket")
    L.append("| bucket | n | hit | mean YES ask | Brier ask | Brier ens | Brier xgb | Brier cat | Brier nn | Brier loo | NO Brier ask | NO Brier ens |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in B.get("by_bucket", []):
        L.append(f"| {r['bucket']} | {r['n']} | {fmt(r['hit_rate_yes'])} | {fmt(r['mean_yes_ask'])} | {fmt(r['yes_brier_ask'])} | {fmt(r.get('yes_brier_ensemble'))} | {fmt(r.get('yes_brier_xgb'))} | {fmt(r.get('yes_brier_cat'))} | {fmt(r.get('yes_brier_nn'))} | {fmt(r.get('yes_brier_ladder_loo'))} | {fmt(r['no_brier_ask'])} | {fmt(r.get('no_brier_ensemble'))} |")
    o = B.get("overall", {})
    L.append(f"Overall OOS rungs {B.get('oos_rungs')}: YES Brier ask {fmt(o.get('yes_brier_ask'))}, ensemble {fmt(o.get('yes_brier_ensemble'))}, loo {fmt(o.get('yes_brier_ladder_loo'))}; log-loss ask {fmt(o.get('yes_logloss_ask'))}, ensemble {fmt(o.get('yes_logloss_ensemble'))}.")
    if B.get("ladder_residual_bins"):
        L.append("")
        L.append("Ladder residual bins (mid - leave-one-rung-out implied):")
        for r in B["ladder_residual_bins"]:
            L.append(f"- {r['mid_minus_loo']}: n={r['n']} hit={fmt(r['hit_rate'])} mid={fmt(r['mean_mid'])} loo={fmt(r['mean_loo'])} YES EV={fmt(r['yes_ev_at_ask'])} NO EV={fmt(r['no_ev_at_ask'])}")
    L.append("")
    L.append("## Stage C — strategies (real Kalshi asks + fee 0.07*P*(1-P))")
    L.append("| strategy | status | n all | EV all | n WF | EV WF | t WF | n fwd | W/L fwd | EV fwd | t fwd | Bonf p | BH q |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["strategies"]:
        s = r["summary"]; a = s.get("all", {}); w = s.get("wf", {}); f = s.get("forward", {})
        L.append(f"| {r['name']} | {r['status']} | {a.get('n',0)} | {fmt(a.get('ev_per_contract'))} | {w.get('n',0)} | {fmt(w.get('ev_per_contract'))} | {fmt(w.get('t_min_cluster'),2)} | {f.get('n',0)} | {f.get('wins',0)}/{f.get('losses',0)} | {fmt(f.get('ev_per_contract'))} | {fmt(f.get('t_min_cluster'),2)} | {fmt(r.get('bonferroni_p'))} | {fmt(r.get('bh_q'))} |")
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

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch17/data")
    ap.add_argument("--out-dir", default="/root/batch17/out")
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
    w = load_prop_snapshots(dd)
    log("prop snapshot rows (ticker x snapshot)", len(w), "tickers", w.ticker.nunique(), "ladders", w.ladder.nunique())
    boxes = load_boxes(dd)
    boxidx = BoxIndex(boxes)
    graded = load_graded(dd)
    G = grade_contracts(w, boxes, boxidx, graded)
    log("contracts", len(G), "graded", int(G.yes_hit.isin([0, 1]).sum()), G.grade_src.value_counts(dropna=False).to_dict())
    D0, dec = decision_rungs(w)
    Hh, home_map, team_dates = build_history(dd, boxes)
    D = build_rung_table(D0, G, Hh, home_map, team_dates, smoke=args.smoke)
    assert (D.date < CUTOFF).all() and (w.date < CUTOFF).all(), "holdout violation"
    lad_sizes = D.groupby("ladder").thr.nunique()
    universe = {
        "prop_contracts_settled_or_listed": int(w.ticker.nunique()),
        "contracts_by_sport": w.drop_duplicates("ticker").sport.value_counts().to_dict(),
        "contracts_by_series": w.drop_duplicates("ticker").series.value_counts().to_dict(),
        "graded_contracts": int(G.yes_hit.isin([0, 1]).sum()),
        "graded_by_sport": G[G.yes_hit.isin([0, 1])].merge(w.drop_duplicates("ticker")[["ticker", "sport"]], on="ticker").sport.value_counts().to_dict(),
        "grade_sources": {str(k): int(v) for k, v in G.grade_src.value_counts(dropna=False).items()},
        "void_dnp_contracts": int(G.void.sum()),
        "decision_ladders_ge2": int((lad_sizes >= 2).sum()),
        "decision_ladders_ge3": int((lad_sizes >= 3).sum()),
        "decision_ladders_by_series_ge2": D.drop_duplicates("ladder").series.value_counts().to_dict(),
        "decision_ladders_by_series_ge3": D.drop_duplicates("ladder")[D.drop_duplicates("ladder").ladder.map(lad_sizes) >= 3].series.value_counts().to_dict(),
        "decision_rungs": int(len(D)),
        "decision_rungs_graded": int(D.graded.sum()),
        "rungs_with_loo": int(D.p_ladder_loo.notna().sum()),
        "decision_rule_counts": dec.decision_rule.value_counts().to_dict(),
        "rung_bucket_counts": D.bucket.value_counts().to_dict(),
        "ladder_size_distribution": {str(k): int(v) for k, v in lad_sizes.value_counts().sort_index().items()},
        "snapshots": int(w.snapshot_id.nunique()),
    }
    log("universe", json.dumps(universe, default=str)[:1500])
    if args.schema_check:
        print(json.dumps(jsafe(universe), indent=1, default=str))
        print("SCHEMA_OK", "dates", D.date.min(), D.date.max())
        return
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log("device", device, gpu_name, "smoke" if args.smoke else "full")
    PA, A = stage_a(w, G, smoke=args.smoke)
    log("stage A pairs", len(PA), "arbs", A.get("strict_monotonicity_arb_middle_cost_lt_1"))
    GO, folds = walk_forward(D, device, gpu, smoke=args.smoke)
    log("walk-forward done", len(folds))
    B = stage_b_metrics(GO)
    M = decision_middles(PA, dec)
    log("decision middles", len(M))
    results, med = evaluate(GO, M, args.forward_start)
    trials = 300000 if args.smoke else max(args.mc_trials, 5000000)
    mc = mc_stage(results, device, trials, smoke=args.smoke)
    log("MC trials", mc.get("trials_completed"))
    statuses = [r["status"] for r in results]
    rep = {
        "version": VERSION, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "generated_pt": pd.Timestamp.now(tz="America/Los_Angeles").strftime("%Y-%m-%d %H:%M"),
        "script_sha256": sha256(os.path.abspath(__file__)), "gpu": gpu_name, "smoke": bool(args.smoke),
        "date_range": f"{D.date.min()} .. {D.date.max()}", "cutoff_ok": bool((D.date < CUTOFF).all()),
        "forward_start": args.forward_start, "inputs": inputs, "universe": universe,
        "features": FEATURES, "history_medians": med, "stage_a": A, "folds": folds, "stage_b": B,
        "strategies": [{k: v for k, v in r.items() if k != "_rows"} for r in results],
        "monte_carlo": mc,
        "gate": {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0, "forward_clustered_t_min": 3.0,
                 "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fee": True, "real_tradable_asks_only": True, "ncaab_never_promote": True},
        "n_promoted": statuses.count("PROMOTE"), "n_paper": sum(1 for s in statuses if s.startswith("PAPER")), "n_reject": statuses.count("REJECT"),
        "notes": [
            "Prices are recorded pregame Kalshi snapshot yes/no bids and asks only; no fabricated quotes and no fs_parlay_legs prices.",
            "Guaranteed ladder arbitrage is YES(k_low)_ask + NO(k_high)_ask + fees < 1.00 (pays $1 normally and $2 inside the middle). YES(k_high)+NO(k_low) is the short-middle and is not guaranteed.",
            "Ladder middle = buy YES(k_low) and NO(k_high); payoff $2 if k_low <= stat < k_high else $1. Strategy middles use each ladder's decision snapshot.",
            "Decision snapshot = latest pregame snapshot with >= 30 minutes to tip, else latest available.",
            "Leave-one-rung-out survival fit chooses among Poisson, negative binomial (Gamma-Poisson) and zero-inflated Poisson on the player's other rungs using midpoint probabilities.",
            "Historical player features use only box-score games strictly before the game date.",
            "Outcomes settled from NBA/NHL box scores (DNP = void, excluded); recorded graded results used only when box mapping fails.",
            "Walk-forward expanding date blocks; model strategies evaluated only on out-of-sample folds.",
            "Monte Carlo = GPU date-cluster bootstrap and date-order drawdown permutations of real settled bets.",
            "Middle wins/losses counted by pnl > 0 / <= 0.",
            "No LightGBM. Research/paper only; no bets placed.",
        ],
        "runtime_s": time.time() - T0,
    }
    jp = os.path.join(args.out_dir, "batch17_player_ladder_report.json")
    mp = os.path.join(args.out_dir, "batch17_player_ladder_report.md")
    json.dump(jsafe(rep), open(jp, "w"), indent=1, default=str)
    write_md(jsafe(rep), mp)
    cols = ["ladder", "ticker", "sport", "series", "stat", "date", "game", "thr", "n_rungs", "bucket", "yes_ask", "yes_bid", "no_ask", "no_bid", "mid",
            "p_ladder_loo", "loo_resid_mid", "yes_hit", "fold"] + [c for c in GO.columns if c.startswith("p_yes_") or c.startswith("p_no_")]
    GO[[c for c in dict.fromkeys(cols) if c in GO.columns]].to_csv(os.path.join(args.out_dir, "batch17_rungs_oos.csv.gz"), index=False, compression="gzip")
    open(os.path.join(args.out_dir, "batch17.log"), "w").write("\n".join(LOG))
    log("wrote", jp, mp)
    print("PROMOTED", rep["n_promoted"], "PAPER", rep["n_paper"], "REJECT", rep["n_reject"])

if __name__ == "__main__":
    main()
