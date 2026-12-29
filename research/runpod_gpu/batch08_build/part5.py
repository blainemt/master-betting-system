
def run_mc(dd, raw, legs, prot_all, prot_oos, device, args, price_map):
    tl = pd.read_csv(os.path.join(dd, "claude_handoff/real_ticket_legs_export.csv"))
    tl = tl[tl["platform"].astype(str).str.lower() == "kalshi"].copy()
    tt = pd.read_csv(os.path.join(dd, "claude_handoff/real_tickets_export.csv"))
    tt = tt[tt["platform"].astype(str).str.lower() == "kalshi"].copy()
    tt["mult"] = num(tt["fill_price_or_mult"])
    placed = pd.to_datetime(tl["time_placed_utc"], utc=True, errors="coerce")
    tc = _tick_cols(tl["market_or_ticker"].tolist())
    L = pd.DataFrame({"ticket": tl["ticket_id"].values, "ticker": tl["market_or_ticker"].values,
                      "side": tl["side"].astype(str).str.lower().replace({"more": "yes", "less": "no"}).values,
                      "sport": tl["sport"].map(norm_sport).values, "result": tl["leg_result"].astype(str).str.lower().values,
                      "prot_flag": (tl["is_protected"].astype(str).str.lower() == "yes").values,
                      "placed_date": placed.dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d").values})
    L = pd.concat([L.reset_index(drop=True), tc], axis=1)
    L["date"] = L["ev_date"].fillna(L["placed_date"])
    L["leg_key"] = L["ticker"].astype(str) + "|" + L["side"]
    L["protected"] = (L["series"].astype(str).str.contains("PROT") | L["prot_flag"]).astype(int)
    L["ask"] = [price_map.get(k, np.nan) for k in L["leg_key"]]
    L["hit"] = np.where(L["result"] == "hit", 1.0, np.where(L["result"] == "miss", 0.0, np.nan))
    L["game"] = [f"{s}:{g}" if g else f"{s}:{d}" for s, g, d in zip(L["sport"], L["game_code"], L["date"])]
    L = L.drop_duplicates(["ticket", "leg_key"])
    tinfo = L.groupby("ticket").agg(n=("leg_key", "size"), date=("date", "max"), min_date=("date", "min"),
                                    noncore=("sport", lambda s: (~s.isin(CORE)).any()),
                                    unfinished=("result", lambda s: (~s.isin(["hit", "miss", "void"])).any()),
                                    n_prot=("protected", "sum"), priced_all=("ask", lambda s: s.notna().all())).reset_index()
    tinfo = tinfo.merge(tt[["ticket_id", "mult", "result", "status"]].rename(columns={"ticket_id": "ticket", "result": "ticket_result"}), on="ticket", how="left")
    elig = tinfo[(tinfo["date"] < CUTOFF) & (~tinfo["noncore"]) & (~tinfo["unfinished"]) & tinfo["priced_all"] &
                 tinfo["mult"].notna() & (tinfo["mult"] > 1.0)].copy()
    elig["cost"] = 1.0 / elig["mult"]
    elig = elig[elig["cost"] < 1.0]
    train_t = L[L["ticket"].isin(set(elig.loc[elig["date"] < FORWARD_START, "ticket"]))]
    rhos = estimate_rhos(train_t)
    rho_same = rhos["same"]["rho"]; rho_diff = rhos["diff"]["rho"]
    prot_tickets = elig[elig["n_prot"] > 0].copy()
    if args.smoke:
        prot_tickets = prot_tickets.head(8)
    total_target = 200000 if args.smoke else max(args.mc_trials, 2000000)
    strategies = [("keep", None), ("skip", None), ("repl_same_player_safer_else_keep", None), ("repl_other_similar_else_keep", None),
                  ("repl_other_similar_else_skip", None), ("switch_to_standard_same_line_else_keep", None),
                  ("skip", "gate20"), ("repl_other_similar_else_keep", "gate20")]
    per = int(math.ceil(total_target / max(1, len(prot_tickets) * len(strategies))))
    per = max(per, 2000 if args.smoke else 20000)
    alt_lookup = {}
    for r in prot_all.itertuples(index=False):
        d = {}
        for k in ["sp", "ss", "op"]:
            kk = getattr(r, f"{k}_key", None); aa = getattr(r, f"{k}_ask", np.nan); hh = getattr(r, f"{k}_hit", np.nan)
            if isinstance(kk, str) and pd.notna(aa):
                d[f"{k}_key"] = kk; d[f"{k}_ask"] = float(aa); d[f"{k}_hit"] = float(hh) if pd.notna(hh) else np.nan
        alt_lookup[r.leg_key] = d
    score = prot_oos.set_index("leg_key")["p_ens_bust"].to_dict()
    fold_of = prot_oos.set_index("leg_key")["fold_order"].to_dict()
    max_fo = prot_oos["fold_order"].max() if len(prot_oos) else 0
    main_prev_fwd = prot_oos[(prot_oos["kind"] == "wf") & prot_oos["sport"].isin(MAIN)]["p_ens_bust"].values
    thr_fwd = within_slice_threshold(main_prev_fwd, 0.20)
    gate20 = {}
    for k, s in score.items():
        fo = fold_of[k]
        if fo == max_fo:
            thr = thr_fwd
        else:
            thr = within_slice_threshold(prot_oos[(prot_oos["fold_order"] < fo) & prot_oos["sport"].isin(MAIN)]["p_ens_bust"].values, 0.20)
        gate20[k] = bool(np.isfinite(thr) and s >= thr)
    rows = []; trials_done = 0
    tstart = time.time()
    for ti, t in enumerate(prot_tickets.itertuples(index=False)):
        g = L[L["ticket"] == t.ticket]
        base_cost = float(t.cost)
        for si, (strat, gate) in enumerate(strategies):
            flags = gate20 if gate else {k: True for k in g["leg_key"]}
            mod, ratio, n_prot, n_changed = ticket_strategy_legs(g, strat, alt_lookup, flags)
            sname = strat + ("_gated20" if gate else "")
            fwd = bool(t.date >= FORWARD_START)
            if len(mod) == 0:
                rows.append({"ticket": t.ticket, "date": t.date, "strategy": sname, "n_legs": 0, "cost": 0.0, "mc_hit": 0.0,
                             "indep_hit": 0.0, "realized_hit": np.nan, "mc_return_per_stake": 0.0, "realized_return_per_stake": 0.0,
                             "n_prot": n_prot, "n_changed": n_changed, "trials": 0, "forward": fwd})
                continue
            cost = float(np.clip(base_cost * ratio, 1e-4, 0.999))
            asks = np.array([m[2] for m in mod], float)
            games = [m[1] for m in mod]
            hits = np.array([m[3] for m in mod], float)
            C = ticket_corr(games, rho_same, rho_diff)
            mc = sim_joint(C, asks, per, device, seed=1000 + ti * 17 + si)
            trials_done += per
            fee = float(kalshi_fee(cost))
            realized = float(np.all(hits == 1)) if np.isfinite(hits).all() else np.nan
            rows.append({"ticket": t.ticket, "date": t.date, "strategy": sname, "n_legs": len(mod),
                         "cost": cost, "fee": fee, "mc_hit": mc, "indep_hit": float(np.prod(asks)), "realized_hit": realized,
                         "mc_return_per_stake": mc / cost - 1 - fee / cost,
                         "realized_return_per_stake": (realized / cost - 1 - fee / cost) if np.isfinite(realized) else np.nan,
                         "n_prot": n_prot, "n_changed": n_changed, "trials": per, "forward": fwd, "mult": float(t.mult)})
    R = pd.DataFrame(rows)
    R.to_csv(os.path.join(args.out_dir, "stage4_ticket_mc.csv"), index=False)
    out = {"tickets": int(len(prot_tickets)), "eligible_tickets_all": int(len(elig)), "total_trials": int(trials_done),
           "trials_per_ticket_strategy": per, "rhos": rhos, "gate20_forward_threshold": thr_fwd,
           "pricing": "ticket cost = 1 / recorded real combined multiplier (fill_price_or_mult); modified tickets rescale cost by product(new leg asks)/product(old leg asks); fee = 0.07*cost*(1-cost) per contract",
           "dependence": "Gaussian copula with same-game / different-game residual correlations estimated on eligible tickets before 2026-12-18",
           "secs": round(time.time() - tstart, 1), "summary": {}}
    if len(R):
        for period, sub in [("all", R), ("forward", R[R["forward"]]), ("pre_forward", R[~R["forward"]])]:
            s = {}
            keep = sub[sub["strategy"] == "keep"].set_index("ticket")
            for strat, g in sub.groupby("strategy"):
                gi = g.set_index("ticket")
                common = gi.index.intersection(keep.index)
                d_mc = gi.loc[common, "mc_hit"].values - keep.loc[common, "mc_hit"].values
                d_ret = gi.loc[common, "mc_return_per_stake"].values - keep.loc[common, "mc_return_per_stake"].values
                dr = (gi.loc[common, "realized_return_per_stake"] - keep.loc[common, "realized_return_per_stake"]).dropna()
                if len(dr) >= 3:
                    tm, dfree, _, _ = min_cluster_t(dr.values, keep.loc[dr.index, "date"].values, dr.index.values)
                else:
                    tm = float("nan")
                s[strat] = {"tickets": int(len(g)), "mean_mc_joint_hit": float(g["mc_hit"].mean()),
                            "mean_indep_joint_hit": float(g["indep_hit"].mean()),
                            "realized_joint_hit": float(g["realized_hit"].mean()) if g["realized_hit"].notna().any() else None,
                            "mean_cost": float(g["cost"].mean()),
                            "mean_mc_return_per_stake": float(g["mc_return_per_stake"].mean()),
                            "mean_realized_return_per_stake": float(g["realized_return_per_stake"].mean()) if g["realized_return_per_stake"].notna().any() else None,
                            "delta_mc_hit_vs_keep": float(np.mean(d_mc)) if len(d_mc) else None,
                            "delta_mc_return_vs_keep": float(np.mean(d_ret)) if len(d_ret) else None,
                            "delta_realized_return_vs_keep": float(dr.mean()) if len(dr) else None,
                            "delta_realized_return_t_date_cluster": tm,
                            "tickets_changed": int((g["n_changed"] > 0).sum()), "protected_legs": int(g["n_prot"].sum()),
                            "protected_legs_changed": int(g["n_changed"].sum())}
            out["summary"][period] = s
    return out
