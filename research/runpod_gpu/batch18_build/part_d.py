
# =============================================================================
# Stage A: direct spillover & fatigue market-mispricing audit
# =============================================================================
def slice_stats(d, side):
    n = len(d)
    r = {"n": int(n)}
    if n == 0:
        return r
    if side == "yes":
        win = d.yes_hit.astype(float).values; ask = d.yes_ask.values
    else:
        win = 1 - d.yes_hit.astype(float).values; ask = d.no_ask.values
    pnl = win - ask - kalshi_fee(ask)
    t, df = min_cluster_t(pnl, d.game.values, d.date.values)
    r.update({"hit_rate": float(win.mean()), "mean_ask": float(ask.mean()), "hit_minus_ask": float(win.mean() - ask.mean()),
              "ev_after_fee": float(pnl.mean()), "t_min_cluster": t, "p_one_sided": p_one_sided(t, df),
              "n_games": int(d.game.nunique()), "n_dates": int(d.date.nunique())})
    return r

def stage_a(D):
    G = D[D.graded].copy()
    out = []
    def add(label, d, side):
        r = slice_stats(d, side); r["slice"] = label; r["side"] = side.upper(); out.append(r)
    props = G[G.kind == "prop"]
    nba = props[props.sport == "NBA"]; nhl = props[props.sport == "NHL"]
    add("ALL props", props, "yes"); add("ALL props", props, "no")
    for sp, x in (("NBA", nba), ("NHL", nhl)):
        add(f"{sp} props teammate top-2 absent last game (prior-game proxy)", x[x.top2_absent_last1 == 1], "yes")
        add(f"{sp} props teammate top-2 absent last game (prior-game proxy)", x[x.top2_absent_last1 == 1], "no")
        add(f"{sp} props no top-2 teammate absent last game", x[x.top2_absent_last1 == 0], "yes")
        add(f"{sp} props absent-teammate usage share >= 15%", x[x.absent_last1_usage >= 0.15], "yes")
    add("NBA props teammate top-2 OUT on pregame injury report", nba[nba.top2_out_pregame == 1], "yes")
    add("NBA props teammate top-2 OUT on pregame injury report", nba[nba.top2_out_pregame == 1], "no")
    add("NBA props teammate top-2 OUT or Day-To-Day pregame", nba[(nba.top2_out_pregame == 1) | (nba.top2_dtd_pregame == 1)], "yes")
    add("NBA props no teammate OUT pregame (report available)", nba[(nba.inj_report_available == 1) & (nba.inj_out_n == 0)], "yes")
    add("NBA props pregame OUT usage share >= 15%", nba[nba.inj_out_usage >= 0.15], "yes")
    for sp, x in (("NBA", nba), ("NHL", nhl)):
        add(f"{sp} props player on B2B", x[x.is_b2b == 1], "no")
        add(f"{sp} props player on 3-in-4", x[x.three_in_four == 1], "no")
        add(f"{sp} props player on 4-in-6", x[x.four_in_six == 1], "no")
        add(f"{sp} props player rested >= 2 days", x[x.rest_days >= 3], "yes")
        add(f"{sp} heavy favorite props (YES>=80c) on B2B", x[(x.yes_ask >= 0.80) & (x.is_b2b == 1)], "no")
        add(f"{sp} heavy favorite props (YES>=80c) not B2B", x[(x.yes_ask >= 0.80) & (x.is_b2b == 0)], "no")
        add(f"{sp} props altitude visitor", x[x.altitude_visitor == 1], "no")
        add(f"{sp} props road trip length >= 3", x[x.away_streak_len >= 3], "no")
    if "minutes_last_7d" in props:
        for sp, x in (("NBA", nba), ("NHL", nhl)):
            q = x.minutes_last_7d.quantile(0.8)
            add(f"{sp} props high workload (minutes_last_7d top quintile >= {q:.0f})", x[x.minutes_last_7d >= q], "no")
    team = G[G.kind != "prop"]
    mlsp = team[team.kind.isin(["moneyline", "spread"])]
    add("Team ML/spread: rested (rest>=2d) vs B2B opponent", mlsp[(mlsp.opp_is_b2b == 1) & (mlsp.rest_days >= 2)], "yes")
    add("Team ML/spread: B2B team vs rested opponent", mlsp[(mlsp.is_b2b == 1) & (mlsp.opp_rest_days >= 2)], "yes")
    add("Team ML/spread: B2B team vs rested opponent", mlsp[(mlsp.is_b2b == 1) & (mlsp.opp_rest_days >= 2)], "no")
    add("Team ML: rested vs B2B opponent", mlsp[(mlsp.kind == "moneyline") & (mlsp.opp_is_b2b == 1) & (mlsp.rest_days >= 2)], "yes")
    add("Team ML/spread: rest_diff >= +2 days", mlsp[mlsp.rest_diff_days >= 2], "yes")
    add("Team ML/spread: rest_diff <= -2 days", mlsp[mlsp.rest_diff_days <= -2], "no")
    tot = team[team.kind == "total"]
    add("Game total: both teams B2B -> Under (NO)", tot[tot.both_b2b == 1], "no")
    add("Game total: any team B2B -> Under (NO)", tot[tot.any_b2b == 1], "no")
    add("Game total: either team 3-in-4 -> Under (NO)", tot[tot.either_3in4 == 1], "no")
    add("Game total: no team B2B", tot[tot.any_b2b == 0], "no")
    add("Game total: altitude venue", tot[tot.altitude_venue == 1], "yes")
    add("Team ML/spread: altitude visitor", mlsp[mlsp.altitude_visitor == 1], "yes")
    add("Team ML/spread: road trip length >= 3", mlsp[mlsp.away_streak_len >= 3], "yes")
    add("Team ML/spread: road trip length >= 3", mlsp[mlsp.away_streak_len >= 3], "no")
    add("NBA team markets: own top-2 OUT pregame", team[(team.sport == "NBA") & (team.top2_out_pregame == 1)], "no")
    add("NBA team markets: opponent top-2 OUT pregame", team[(team.sport == "NBA") & (team.top2_out_opp == 1)], "yes")
    add("Team markets: own top-2 absent last game", team[team.top2_absent_last1 == 1], "no")
    # sportsbook gap slices
    bk = G[G.p_book_yes.notna()]
    add("Sportsbook p_yes - Kalshi mid >= 3c", bk[bk.book_gap_yes >= 0.03], "yes")
    add("Sportsbook p_yes - Kalshi mid <= -3c", bk[bk.book_gap_yes <= -0.03], "no")
    lad = G[G.p_ladder_loo.notna()]
    add("Ladder: leave-one-out p - mid >= 3c", lad[(lad.p_ladder_loo - lad.mid) >= 0.03], "yes")
    add("Ladder: mid - leave-one-out p >= 3c", lad[(lad.mid - lad.p_ladder_loo) >= 0.03], "no")
    return out

# =============================================================================
# Stage B: market-anchored walk-forward models + ablation
# =============================================================================
GROUPS = {
    "fatigue": ["is_b2b", "opp_is_b2b", "rest_days", "opp_rest_days", "rest_diff_days", "games_in_last_4d", "games_in_last_6d",
                "three_in_four", "four_in_six", "away_streak_len", "home_away", "altitude_venue", "altitude_visitor",
                "both_b2b", "any_b2b", "either_3in4", "minutes_last_3g", "minutes_last_7d", "player_mpg_prior", "workload_rel"],
    "spillover": ["absent_last1_usage", "absent_last2_usage", "absent_last1_n", "top2_absent_last1", "inj_report_available",
                  "inj_out_usage", "inj_dtd_usage", "inj_out_n", "top2_out_pregame", "top2_dtd_pregame", "inj_out_usage_opp",
                  "top2_out_opp", "team_missing_usage_share", "top2_missing"],
    "ladder": ["p_ladder_loo", "loo_resid_mid", "n_rungs", "loo_available"],
    "sportsbook": ["p_book_yes", "book_gap_yes", "book_available", "book_age_min"],
}
BASE_FEATS = ["logit_yes_ask", "spread_yes", "thr", "minutes_to_tip", "is_prop", "is_nba", "is_nhl", "is_nfl", "is_ncaab",
              "k_moneyline", "k_spread", "k_total", "k_team_total"]
ABLATIONS = {
    "market_only": [],
    "market+fatigue": ["fatigue"],
    "market+spillover": ["spillover"],
    "market+ladder": ["ladder"],
    "market+sportsbook": ["sportsbook"],
    "full_stack": ["fatigue", "spillover", "ladder", "sportsbook"],
}

def prep_features(D):
    D = D.copy()
    for g, cols in GROUPS.items():
        for c in cols:
            if c not in D:
                D[c] = np.nan
    D["logit_yes_ask"] = logit(D.yes_ask.values)
    D["is_prop"] = (D.kind == "prop").astype(int)
    for sp in ("nba", "nhl", "nfl", "ncaab"):
        D[f"is_{sp}"] = (D.sport == sp.upper()).astype(int)
    for k in ("moneyline", "spread", "total", "team_total"):
        D[f"k_{k}"] = (D.kind == k).astype(int)
    D["loo_available"] = D.p_ladder_loo.notna().astype(int)
    D["book_available"] = D.p_book_yes.notna().astype(int)
    D["workload_rel"] = D.minutes_last_7d / (D.player_mpg_prior * 3.5).replace(0, np.nan)
    D["graded"] = D.yes_hit.isin([0, 1]) & ~D.void.fillna(False).astype(bool)
    return D

def feat_cols(groups):
    cols = list(BASE_FEATS)
    for g in groups:
        cols += GROUPS[g]
    return cols

def X_of(D, cols):
    return D[cols].apply(pd.to_numeric, errors="coerce").astype(float).values

def fit_predict_all(Xtr, ytr, btr, Xte, bte, device, gpu, smoke):
    preds = {}
    try:
        preds["xgb"] = xgb_fit_predict(Xtr, ytr, btr, Xte, bte, gpu, 100 if smoke else 300)
    except Exception as e:
        log("xgb failed", repr(e)[:200])
    try:
        preds["cat"] = cat_fit_predict(Xtr, ytr, btr, Xte, bte, gpu, 120 if smoke else 400)
    except Exception as e:
        log("cat failed", repr(e)[:200])
    try:
        net = ResidualNet(device, seed=18, epochs=25 if smoke else 80).fit(Xtr, ytr, btr)
        preds["nn"] = net.predict(Xte, bte)
    except Exception as e:
        log("nn failed", repr(e)[:200])
    if preds:
        preds["ensemble"] = np.mean(np.vstack(list(preds.values())), axis=0)
    return preds

def walk_forward(D, device, gpu, smoke=False):
    G = D[D.graded].copy().reset_index(drop=True)
    y = G.yes_hit.values.astype(float)
    base = logit(G.yes_ask.values)
    dates = sorted(G.date.unique())
    start_idx = max(2, int(len(dates) * 0.3))
    n_blocks = 3 if smoke else 6
    blocks = [b for b in np.array_split(np.array(dates[start_idx:]), n_blocks) if len(b)]
    models = ["xgb", "cat", "nn", "ensemble"]
    for ab in ABLATIONS:
        if ab == "market_only":
            continue
        for m in models:
            G[f"p_{ab}_{m}"] = np.nan
    G["fold"] = np.nan
    folds = []
    for bi, b in enumerate(blocks):
        c = str(b[0])
        te = G.date.isin(set(b)).values
        tr = (G.date < c).values
        if tr.sum() < 200 or te.sum() == 0:
            continue
        info = {"fold": bi, "cutoff": c, "test_dates": [str(b[0]), str(b[-1])], "n_train": int(tr.sum()), "n_test": int(te.sum()),
                "train_max_date": str(G.date[tr].max())}
        assert info["train_max_date"] < c
        for ab, groups in ABLATIONS.items():
            if ab == "market_only":
                continue
            cols = feat_cols(groups)
            X = X_of(G, cols)
            preds = fit_predict_all(X[tr], y[tr], base[tr], X[te], base[te], device, gpu, smoke)
            for m, p in preds.items():
                G.loc[te, f"p_{ab}_{m}"] = p
        G.loc[te, "fold"] = bi
        folds.append(info)
        log("fold", bi, c, "train", int(tr.sum()), "test", int(te.sum()))
    return G, folds

def stage_b_metrics(G):
    O = G[G.fold.notna()].copy()
    models = ["xgb", "cat", "nn", "ensemble"]
    def cmp(d):
        r = {"n": int(len(d))}
        if not len(d):
            return r
        yy = d.yes_hit.values.astype(float)
        r["brier_ask"] = brier(yy, d.yes_ask.values); r["logloss_ask"] = logloss(yy, d.yes_ask.values)
        r["brier_mid"] = brier(yy, d.mid.values); r["logloss_mid"] = logloss(yy, d.mid.values)
        for ab in ABLATIONS:
            if ab == "market_only":
                continue
            for m in models:
                p = d[f"p_{ab}_{m}"].values; ok = np.isfinite(p)
                if ok.sum():
                    r[f"logloss_{ab}_{m}"] = logloss(yy[ok], p[ok])
                    r[f"brier_{ab}_{m}"] = brier(yy[ok], p[ok])
            p = d[f"p_{ab}_ensemble"].values; ok = np.isfinite(p)
            if ok.sum() > 5:
                dl = (-(yy * np.log(np.clip(p, 1e-6, 1)) + (1 - yy) * np.log(np.clip(1 - p, 1e-6, 1)))) - \
                     (-(yy * np.log(np.clip(d.yes_ask.values, 1e-6, 1)) + (1 - yy) * np.log(np.clip(1 - d.yes_ask.values, 1e-6, 1))))
                t, df = min_cluster_t(dl[ok], d.game.values[ok], d.date.values[ok])
                r[f"dll_ens_minus_ask_{ab}"] = float(np.mean(dl[ok]))
                r[f"dll_t_{ab}"] = t
        return r
    out = {"oos_contracts": int(len(O)), "overall": cmp(O), "segments": {}}
    segs = {
        "NBA_props": (O.sport == "NBA") & (O.kind == "prop"),
        "NHL_props": (O.sport == "NHL") & (O.kind == "prop"),
        "team_markets": O.kind != "prop",
        "mid_range_25_75c": (O.yes_ask >= 0.25) & (O.yes_ask <= 0.75),
        "NBA_team_markets": (O.sport == "NBA") & (O.kind != "prop"),
        "NHL_team_markets": (O.sport == "NHL") & (O.kind != "prop"),
        "NFL_team_markets": (O.sport == "NFL"),
        "NCAAB_shadow": (O.sport == "NCAAB"),
        "top2_missing_props": (O.kind == "prop") & (O.top2_missing == 1),
        "b2b_any": (O.is_b2b == 1),
    }
    for k, m in segs.items():
        out["segments"][k] = cmp(O[m])
    # ablation table (ensemble)
    tab = []
    for ab in ABLATIONS:
        row = {"ablation": ab, "features": feat_cols(ABLATIONS[ab])}
        for seg, r in [("overall", out["overall"])] + list(out["segments"].items()):
            if ab == "market_only":
                row[f"{seg}_logloss"] = r.get("logloss_ask"); row[f"{seg}_brier"] = r.get("brier_ask")
            else:
                row[f"{seg}_logloss"] = r.get(f"logloss_{ab}_ensemble"); row[f"{seg}_brier"] = r.get(f"brier_{ab}_ensemble")
                row[f"{seg}_dll_vs_ask"] = r.get(f"dll_ens_minus_ask_{ab}"); row[f"{seg}_dll_t"] = r.get(f"dll_t_{ab}")
        tab.append(row)
    out["ablation_table"] = tab
    return out
