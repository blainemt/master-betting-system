
# -----------------------------------------------------------------------------
# Parlays (paper 2-4 leg tickets built from real Kalshi legs) and real combos
# -----------------------------------------------------------------------------
def run_parlays_and_combos(dd, raw, legs, scored, pm, device, gpu, args, trials_per_game):
    store = scored.attrs.get("sim_store", {})
    out = {"pricing_note": "Paper parlays are priced as the product of the real leg asks (approximation; no recorded combo price for constructed tickets). "
                          "Real combos use the recorded fill multiplier (cost = 1/multiplier) when present in the ticket export."}
    s = scored[scored["hit"].notna() & scored["ask"].notna() & (scored["ask"] > 0) & (scored["ask"] < 1)].copy()
    s["fee1"] = kalshi_fee(s["ask"])
    s["edge"] = np.where(s["p_sim_played"].notna(), s["p_sim_played"] - s["ask"] - s["fee1"], np.nan)
    hitmap = {(f, lk): h for f, lk, h in zip(s["fold"], s["leg_key"], s["hit"])}
    tickets = []
    for (fold, date), g in s.groupby(["fold", "date"]):
        g = g.sort_values("ticker", kind="mergesort").reset_index(drop=True)
        for k in (2, 3, 4):
            for st in range(k):
                gg = g.iloc[st:]
                nfull = len(gg) // k
                for j in range(nfull):
                    tickets.append((k, fold, date, gg.iloc[j * k:(j + 1) * k]))
    rows = []
    sim_trials = 0
    for k, fold, date, chunk in tickets:
        asks = chunk["ask"].values.astype(float)
        cost = float(np.prod(asks))
        if not (0 < cost < 1):
            continue
        fee = float(kalshi_fee(cost))
        hit = float(np.all(chunk["hit"].values == 1))
        vecs = []
        all_sim = True
        for r in chunk.itertuples(index=False):
            a = store.get((fold, r.leg_key))
            if a is None:
                all_sim = False; break
            vecs.append(a)
        p_joint = np.nan; p_indep = np.nan
        if all_sim and vecs:
            T = min(len(v[0]) for v in vecs)
            H = np.ones(T, bool); P = np.ones(T, bool)
            marg = []
            for hv, pv in vecs:
                H &= hv[:T].astype(bool); P &= pv[:T].astype(bool)
                marg.append(float(hv[:T][pv[:T]].mean()) if pv[:T].any() else float(hv[:T].mean()))
            p_joint = float(H[P].mean()) if P.any() else float(H.mean())
            p_indep = float(np.prod(marg))
            sim_trials += T
        elif chunk["p_sim_played"].notna().all():
            p_indep = float(np.prod(chunk["p_sim_played"].values))
        rows.append({"k": k, "fold": fold, "kind": chunk["kind"].iloc[0], "date": date,
                     "game": "|".join(sorted(set(chunk["game"]))), "n_games": int(chunk["game"].nunique()),
                     "ncaab": int((chunk["sport"] == "NCAAB").any()),
                     "n_protected": int(chunk["protected"].sum()), "all_modeled": int(chunk["edge"].notna().all()),
                     "min_edge": float(chunk["edge"].min()) if chunk["edge"].notna().all() else np.nan,
                     "cost": cost, "fee": fee, "hit": hit, "pnl": hit - cost - fee, "p_joint_sim": p_joint, "p_indep_sim": p_indep,
                     "leg_keys": ";".join(chunk["leg_key"]), "games_list": list(chunk["game"]), "asks": list(asks),
                     "prot": list(chunk["protected"])})
    tk = pd.DataFrame(rows)
    if len(tk):
        tk = tk.drop_duplicates(["k", "fold", "leg_keys"])
    out["tickets_evaluated"] = int(len(tk))
    res = {}
    def tsumm(df):
        if len(df) == 0:
            return {"n": 0}
        x = df["pnl"].values.astype(float)
        tm, dfree = min_cluster_t(x, df["game"].values, df["date"].values)
        return {"n": int(len(df)), "wins": int((x > 0).sum()), "losses": int((x < 0).sum()), "mean_pnl": float(x.mean()),
                "hit": float(df["hit"].mean()), "mean_cost": float(df["cost"].mean()), "t_min_cluster": tm, "df": dfree}
    npool = s[(s["protected"] == 0) & s["p_sim_played"].notna()]
    pool = {}
    for r in npool.itertuples(index=False):
        pool.setdefault((r.fold, r.game), []).append(r)
    for name, cfg in PARLAY_STRATEGIES.items():
        k = cfg["k"]
        base = tk[(tk["k"] == k) & (tk["ncaab"] == 0)] if len(tk) else tk
        rec = {"strategy": name, **cfg, "pricing": "product_of_real_asks_approximation"}
        if len(base) == 0:
            res[name] = rec; continue
        if name.startswith("P5"):
            new_rows = []
            for t in base.itertuples(index=False):
                if t.n_protected == 0 or not t.all_modeled:
                    continue
                keys = t.leg_keys.split(";")
                used = set(keys)
                asks = list(t.asks); leg_hits = []; ok = True
                for i, (lk, gm, pr) in enumerate(zip(keys, t.games_list, t.prot)):
                    if pr == 1:
                        cands = [c for c in pool.get((t.fold, gm), []) if c.leg_key not in used]
                        if not cands:
                            ok = False; break
                        c = max(cands, key=lambda c: c.edge)
                        used.add(c.leg_key); asks[i] = float(c.ask); leg_hits.append(float(c.hit))
                    else:
                        leg_hits.append(float(hitmap.get((t.fold, lk), 0.0)))
                if not ok:
                    continue
                cost = float(np.prod(asks))
                if not (0 < cost < 1):
                    continue
                fee = float(kalshi_fee(cost))
                h = float(all(x == 1 for x in leg_hits))
                new_rows.append({"kind": t.kind, "date": t.date, "game": t.game, "cost": cost, "hit": h, "pnl": h - cost - fee})
            sel = pd.DataFrame(new_rows) if new_rows else pd.DataFrame(columns=["kind", "pnl", "hit", "cost", "game", "date"])
            base_cmp = base[base["n_protected"] > 0]
        else:
            if name.startswith("P4"):
                sel = base[base["n_protected"] == 0]
            else:
                sel = base[(base["all_modeled"] == 1) & (base["min_edge"] > 0)]
            base_cmp = base
        for kind in ["wf", "forward"]:
            r = tsumm(sel[sel["kind"] == kind]) if len(sel) else {"n": 0}
            b = base_cmp[base_cmp["kind"] == kind]
            r["baseline_n"] = int(len(b)); r["baseline_mean_pnl"] = float(b["pnl"].mean()) if len(b) else None
            r["baseline_hit"] = float(b["hit"].mean()) if len(b) else None
            rec[kind] = r
        res[name] = rec
    out["strategy_results"] = res
    if len(tk):
        desc = {}
        for k, g in tk.groupby("k"):
            m = g["p_joint_sim"].notna()
            desc[f"{k}leg"] = {"n": int(len(g)), "hit_rate": float(g["hit"].mean()), "mean_product_asks": float(g["cost"].mean()),
                               "n_joint_simulated": int(m.sum()),
                               "mean_joint_sim_p": float(g.loc[m, "p_joint_sim"].mean()) if m.any() else None,
                               "mean_indep_sim_p": float(g.loc[m, "p_indep_sim"].mean()) if m.any() else None,
                               "same_game_share": float((g["n_games"] < k).mean())}
        out["paper_ticket_summary"] = desc
        tk.drop(columns=["games_list", "asks", "prot"]).to_parquet(os.path.join(args.out_dir, "paper_parlay_tickets.parquet"), index=False)

    # real combos
    combos = []
    tick = pd.read_csv(os.path.join(dd, "claude_handoff/real_tickets_export.csv"))
    tick = tick[(tick["platform"].astype(str).str.lower() == "kalshi")]
    mult = dict(zip(tick["ticket_id"].astype(str), num(tick["fill_price_or_mult"])))
    sc_map = {}
    for r in scored.itertuples(index=False):
        sc_map.setdefault(r.leg_key, r)
    for src in ["ticket_export", "combo_legs", "legs_all"]:
        rr = raw[raw["src"] == src]
        for tid, g in rr.groupby("ticket"):
            g = g.drop_duplicates("leg_key")
            if not g["result"].isin(["hit", "miss", "void"]).all():
                continue
            g = g[g["result"] != "void"]
            if len(g) < 2:
                continue
            combos.append((src, str(tid), g))
    seen = set(); crows = []
    for src, tid, g in combos:
        if tid in seen:
            continue
        seen.add(tid)
        keys = list(g["leg_key"])
        hit = float(all(x == "hit" for x in g["result"]))
        asks = [pm.get(kk, np.nan) for kk in keys]
        prod = float(np.prod(asks)) if all(np.isfinite(a) and 0 < a < 1 for a in asks) else np.nan
        m = mult.get(tid, np.nan)
        rec_cost = float(1.0 / m) if np.isfinite(m) and m > 1 else np.nan
        pj = np.nan; pi = np.nan; vecs = []; ps = []
        for kk in keys:
            r = sc_map.get(kk)
            if r is None:
                continue
            a = store.get((r.fold, kk))
            if a is not None and np.isfinite(r.p_sim_played):
                vecs.append(a); ps.append(float(r.p_sim_played))
        nsim = len(vecs)
        if nsim >= 2:
            T = min(len(v[0]) for v in vecs)
            H = np.ones(T, bool); P = np.ones(T, bool)
            for hv, pv in vecs:
                H &= hv[:T].astype(bool); P &= pv[:T].astype(bool)
            pj = float(H[P].mean()) if P.any() else float(H.mean())
            pi = float(np.prod(ps))
            sim_trials += T
        crows.append({"src": src, "ticket": tid, "n_legs": int(len(g)), "date": str(g["date"].min()), "hit": hit,
                      "n_protected": int(g["protected"].sum()), "n_modeled_legs": int(nsim), "product_asks": prod,
                      "recorded_cost": rec_cost, "p_joint_sim_modeled_legs": pj, "p_indep_sim_modeled_legs": pi,
                      "ncaab": int((g["sport"] == "NCAAB").any())})
    cb = pd.DataFrame(crows)
    out["sim_trials_parlay"] = int(sim_trials)
    if len(cb):
        cb.to_csv(os.path.join(args.out_dir, "real_combos_eval.csv"), index=False)
        rc = cb["recorded_cost"].notna()
        summ = {"n_real_combos": int(len(cb)), "hit_rate": float(cb["hit"].mean()),
                "n_with_recorded_price": int(rc.sum()),
                "mean_recorded_cost": float(cb.loc[rc, "recorded_cost"].mean()) if rc.any() else None,
                "hit_rate_recorded_price_subset": float(cb.loc[rc, "hit"].mean()) if rc.any() else None,
                "mean_product_asks": float(cb["product_asks"].mean()) if cb["product_asks"].notna().any() else None,
                "n_with_2plus_modeled_legs": int(cb["p_joint_sim_modeled_legs"].notna().sum())}
        mm = cb["p_joint_sim_modeled_legs"].notna()
        if mm.any():
            summ["modeled_subset"] = {"n": int(mm.sum()), "hit_rate": float(cb.loc[mm, "hit"].mean()),
                                      "mean_joint_sim_p_modeled_legs": float(cb.loc[mm, "p_joint_sim_modeled_legs"].mean()),
                                      "mean_indep_sim_p_modeled_legs": float(cb.loc[mm, "p_indep_sim_modeled_legs"].mean()),
                                      "note": "joint/indep probabilities cover only the modeled prop legs of each combo; other legs are excluded, so these exceed the full-combo probability"}
        wp = cb[cb["n_protected"] > 0]
        summ["combos_with_protected"] = {"n": int(len(wp)), "hit_rate": float(wp["hit"].mean()) if len(wp) else None}
        sub = cb[cb["n_modeled_legs"] == cb["n_legs"]]
        summ["all_legs_modeled"] = {"n": int(len(sub)), "hit_rate": float(sub["hit"].mean()) if len(sub) else None,
                                    "mean_joint_sim_p": float(sub["p_joint_sim_modeled_legs"].mean()) if sub["p_joint_sim_modeled_legs"].notna().any() else None,
                                    "mean_indep_sim_p": float(sub["p_indep_sim_modeled_legs"].mean()) if sub["p_indep_sim_modeled_legs"].notna().any() else None,
                                    "mean_product_asks": float(sub["product_asks"].mean()) if sub["product_asks"].notna().any() else None,
                                    "mean_recorded_cost": float(sub["recorded_cost"].mean()) if sub["recorded_cost"].notna().any() else None}
        out["real_combos"] = summ
    return out

def write_md(rep, path):
    L = []
    L.append(f"# Batch 10 player simulation report ({rep['version']})")
    L.append("")
    L.append(f"- Script SHA-256: {rep['script_sha256']}")
    L.append(f"- GPU: {rep['gpu']} (CUDA used: {rep['cuda_used']}); smoke: {rep['smoke']}; runtime {rep['runtime_secs']} s")
    L.append(f"- Holdout rule: {rep['holdout_rule']}")
    L.append(f"- Simulation trials (CUDA, real legs/tickets): {rep['simulation_trials_total']:,} (trials per game {rep['trials_per_game']:,})")
    L.append("")
    L.append("## Date ranges")
    for k, v in rep["date_ranges"].items():
        L.append(f"- {k}: {v['min']} .. {v['max']} ({v['rows']} rows)")
    L.append("")
    L.append("## Features (past-only)")
    L.append(", ".join(rep["features"]))
    L.append("")
    L.append(rep["feature_note"])
    L.append("")
    L.append("## Coverage")
    for k, v in rep["coverage"].items():
        L.append(f"- {k}: {json.dumps(v) if isinstance(v, (dict, list)) else v}")
    L.append("")
    L.append("## Walk-forward folds")
    for fr in rep["fold_reports"]:
        L.append(f"### {fr['fold']} ({fr['kind']}) {fr['test_start']} .. {fr['test_end']}: {fr['test_legs']} test prop legs, {fr.get('mapped_scored_legs')} scored by simulation")
        for sp, v in fr["sports"].items():
            L.append(f"- {sp}: " + ", ".join(f"{a}={fmt(b) if not isinstance(b, dict) else json.dumps({x: round(y, 3) for x, y in b.items()})}" for a, b in v.items()))
        for sl in ["all_mapped_props", "protected", "nonprotected"]:
            if sl in fr:
                v = fr[sl]
                L.append(f"- {sl}: n={v['n']} hit={fmt(v['hit'])} ask={fmt(v['mean_ask'])} sim_p={fmt(v['sim_mean_p'])} "
                         f"logloss sim/market={fmt(v['sim_logloss'])}/{fmt(v['market_logloss'])} brier sim/market={fmt(v['sim_brier'])}/{fmt(v['market_brier'])}")
        L.append("")
    L.append("## Single-leg paper strategies (Kalshi fee 0.07*P*(1-P) included)")
    for name, rec in rep["single_leg_strategies"].items():
        L.append(f"- {name}: " + " | ".join(f"{k}: " + ", ".join(f"{a}={fmt(b)}" for a, b in rec.get(k, {}).items()) for k in ["wf", "forward"]))
    L.append("")
    L.append("## Parlay paper strategies")
    pc = rep["parlay_and_combo"]
    L.append(pc.get("pricing_note", ""))
    for name, rec in pc.get("strategy_results", {}).items():
        L.append(f"- {name}: " + " | ".join(f"{k}: " + ", ".join(f"{a}={fmt(b)}" for a, b in rec.get(k, {}).items()) for k in ["wf", "forward"]))
    if "paper_ticket_summary" in pc:
        L.append("")
        L.append("Paper ticket summary: " + json.dumps(pc["paper_ticket_summary"]))
    if "real_combos" in pc:
        L.append("")
        L.append("## Real Kalshi combos")
        L.append(json.dumps(pc["real_combos"], indent=1))
    L.append("")
    L.append("## Promotion gate")
    g = rep["gate"]
    L.append(f"Gate: {json.dumps(g['gate'])}")
    L.append(f"Tests (Bonferroni family): {g['n_tests_bonferroni']}; PROMOTE {g['promote']}, SHADOW {g['shadow']}, REJECT {g['reject']}")
    for cnd in g["candidates"]:
        L.append(f"- {cnd['strategy']}: {cnd['status']} p={fmt(cnd['p_forward'])} bonf={fmt(cnd['bonferroni_p'])} bh={fmt(cnd['bh_q'])} reasons={','.join(cnd['reasons']) or 'none'}")
    L.append("")
    L.append("Research/paper only. No bets placed.")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
