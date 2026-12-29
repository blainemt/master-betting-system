
    # ---------------- Stage B: consistency
    cons, cons_examples, ded = consistency_scan(Wt, team_meta, ev_scores, graded)
    port_rows = settle_portfolios(ded, team_meta, ev_scores, graded)
    settled_ports = [p for p in port_rows if p["settled"]]
    cons["executable_settlement"] = {"n_distinct": len(port_rows), "n_settled": len(settled_ports),
                                     "mean_realized_profit": float(np.mean([p["realized_profit"] for p in settled_ports])) if settled_ports else None,
                                     "n_realized_loss": int(sum(p["realized_profit"] < -1e-9 for p in settled_ports)),
                                     "mean_locked_profit_expected": float(np.mean([p["locked_profit_expected"] for p in port_rows])) if port_rows else None}
    cons["executable_by_type"] = {k: int(v) for k, v in pd.Series([p["type"] for p in port_rows]).value_counts().items()} if port_rows else {}
    log("consistency", json.dumps({k: cons[k] for k in ["yes_no", "winners", "spread_ladder", "total_ladder", "ml_vs_spread"]}, default=_jd)[:1500])

    tt_check = {"recorded_team_total_rows": int(len(TT)), "note": "team totals absent from snapshot export; no same-time comparison possible"}

    # ---------------- Stage C: strategies
    strat_rows = []
    core_mask = S_all.sport != "NCAAB"
    for nm, fn, desc in SINGLE_STRATS:
        pool = S_all[core_mask]
        try:
            sel = fn(pool).fillna(False).astype(bool)
        except Exception as e:
            log("strategy error", nm, e); continue
        g = pool[sel].copy()
        g = g.drop_duplicates(["ticker", "side"])
        if not len(g):
            continue
        g["strategy"] = nm; g["price"] = g.ask; g["real_price"] = True
        g["price_basis"] = "recorded_combo_leg_ask" if nm.startswith("S23") else "snapshot_decision_ask"
        strat_rows.append(g[["strategy", "sport", "event", "event_key", "gdate", "ticker", "side", "kind", "price", "win", "real_price", "price_basis"]])
    shadow_ncaab = {"settled_side_rows": int((S_all.sport == "NCAAB").sum()), "events": int(S_all[S_all.sport == "NCAAB"].event.nunique()),
                    "note": "NCAAB shadow-only; no team-score model (no NCAAB score history matched); excluded from promotion"}

    # parlays
    parlays = []
    def add_parlay(name, legs, price, win, gdate, event_key, basis, sport):
        parlays.append({"strategy": name, "sport": sport, "event": event_key, "event_key": event_key, "gdate": gdate, "ticker": "+".join(legs),
                        "side": "combo", "kind": "parlay", "price": price, "win": win, "real_price": True, "price_basis": basis})
    team_yes = S_all[(S_all.sport != "NCAAB") & S_all.kind.isin(["moneyline", "spread", "total"])].copy()
    pool = team_yes[(team_yes.edge_model >= 0.02)].sort_values(["gdate", "event", "ticker", "side"])
    pool = pool.drop_duplicates(["event", "kind"])
    for gd, g in pool.groupby("gdate"):
        g = g.reset_index(drop=True)
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                if g.event[i] == g.event[j]: continue
                if (i + j) % 3 != 0: continue
                price = g.ask[i] * g.ask[j]
                if price < 0.02: continue
                add_parlay("P01_2leg_team_team_diff_game_model_edge", [g.ticker[i] + ":" + g.side[i], g.ticker[j] + ":" + g.side[j]], price,
                           int(g.win[i] * g.win[j]), gd, g.event_key[i] + "|" + g.event_key[j], "product_of_asks_APPROX", g.sport[i])
    pool2 = team_yes[(team_yes.ask >= 0.55) & (team_yes.ask <= 0.80)].drop_duplicates(["event", "kind"]).sort_values(["gdate", "event", "ticker", "side"])
    for gd, g in pool2.groupby("gdate"):
        g = g.reset_index(drop=True)
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                if g.event[i] == g.event[j]: continue
                if (i * 7 + j) % 5 != 0: continue
                add_parlay("P02_2leg_team_team_diff_game_market_fav", [g.ticker[i] + ":" + g.side[i], g.ticker[j] + ":" + g.side[j]], g.ask[i] * g.ask[j],
                           int(g.win[i] * g.win[j]), gd, g.event_key[i] + "|" + g.event_key[j], "product_of_asks_APPROX", g.sport[i])

    def joint_hit_prob(sport, event, legs, n_sims=20000, seed=1):
        pr = preds.get((sport, event)); hk = home_of.get((sport, event))
        if pr is None or hk is None: return np.nan
        mu_h, mu_a = pr["ens"]; st = pr["stats"]["ens"]
        cov = np.array([[st["sd_home"] ** 2, st["cov"]], [st["cov"], st["sd_away"] ** 2]]) + np.eye(2) * 1e-6
        rs = np.random.default_rng(seed)
        try:
            sims = rs.multivariate_normal([mu_h, mu_a], cov, size=n_sims)
        except Exception:
            return np.nan
        hs = np.round(sims[:, 0]); as_ = np.round(sims[:, 1])
        ok = np.ones(n_sims, bool)
        for (ticker, side) in legs:
            m = team_meta[ticker]
            if m["kind"] == "total":
                y = (hs + as_) >= m["thr"]
            else:
                team_home = (m["sel_team"] == hk[0])
                ts, os_ = (hs, as_) if team_home else (as_, hs)
                if m["kind"] == "moneyline": y = ts > os_
                elif m["kind"] == "spread": y = (ts - os_) >= m["thr"]
                else: y = ts >= m["thr"]
            if side == "no": y = ~y
            ok &= y
        return float(ok.mean())
    for nm, kinds in [("P03_2leg_same_game_ml_total_joint_edge", ("moneyline", "total")), ("P04_2leg_same_game_spread_total_joint_edge", ("spread", "total")),
                      ("P10_2leg_same_game_ml_spread_joint", ("moneyline", "spread"))]:
        for (sport, event), g in team_yes[team_yes.kind.isin(kinds)].groupby(["sport", "event"]):
            a = g[g.kind == kinds[0]]; b = g[g.kind == kinds[1]]
            if not len(a) or not len(b): continue
            ra = a.iloc[(a.ask - 0.5).abs().argsort().values[:1]]
            rb = b.iloc[(b.ask - 0.5).abs().argsort().values[:1]]
            for _, x in ra.iterrows():
                for _, z in rb.iterrows():
                    if kinds == ("moneyline", "spread") and x.sel_is_home != z.sel_is_home:
                        continue
                    jp = joint_hit_prob(sport, event, [(x.ticker, x.side), (z.ticker, z.side)])
                    if not np.isfinite(jp): continue
                    price = float(x.ask * z.ask)
                    if jp - price - fee_of(price) < 0.02: continue
                    add_parlay(nm, [x.ticker + ":" + x.side, z.ticker + ":" + z.side], price, int(x.win * z.win), x.gdate, x.event_key, "product_of_asks_APPROX", sport)
    Wp = W[W.series.map(market_kind) == "prop"].copy()
    Wp = Wp.merge(dec[["event", "snapshot_id"]], on=["event", "snapshot_id"])
    prop_rows = []
    for r in Wp.itertuples():
        y = graded.get(r.ticker)
        if y is None: continue
        for side in ["yes", "no"]:
            ask = r.yes_ask if side == "yes" else r.no_ask
            if not (np.isfinite(ask) and 0.60 <= ask <= 0.85): continue
            prop_rows.append({"sport": r.sport, "event": r.event, "ticker": r.ticker, "side": side, "ask": float(ask),
                              "win": int(y) if side == "yes" else 1 - int(y)})
    PR = pd.DataFrame(prop_rows)
    log("graded prop side rows at decision snapshots", len(PR))
    if len(PR):
        for nm, cond in [("P05_2leg_team_prop_model_team", "model"), ("P06_2leg_team_prop_fav_team", "fav"), ("P08_2leg_team_prop_book_team", "book")]:
            if cond == "model": tp = team_yes[team_yes.edge_model >= 0.02]
            elif cond == "book": tp = team_yes[team_yes.edge_book >= 0.02]
            else: tp = team_yes[(team_yes.ask >= 0.55) & (team_yes.ask <= 0.85)]
            tp = tp.drop_duplicates(["event", "kind"])
            for x in tp.itertuples():
                pp = PR[PR.event == x.event]
                if not len(pp): continue
                pp = pp.iloc[(pp.ask - 0.72).abs().argsort().values[:2]]
                for z in pp.itertuples():
                    add_parlay(nm, [x.ticker + ":" + x.side, z.ticker + ":" + z.side], float(x.ask * z.ask), int(x.win * z.win), x.gdate, x.event_key,
                               "product_of_asks_APPROX_independence", x.sport)
    pool3 = team_yes[(team_yes.edge_model >= 0.01)].drop_duplicates(["event", "kind"]).sort_values(["gdate", "event", "ticker", "side"])
    for gd, g in pool3.groupby("gdate"):
        g = g.reset_index(drop=True)
        cnt = 0
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                for k in range(j + 1, len(g)):
                    if len({g.event[i], g.event[j], g.event[k]}) < 3: continue
                    cnt += 1
                    if cnt % 11 != 0: continue
                    add_parlay("P07_3leg_team_diff_games_model_edge", [g.ticker[i] + ":" + g.side[i], g.ticker[j] + ":" + g.side[j], g.ticker[k] + ":" + g.side[k]],
                               float(g.ask[i] * g.ask[j] * g.ask[k]), int(g.win[i] * g.win[j] * g.win[k]), gd,
                               g.event_key[i] + "|" + g.event_key[j], "product_of_asks_APPROX", g.sport[i])
    tk_export = pd.read_csv(os.path.join(dd, "real_tickets_export.csv"))
    tk_export = tk_export[tk_export.platform == "kalshi"].copy()
    tk_export["key"] = tk_export.ticket_id.astype(str).str.replace("KXMVECROSSCATEGORY0-", "KXMVECROSSCATEGORY-", regex=False)
    mult = dict(zip(tk_export.key, pd.to_numeric(tk_export.fill_price_or_mult, errors="coerce")))
    tks = pd.read_parquet(os.path.join(dd, "kalshi_combo_tickets.parquet"))
    cl = combo_legs.copy()
    cl["sport_u"] = cl.sport.astype(str).str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    cl["kind"] = cl.series.map(market_kind)
    cl["event"] = cl.market_ticker.str.split("-").str[1]
    cl["tdate"] = [parse_event(e)[0] for e in cl.event]
    for t, g in cl.groupby("ticker"):
        if not g.kind.isin(["moneyline", "spread", "total", "team_total"]).any(): continue
        if g.tdate.isna().any() or (g.tdate >= CUTOFF).any() or (~g.sport_u.isin(CORE)).any(): continue
        if (g.sport_u == "NCAAB").any(): continue
        res = tks[tks.ticker == t]
        if not len(res): continue
        tr = str(res.ticket_result.iloc[0])
        if tr not in ("yes", "no"): continue
        m = mult.get(t)
        if m is None or not np.isfinite(m) or m <= 1.0: continue
        price = 1.0 / m
        if not (0 < price < 1): continue
        add_parlay("P09_real_combos_with_team_legs", [t], float(price), int(tr == "yes"), pd.Timestamp(g.tdate.max()),
                   "|".join(sorted(set(g.sport_u + ":" + g.event))[:3]), "actual_combo_price", str(g.sport_u.iloc[0]))
    P = pd.DataFrame(parlays)
    log("parlay rows", len(P), P.strategy.value_counts().to_dict() if len(P) else {})

    SS = pd.concat([r for r in strat_rows if len(r)] + ([P] if len(P) else []), ignore_index=True)
    n_declared = len(SINGLE_STRATS) + len(PARLAY_STRATS)
    assert n_declared <= 40
    cands = eval_rows(SS, n_declared) if len(SS) else []
    present = {c["strategy"] for c in cands}
    for nm in [s[0] for s in SINGLE_STRATS] + [s[0] for s in PARLAY_STRATS]:
        if nm not in present:
            cands.append({"strategy": nm, "n": 0, "wins": 0, "losses": 0, "forward_n": 0, "forward_wins": 0, "forward_losses": 0, "forward_pnl": None,
                          "wf_clustered_t": None, "forward_clustered_t": None, "forward_p_one": None, "real_price": True, "pnl_per_contract": None, "price_basis": "none"})
    cands = apply_gate(cands, n_declared)
    desc_map = {nm: d for nm, fn, d in SINGLE_STRATS}; desc_map.update({nm: d for nm, d in PARLAY_STRATS})
    for c in cands: c["description"] = desc_map.get(c["strategy"])
    status_counts = {k: int(v) for k, v in pd.Series([c["status"] for c in cands]).value_counts().items()}
    log("strategy status", status_counts)
