
# =============================================================================
# Stage C: predeclared strategies (<= 35) on real Kalshi asks + GPU Monte Carlo
# =============================================================================
def strategies_def():
    S = []
    def add(name, desc, side, **kw):
        S.append(dict(name=name, desc=desc, side=side, **kw))
    add("SP01_yes_prop_top2_absent_last1", "Prop YES when a top-2 usage teammate missed the team's previous game (prior-game proxy)", "yes", scope="prop", f="top2_absent_last1")
    add("SP02_yes_prop_top2_out_pregame", "NBA prop YES when a top-2 usage teammate is OUT on the pregame injury report", "yes", scope="prop", f="top2_out_pregame")
    add("SP03_yes_prop_absent_usage15", "Prop YES when absent-last-game teammates hold >= 15% usage share", "yes", scope="prop", usage_abs=0.15)
    add("SP04_yes_prop_inj_out_usage15", "NBA prop YES when pregame-OUT teammates hold >= 15% usage share", "yes", scope="prop", usage_inj=0.15)
    add("SP05_yes_prop_top2_missing_mid", "Prop YES 25-75c when top-2 teammate missing (pregame OUT or absent last game)", "yes", scope="prop", f="top2_missing", lo=0.25, hi=0.75)
    add("SP06_no_prop_top2_missing", "Prop NO when top-2 teammate missing (market overreaction check)", "no", scope="prop", f="top2_missing")
    add("SP07_yes_nba_prop_top2_dtd", "NBA prop YES when top-2 teammate Day-To-Day pregame", "yes", scope="prop", f="top2_dtd_pregame", sport="NBA")
    add("SP08_yes_prop_top2_absent_stack_book", "Prop YES, top-2 teammate missing, sportsbook p_yes >= Kalshi mid", "yes", scope="prop", f="top2_missing", book_ge=0.0)
    add("FT09_no_prop_b2b", "Prop NO when player's team is on a back-to-back", "no", scope="prop", f="is_b2b")
    add("FT10_no_prop_3in4", "Prop NO when player's team plays 3rd game in 4 nights", "no", scope="prop", f="three_in_four")
    add("FT11_no_prop_4in6", "Prop NO when player's team plays 4th game in 6 nights", "no", scope="prop", f="four_in_six")
    add("FT12_no_fav80_prop_b2b", "Heavy favorite prop (YES>=80c) on B2B: buy NO", "no", scope="prop", f="is_b2b", lo=0.80, hi=1.0)
    add("FT13_no_fav80_prop_3in4", "Heavy favorite prop (YES>=80c) on 3-in-4: buy NO", "no", scope="prop", f="three_in_four", lo=0.80, hi=1.0)
    add("FT14_no_prop_high_workload7d", "Prop NO when player minutes_last_7d in top quintile (history median threshold from WF)", "no", scope="prop", workload=True)
    add("FT15_yes_prop_rested", "Prop YES when player's team rested >= 2 days (rest_days>=3)", "yes", scope="prop", rest_ge=3)
    add("FT16_no_prop_roadtrip3", "Prop NO when team on road trip of >= 3 consecutive away games", "no", scope="prop", road_ge=3)
    add("FT17_no_prop_altitude_visitor", "Prop NO when visiting an altitude venue (DEN/UTA/COL)", "no", scope="prop", f="altitude_visitor")
    add("TM18_yes_mlspread_rested_vs_b2b", "Team ML/spread YES: rested team (rest>=2d) vs B2B opponent", "yes", scope="mlspread", rested_vs_b2b=True)
    add("TM19_no_mlspread_b2b_vs_rested", "Team ML/spread NO: B2B team vs rested opponent", "no", scope="mlspread", b2b_vs_rested=True)
    add("TM20_yes_ml_rest_diff2", "Team ML/spread YES when rest_diff >= +2 days", "yes", scope="mlspread", rdiff_ge=2)
    add("TM21_no_total_both_b2b", "Game total NO (Under) when both teams on B2B", "no", scope="total", f="both_b2b")
    add("TM22_no_total_any_b2b", "Game total NO (Under) when either team on B2B", "no", scope="total", f="any_b2b")
    add("TM23_no_total_either_3in4", "Game total NO (Under) when either team on 3-in-4", "no", scope="total", f="either_3in4")
    add("TM24_no_mlspread_altitude_visitor", "Team ML/spread NO for altitude visitor", "no", scope="mlspread", f="altitude_visitor")
    add("TM25_no_team_own_top2_out", "NBA team ML/spread NO when own top-2 OUT pregame", "no", scope="mlspread", f="top2_out_pregame", sport="NBA")
    add("TM26_yes_team_opp_top2_out", "NBA team ML/spread YES when opponent top-2 OUT pregame", "yes", scope="mlspread", f="top2_out_opp", sport="NBA")
    add("MD27_yes_full_edge2", "Full-stack ensemble YES edge >= 2c (OOS folds)", "yes", model="full_stack", edge=0.02, oos=True)
    add("MD28_no_full_edge2", "Full-stack ensemble NO edge >= 2c (OOS folds)", "no", model="full_stack", edge=0.02, oos=True)
    add("MD29_yes_full_edge4", "Full-stack ensemble YES edge >= 4c (OOS folds)", "yes", model="full_stack", edge=0.04, oos=True)
    add("MD30_no_full_edge4", "Full-stack ensemble NO edge >= 4c (OOS folds)", "no", model="full_stack", edge=0.04, oos=True)
    add("MD31_yes_fatigue_edge3", "Market+fatigue ensemble YES edge >= 3c (OOS folds)", "yes", model="market+fatigue", edge=0.03, oos=True)
    add("MD32_no_spillover_edge3", "Market+spillover ensemble NO edge >= 3c (OOS folds)", "no", model="market+spillover", edge=0.03, oos=True)
    add("MD33_yes_full_edge2_mid", "Full-stack ensemble YES edge >= 2c, mid-range 25-75c (OOS folds)", "yes", model="full_stack", edge=0.02, lo=0.25, hi=0.75, oos=True)
    add("BK34_yes_book_gap3", "Sportsbook as-of p_yes - Kalshi mid >= 3c: buy YES", "yes", book_ge=0.03)
    add("CB35_2leg_crossgame_spill_fatigue_APPROX", "APPROX 2-leg cross-game combo: SP01-type leg + FT09-type leg same date, priced at product of asks", "combo")
    return S

def select(S, G, wl_thr):
    side = S["side"]
    if side == "combo":
        return combo_rows(G)
    d = G[G.graded].copy()
    if S.get("oos"):
        d = d[d.fold.notna()]
    sc = S.get("scope")
    if sc == "prop": d = d[d.kind == "prop"]
    elif sc == "mlspread": d = d[d.kind.isin(["moneyline", "spread"])]
    elif sc == "total": d = d[d.kind == "total"]
    if S.get("sport"): d = d[d.sport == S["sport"]]
    if "f" in S: d = d[d[S["f"]] == 1]
    if "usage_abs" in S: d = d[d.absent_last1_usage >= S["usage_abs"]]
    if "usage_inj" in S: d = d[d.inj_out_usage >= S["usage_inj"]]
    if "lo" in S: d = d[(d.yes_ask >= S["lo"]) & (d.yes_ask <= S["hi"])]
    if "rest_ge" in S: d = d[d.rest_days >= S["rest_ge"]]
    if "road_ge" in S: d = d[d.away_streak_len >= S["road_ge"]]
    if S.get("workload"): d = d[d.minutes_last_7d >= wl_thr]
    if S.get("rested_vs_b2b"): d = d[(d.opp_is_b2b == 1) & (d.rest_days >= 2)]
    if S.get("b2b_vs_rested"): d = d[(d.is_b2b == 1) & (d.opp_rest_days >= 2)]
    if "rdiff_ge" in S: d = d[d.rest_diff_days >= S["rdiff_ge"]]
    if "book_ge" in S: d = d[d.book_gap_yes.notna() & (d.book_gap_yes >= S["book_ge"])]
    if S.get("model"):
        col = f"p_{S['model']}_ensemble"
        p = d[col]
        if side == "yes":
            d = d[p.notna() & ((p - d.yes_ask) >= S["edge"])]
        else:
            d = d[p.notna() & (((1 - p) - d.no_ask) >= S["edge"])]
    d = d.copy()
    if side == "yes":
        d["price"] = d.yes_ask; d["win"] = d.yes_hit.astype(float)
    else:
        d["price"] = d.no_ask; d["win"] = 1 - d.yes_hit.astype(float)
    d["cost_allin"] = d.price + kalshi_fee(d.price.values)
    d["pnl"] = d.win - d.cost_allin
    d["ladder"] = d.ticker
    return d

def combo_rows(G):
    a = G[G.graded & (G.kind == "prop") & (G.top2_missing == 1)].copy()
    b = G[G.graded & (G.kind == "prop") & (G.is_b2b == 1)].copy()
    rows = []
    for dt, ga in a.groupby("date"):
        gb = b[(b.date == dt)]
        if not len(gb):
            continue
        ga = ga.sort_values("yes_ask", ascending=False).drop_duplicates("game").head(3)
        gb = gb.sort_values("no_ask", ascending=False).drop_duplicates("game").head(3)
        for ra in ga.itertuples(index=False):
            for rb in gb.itertuples(index=False):
                if ra.game == rb.game:
                    continue
                price = ra.yes_ask * rb.no_ask
                win = float(ra.yes_hit) * (1 - float(rb.yes_hit))
                rows.append(dict(date=dt, game=ra.game + "+" + rb.game, ladder=ra.ticker + "+" + rb.ticker, price=price,
                                 cost_allin=price + float(kalshi_fee(price)), win=win, pnl=win - price - float(kalshi_fee(price))))
    return pd.DataFrame(rows, columns=["date", "game", "ladder", "price", "cost_allin", "win", "pnl"])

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
            r.update({"t_game": tg, "t_date": td, "t_min_cluster": t, "p_one_sided": p_one_sided(t, df),
                      "n_games": int(dd.game.nunique()), "n_dates": int(dd.date.nunique()), "hit_rate": float(dd.win.mean())})
            eq = np.cumsum(dd.sort_values(["date", "game"], kind="mergesort").pnl.values)
            r["max_drawdown"] = float(np.max(np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])))
        out[seg] = r
    return out

def evaluate(G, forward_start):
    SDEF = strategies_def()
    assert len(SDEF) <= 35
    props = G[G.graded & (G.kind == "prop") & (G.date < forward_start)]
    wl_thr = float(props.minutes_last_7d.quantile(0.8)) if props.minutes_last_7d.notna().any() else np.inf
    results = []
    for S in SDEF:
        d = select(S, G, wl_thr)
        rec = {"name": S["name"], "desc": S["desc"], "side": S["side"],
               "pricing": "APPROX_PRODUCT_OF_ASKS" if S["side"] == "combo" else "REAL_KALSHI_ASK",
               "uses_model": bool(S.get("model")), "summary": summarize(d, forward_start) if len(d) else {"all": {"n": 0}, "wf": {"n": 0}, "forward": {"n": 0}}}
        fs = {}
        for mult in (0.5, 1.0, 1.5, 2.0):
            if len(d):
                fee = d.cost_allin - d.price
                pnl = d.pnl + fee * (1 - mult)
                fs[str(mult)] = {"ev_all": float(pnl.mean()), "ev_forward": float(pnl[d.date >= forward_start].mean()) if (d.date >= forward_start).any() else None}
        rec["fee_sensitivity"] = fs
        rec["ncaab_share"] = float((d.sport == "NCAAB").mean()) if (len(d) and "sport" in d) else 0.0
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
    return results, {"workload_top_quintile_minutes_last_7d": wl_thr}

def mc_stage(results, device, trials_total):
    """GPU date-cluster bootstrap + date-order drawdown permutations on real settled bets."""
    import torch
    gen = torch.Generator(device=device).manual_seed(1818)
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
        rec = {"name": r["name"], "n_bets": int(n), "n_date_clusters": int(Gd), "bootstrap_reps": int(len(means)),
               "boot_mean": float(means.mean()), "boot_sd": float(means.std()),
               "boot_p05": float(torch.quantile(means, 0.05)), "boot_p95": float(torch.quantile(means, 0.95)),
               "boot_prob_ev_positive": float((means > 0).float().mean())}
        P = min(2000, max(200, B // 10))
        order = torch.argsort(torch.rand((P, Gd), generator=gen, device=device), dim=1)
        sums = torch.tensor([float(pnl[torch.tensor(x, device=device)].sum()) for x in idx_lists], device=device)
        cs = torch.cumsum(sums[order], dim=1)
        peak = torch.cummax(torch.cat([torch.zeros(P, 1, device=device), cs], dim=1), dim=1).values[:, 1:]
        dd_ = (peak - cs).max(dim=1).values
        rec["perm_drawdown_median"] = float(dd_.median()); rec["perm_drawdown_p95"] = float(torch.quantile(dd_, 0.95))
        done += P * n
        # fee sensitivity MC: pnl at 1.5x fees
        fee = torch.tensor((d.cost_allin - d.price).values, dtype=torch.float32, device=device)
        rec["boot_mean_fee_x1_5"] = float((means - 0.5 * fee.mean()))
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
        return "NA"
    try:
        if not np.isfinite(x):
            return "NA"
    except Exception:
        return str(x)
    return f"{x:.{nd}f}"
