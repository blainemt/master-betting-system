
# ----------------------------------------------------------------------------- stage C
def build_pool(lg, fwd_legs, leg_oos):
    a = lg[lg.outcome.isin(["hit", "miss"]) & lg.ask.notna()].copy()
    a["hit"] = (a.outcome == "hit").astype(int)
    a["src"] = "combo"
    cols = ["market_ticker", "sport", "side", "series", "event_date", "event", "teams", "sel", "thr_s", "ask", "hit", "kind", "prot", "src"]
    pool = a[cols]
    if len(fwd_legs):
        pool = pd.concat([pool, fwd_legs[cols]], ignore_index=True)
    pool = pool[(pool.ask > 0.01) & (pool.ask < 0.995)]
    pool = pool.sort_values("src").drop_duplicates(["market_ticker", "side"], keep="first").reset_index(drop=True)
    # sharp features from combo legs (already matched) or compute later: merge by market+side
    sh = lg.drop_duplicates(["market_ticker", "side"])[["market_ticker", "side"] + SHARP_COLS + ["sharp_matched", "devig", "sharp_minus_kalshi"]]
    pool = pool.merge(sh, on=["market_ticker", "side"], how="left")
    return pool

def attach_pool_sharp_and_model(pool, idx, code_map, leg_oos):
    need = pool.sharp_matched.isna()
    if need.any():
        sub = attach_sharp(pool[need].drop(columns=SHARP_COLS + ["sharp_matched", "devig", "sharp_minus_kalshi"]), idx, code_map)
        for c in SHARP_COLS + ["sharp_matched", "devig", "sharp_minus_kalshi"]:
            pool.loc[need, c] = sub[c].values
    pool["sharp_matched"] = pool.sharp_matched.fillna(0).astype(int)
    if len(leg_oos):
        key = leg_oos.drop_duplicates(["market_ticker", "side"]).set_index(["market_ticker", "side"])
        pm = key[["p_xgb_cuda", "p_cat_gpu", "p_torch_resid"]].mean(axis=1)
        pool["p_leg_model"] = [pm.get((a, b), np.nan) for a, b in zip(pool.market_ticker, pool.side)]
        pool["model_oos"] = pool.p_leg_model.notna().astype(int)
    else:
        pool["p_leg_model"] = np.nan; pool["model_oos"] = 0
    pool["p_leg_model"] = pool.p_leg_model.fillna(pool.ask)
    pool["p_sharp_adj"] = np.where(pool.sharp_matched == 1, 0.5 * pool.p_sharp_novig.fillna(pool.ask) + 0.5 * pool.ask, pool.ask)
    return pool

def make_rules(smoke):
    rules = []
    legs_opts = [2, 3, 4, 6] if smoke else [2, 3, 4, 5, 6, 8, 10, 12]
    maxg = [1, 2] if smoke else [1, 2, 3]
    sports = ["ex_ncaab", "NBA", "NHL"] if smoke else ["ex_ncaab", "NBA", "NHL", "NFL", "with_ncaab"]
    filters = ["none", "sharp_edge_ge_0", "sharp_veto_overpriced", "model_veto_bust", "sharp_or_model_veto", "high_prob_only",
               "protected_only", "protected_sharp_veto"]
    if smoke: filters = ["none", "sharp_veto_overpriced", "model_veto_bust"]
    for n in legs_opts:
        for mg in maxg:
            for sp in sports:
                for fl in filters:
                    rules.append({"n_legs": n, "max_legs_game": mg, "sport_filter": sp, "leg_filter": fl})
    return rules

def filter_pool(pool, rule, bust_cut):
    d = pool
    sp = rule["sport_filter"]
    if sp == "ex_ncaab": d = d[d.sport != "NCAAB"]
    elif sp == "with_ncaab": pass
    else: d = d[d.sport == sp]
    fl = rule["leg_filter"]
    if fl == "sharp_edge_ge_0":
        d = d[(d.sharp_matched == 1) & (d.sharp_minus_kalshi - fee_of(d.ask) >= 0)]
    elif fl in ("sharp_veto_overpriced", "protected_sharp_veto"):
        d = d[~((d.sharp_matched == 1) & (d.sharp_minus_kalshi < -0.02))]
    if fl in ("model_veto_bust", "sharp_or_model_veto"):
        d = d[d.p_leg_model >= bust_cut]
    if fl == "sharp_or_model_veto":
        d = d[~((d.sharp_matched == 1) & (d.sharp_minus_kalshi < -0.02))]
    if fl == "high_prob_only":
        d = d[d.ask >= 0.80]
    if fl in ("protected_only", "protected_sharp_veto"):
        d = d[(d.prot == 1) | (d.ask >= 0.85)]
    return d

def construct_for_rule(pool, rule, rng, per_slate):
    n = rule["n_legs"]; mg = rule["max_legs_game"]
    tickets = []
    for dt, g in pool.groupby("event_date"):
        if len(g) < n: continue
        idx = g.index.values
        ev = g.event.values
        tries = 0
        made = 0
        seen = set()
        while made < per_slate and tries < per_slate * 30:
            tries += 1
            pick = rng.choice(idx, size=min(len(idx), n * 3), replace=False)
            chosen = []
            cnt = {}
            for i in pick:
                e = ev[np.where(idx == i)[0][0]]
                if cnt.get(e, 0) >= mg: continue
                chosen.append(i); cnt[e] = cnt.get(e, 0) + 1
                if len(chosen) == n: break
            if len(chosen) < n: continue
            key = tuple(sorted(chosen))
            if key in seen: continue
            seen.add(key); made += 1
            tickets.append((dt, chosen))
    return tickets

def mc_independent(P, trials, device, seed):
    """P: (T, L) leg probs padded with 1. returns hit prob per ticket."""
    import torch
    g = torch.Generator(device=device); g.manual_seed(seed)
    Pt = torch.tensor(P, dtype=torch.float32, device=device)
    T, L = Pt.shape
    hits = torch.zeros(T, device=device)
    done = 0
    chunk = max(1, min(trials, int(2e7 // max(1, T * L))))
    while done < trials:
        c = min(chunk, trials - done)
        u = torch.rand((c, T, L), generator=g, device=device)
        ok = (u < Pt.unsqueeze(0)).all(dim=2)
        hits += ok.sum(dim=0).float()
        done += c
    return (hits / trials).cpu().numpy()

def stage_c(pool, device, smoke, target, fwd_start, seed=7):
    rng = np.random.default_rng(seed)
    rules = make_rules(smoke)
    per_slate = 3 if smoke else 12
    all_t = []
    for ri, rule in enumerate(rules):
        # bust cut computed per rule from pool distribution (pre-outcome? uses model preds only)
        bust_cut = float(pool.p_leg_model.quantile(0.15))
        d = filter_pool(pool, rule, bust_cut)
        tks = construct_for_rule(d, rule, rng, per_slate)
        for dt, chosen in tks:
            all_t.append((ri, dt, chosen))
    if not all_t:
        return pd.DataFrame(), [], 0, rules
    Lmax = max(r["n_legs"] for r in rules)
    T = len(all_t)
    P_model = np.ones((T, Lmax)); P_ask = np.ones((T, Lmax)); P_sharp = np.ones((T, Lmax))
    recs = []
    for i, (ri, dt, chosen) in enumerate(all_t):
        g = pool.loc[chosen]
        L = len(chosen)
        P_model[i, :L] = g.p_leg_model.values
        P_ask[i, :L] = g.ask.values
        P_sharp[i, :L] = g.p_sharp_adj.values
        price = float(np.prod(g.ask.values))
        fee = float(fee_of(price))
        cost = price + fee
        win = int(g.hit.min() == 1)
        recs.append({"rule": ri, **rules[ri], "slate_date": dt, "n": L, "price": price, "fee": fee, "cost": cost,
                     "net_multiple": 1.0 / cost, "win": win, "pnl": (1.0 / cost - 1.0) if win else -1.0,
                     "prod_ask": price, "has_ncaab": int((g.sport == "NCAAB").any()),
                     "share_sharp_matched": float(g.sharp_matched.mean()), "n_games": int(g.event.nunique()),
                     "real_asks": int(g.ask.notna().all())})
    R = pd.DataFrame(recs)
    per_ticket = max(1, int(math.ceil(target / (3.0 * T))))
    if smoke: per_ticket = min(per_ticket, 200)
    R["mc_p_model"] = mc_independent(P_model, per_ticket, device, seed)
    R["mc_p_ask"] = mc_independent(P_ask, per_ticket, device, seed + 1)
    R["mc_p_sharp"] = mc_independent(P_sharp, per_ticket, device, seed + 2)
    trials = 3 * per_ticket * T
    R["mc_trials_per_ticket_per_model"] = per_ticket
    log(f"stageC constructed tickets {T} rules {len(rules)} mc trials {trials}")
    return R, rules, trials, rules

def evaluate_rules(R, rules, fwd_start):
    cands = []
    if not len(R): return cands, 0
    groups = R.groupby("rule")
    n_tests = len(groups)
    for ri, g in groups:
        rule = rules[ri]
        wf = g[g.slate_date < fwd_start]
        fw = g[g.slate_date >= fwd_start]
        t_wf, p_wf = min_cluster_t(wf.pnl.values, wf.slate_date.astype(str).values, wf.n_games.values) if len(wf) else (None, None)
        t_fw, p_fw = min_cluster_t(fw.pnl.values, fw.slate_date.astype(str).values, fw.n_games.values) if len(fw) else (None, None)
        c = {"rule": ri, **rule, "n_tickets": int(len(g)), "wins": int(g.win.sum()), "losses": int((1 - g.win).sum()),
             "realized_hit": float(g.win.mean()), "mean_prod_ask": float(g.prod_ask.mean()),
             "mean_mc_p_model": float(g.mc_p_model.mean()), "mean_mc_p_ask": float(g.mc_p_ask.mean()), "mean_mc_p_sharp": float(g.mc_p_sharp.mean()),
             "roi_after_fee": float(g.pnl.mean()), "wf_n": int(len(wf)), "wf_roi": float(wf.pnl.mean()) if len(wf) else None,
             "wf_clustered_t": t_wf, "wf_p_one": p_wf,
             "forward_n": int(len(fw)), "forward_wins": int(fw.win.sum()), "forward_losses": int((1 - fw.win).sum()),
             "forward_roi": float(fw.pnl.mean()) if len(fw) else None, "forward_clustered_t": t_fw, "forward_p_one": p_fw,
             "has_ncaab": bool(g.has_ncaab.any()), "real_asks_only": bool(g.real_asks.all()),
             "share_sharp_matched": float(g.share_sharp_matched.mean())}
        cands.append(c)
    praw = np.array([c["forward_p_one"] if c["forward_p_one"] is not None else np.nan for c in cands])
    q = bh_qvalues(praw)
    for c, qq in zip(cands, q):
        pb = c["forward_p_one"]
        c["bonferroni_p"] = min(1.0, pb * n_tests) if pb is not None else None
        c["bh_q"] = float(qq) if np.isfinite(qq) else None
        fails = []
        if c["forward_n"] < GATE["forward_n_min"]: fails.append("forward_n<50")
        if c["forward_wins"] < GATE["forward_wins_min"]: fails.append("forward_wins<3")
        if c["forward_losses"] < GATE["forward_losses_min"]: fails.append("forward_losses<3")
        if c["wf_clustered_t"] is None or c["wf_clustered_t"] < GATE["wf_clustered_t_min"]: fails.append("wf_clustered_t<2")
        if c["forward_clustered_t"] is None or c["forward_clustered_t"] < GATE["forward_clustered_t_min"]: fails.append("forward_clustered_t<3")
        if c["bonferroni_p"] is None or c["bonferroni_p"] >= 0.05: fails.append("bonferroni")
        if c["bh_q"] is None or c["bh_q"] >= 0.05: fails.append("bh_q")
        if c["forward_roi"] is None or c["forward_roi"] <= 0: fails.append("forward_ev<=0")
        if not c["real_asks_only"]: fails.append("non_real_asks")
        if c["has_ncaab"] or c["sport_filter"] == "with_ncaab": fails.append("ncaab")
        c["gate_failures"] = fails
        if not fails: c["status"] = "PROMOTE"
        elif c["forward_roi"] is not None and c["forward_roi"] > 0 and c["roi_after_fee"] > 0 and "ncaab" not in fails: c["status"] = "SHADOW"
        else: c["status"] = "REJECT"
    return cands, n_tests
