
# -----------------------------------------------------------------------------
# Stage C: predeclared paper strategies
# -----------------------------------------------------------------------------
SINGLE_STRATS = [
    # name, predicate on candidate rows (side-level), description
    ("S01_model_edge_ge3c_all", lambda d: d.edge_model >= 0.03, "any team market/side, ensemble model p - ask - fee >= 3c"),
    ("S02_model_edge_ge6c_all", lambda d: d.edge_model >= 0.06, "any team market/side, model edge >= 6c"),
    ("S03_model_edge_ge3c_moneyline", lambda d: (d.edge_model >= 0.03) & (d.kind == "moneyline"), "moneyline model edge >= 3c"),
    ("S04_model_edge_ge3c_spread", lambda d: (d.edge_model >= 0.03) & (d.kind == "spread"), "spread model edge >= 3c"),
    ("S05_model_edge_ge3c_total", lambda d: (d.edge_model >= 0.03) & (d.kind == "total"), "game total model edge >= 3c"),
    ("S06_model_edge_ge3c_yes", lambda d: (d.edge_model >= 0.03) & (d.side == "yes"), "YES side model edge >= 3c"),
    ("S07_model_edge_ge3c_no", lambda d: (d.edge_model >= 0.03) & (d.side == "no"), "NO side model edge >= 3c"),
    ("S08_model_edge_ge3c_ask_20_60", lambda d: (d.edge_model >= 0.03) & (d.ask >= 0.20) & (d.ask < 0.60), "model edge >= 3c, ask 20-60c"),
    ("S09_model_edge_ge3c_ask_60_90", lambda d: (d.edge_model >= 0.03) & (d.ask >= 0.60) & (d.ask < 0.90), "model edge >= 3c, ask 60-90c"),
    ("S10_xgb_edge_ge4c", lambda d: d.edge_xgb >= 0.04, "XGBoost-only model edge >= 4c"),
    ("S11_cat_edge_ge4c", lambda d: d.edge_cat >= 0.04, "CatBoost-only model edge >= 4c"),
    ("S12_torch_edge_ge4c", lambda d: d.edge_torch >= 0.04, "PyTorch-only model edge >= 4c"),
    ("S13_all_models_agree_edge_ge2c", lambda d: (d.edge_xgb >= 0.02) & (d.edge_cat >= 0.02) & (d.edge_torch >= 0.02), "all three models edge >= 2c"),
    ("S14_book_open_edge_ge3c", lambda d: d.edge_book >= 0.03, "sportsbook OPEN no-vig p - ask - fee >= 3c"),
    ("S15_book_open_edge_ge5c", lambda d: d.edge_book >= 0.05, "sportsbook OPEN no-vig edge >= 5c"),
    ("S16_model_book_blend_edge_ge3c", lambda d: d.edge_blend >= 0.03, "predeclared blend 0.5*model + 0.5*book edge >= 3c"),
    ("S17_model_and_book_agree_edge_ge2c", lambda d: (d.edge_model >= 0.02) & (d.edge_book >= 0.02), "model and book both edge >= 2c"),
    ("S18_model_edge_ge3c_NBA", lambda d: (d.edge_model >= 0.03) & (d.sport == "NBA"), "NBA model edge >= 3c"),
    ("S19_model_edge_ge3c_NHL", lambda d: (d.edge_model >= 0.03) & (d.sport == "NHL"), "NHL model edge >= 3c"),
    ("S20_fade_model_disagrees_big", lambda d: (d.edge_model >= 0.08) & (d.ask >= 0.35) & (d.ask <= 0.65), "model edge >= 8c near coin-flip asks"),
    ("S21_home_ml_model_edge_ge3c", lambda d: (d.edge_model >= 0.03) & (d.kind == "moneyline") & (d.sel_is_home == 1), "home moneyline model edge >= 3c"),
    ("S22_under_total_model_edge_ge3c", lambda d: (d.edge_model >= 0.03) & (d.kind == "total") & (d.side == "no"), "under (NO on total) model edge >= 3c"),
    ("S23_team_total_model_edge_ge3c", lambda d: (d.edge_model >= 0.03) & (d.kind == "team_total"), "team total (recorded combo-leg asks) model edge >= 3c"),
    ("S24_market_baseline_all_yes_mid", lambda d: (d.side == "yes") & (d.ask >= 0.40) & (d.ask <= 0.60), "baseline: buy YES on team markets priced 40-60c"),
]
PARLAY_STRATS = [
    ("P01_2leg_team_team_diff_game_model_edge", "2 legs, team markets from different games, each model edge >= 2c, product-of-asks"),
    ("P02_2leg_team_team_diff_game_market_fav", "2 legs, team markets different games, each ask 55-80c, product-of-asks"),
    ("P03_2leg_same_game_ml_total_joint_edge", "same-game ML + total, joint bivariate model edge >= 2c, product-of-asks"),
    ("P04_2leg_same_game_spread_total_joint_edge", "same-game spread + total, joint model edge >= 2c, product-of-asks"),
    ("P05_2leg_team_prop_model_team", "team market (model edge >= 2c) + same-game player prop ask 60-85c, independence approx"),
    ("P06_2leg_team_prop_fav_team", "team market ask 55-85c + same-game player prop ask 60-85c, independence approx"),
    ("P07_3leg_team_diff_games_model_edge", "3 team-market legs from 3 different games, each model edge >= 1c"),
    ("P08_2leg_team_prop_book_team", "team market (book OPEN edge >= 2c) + same-game player prop ask 60-85c"),
    ("P09_real_combos_with_team_legs", "REAL Kalshi combos containing >= 1 team-market leg, actual combo price (1/multiplier)"),
    ("P10_2leg_same_game_ml_spread_joint", "same-game ML + spread (same team), joint model edge >= 2c"),
]

def contract_pnl(win, price):
    win = np.asarray(win, float); price = np.asarray(price, float)
    return win - price - fee_of(price)

def eval_rows(S, n_tests):
    out = []
    for nm in S.strategy.unique():
        g = S[S.strategy == nm]
        pnl = contract_pnl(g.win, g.price)
        cost = g.price + fee_of(g.price)
        wf = g.gdate < FWD_START; fw = ~wf
        t_wf, p_wf = min_cluster_t(pnl[wf.values], g.event_key[wf].values, g.gdate[wf].astype(str).values) if wf.sum() else (None, None)
        t_fw, p_fw = min_cluster_t(pnl[fw.values], g.event_key[fw].values, g.gdate[fw].astype(str).values) if fw.sum() else (None, None)
        out.append({"strategy": nm, "n": int(len(g)), "wins": int(g.win.sum()), "losses": int((1 - g.win).sum()),
                    "hit": float(g.win.mean()), "mean_price": float(g.price.mean()),
                    "pnl_per_contract": float(np.mean(pnl)), "roi_on_cost": float(np.sum(pnl) / np.sum(cost)) if np.sum(cost) > 0 else None,
                    "real_price": bool(g.real_price.all()), "price_basis": str(g.price_basis.iloc[0]),
                    "has_ncaab": bool((g.sport == "NCAAB").any()) if "sport" in g else False,
                    "wf_n": int(wf.sum()), "wf_pnl": float(np.mean(pnl[wf.values])) if wf.sum() else None, "wf_clustered_t": t_wf,
                    "forward_n": int(fw.sum()), "forward_wins": int(g.win[fw].sum()), "forward_losses": int((1 - g.win[fw]).sum()),
                    "forward_pnl": float(np.mean(pnl[fw.values])) if fw.sum() else None, "forward_clustered_t": t_fw, "forward_p_one": p_fw})
    return out

def apply_gate(cands, n_tests):
    praw = np.array([c["forward_p_one"] if c.get("forward_p_one") is not None else np.nan for c in cands])
    q = bh_qvalues(praw)
    for c, qq in zip(cands, q):
        pb = c.get("forward_p_one")
        c["bonferroni_p"] = min(1.0, pb * max(1, n_tests)) if pb is not None else None
        c["bh_q"] = float(qq) if np.isfinite(qq) else None
        fails = []
        if c["forward_n"] < GATE["forward_n_min"]: fails.append("forward_n<50")
        if c["forward_wins"] < GATE["forward_wins_min"]: fails.append("forward_wins<3")
        if c["forward_losses"] < GATE["forward_losses_min"]: fails.append("forward_losses<3")
        if c["wf_clustered_t"] is None or c["wf_clustered_t"] < 2.0: fails.append("wf_clustered_t<2")
        if c["forward_clustered_t"] is None or c["forward_clustered_t"] < 3.0: fails.append("forward_clustered_t<3")
        if c["bonferroni_p"] is None or c["bonferroni_p"] >= 0.05: fails.append("bonferroni")
        if c["bh_q"] is None or c["bh_q"] >= 0.05: fails.append("bh_q")
        fp = c.get("forward_pnl")
        if fp is None or fp <= 0: fails.append("forward_ev<=0")
        if not c.get("real_price", False): fails.append("not_real_market_price")
        if c.get("has_ncaab", False): fails.append("ncaab")
        c["gate_failures"] = fails
        allroi = c.get("pnl_per_contract")
        if not fails: c["status"] = "PROMOTE"
        elif fp is not None and fp > 0 and allroi is not None and allroi > 0 and "ncaab" not in fails and "not_real_market_price" not in fails:
            c["status"] = "PAPER"
        else: c["status"] = "REJECT"
    return cands
