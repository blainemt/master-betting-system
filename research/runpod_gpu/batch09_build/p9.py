
# ----------------------------------------------------------------------------- tickets
def build_tickets(tk, lg):
    lg = lg[lg.outcome.isin(["hit", "miss"])].copy()
    lg["hit"] = (lg.outcome == "hit").astype(int)
    g = lg.groupby("ticker")
    agg = pd.DataFrame({
        "n_legs": g.size(), "n_hit": g.hit.sum(), "ask_cov": g.ask.apply(lambda s: float(s.notna().mean())),
        "slate_date": g.event_date.min(), "last_date": g.event_date.max(),
    })
    agg["all_hit"] = (agg.n_hit == agg.n_legs).astype(int)
    u = agg[(agg.ask_cov == 1.0) & (agg.n_legs >= 2)].copy()
    legs_u = lg[lg.ticker.isin(u.index)].copy()
    return agg, u, legs_u

def sharp_leg_prob(legs, leg_oos):
    """Attach OOS leg model probability (fallback ask) and sharp-adjusted probability to ticket legs."""
    legs = legs.copy()
    if len(leg_oos):
        key = leg_oos.drop_duplicates(["market_ticker", "side"]).set_index(["market_ticker", "side"])
        for c in ["p_xgb_cuda", "p_cat_gpu", "p_torch_resid", "p_sharp_blend"]:
            if c in key:
                mp = key[c]
                legs[c] = [mp.get((a, b), np.nan) for a, b in zip(legs.market_ticker, legs.side)]
    for c in ["p_xgb_cuda", "p_cat_gpu", "p_torch_resid", "p_sharp_blend"]:
        if c not in legs: legs[c] = np.nan
        legs[c] = legs[c].fillna(legs.ask)
    legs["p_sharp_adj"] = np.where(legs.sharp_matched == 1, 0.5 * legs.p_sharp_novig.fillna(legs.ask) + 0.5 * legs.ask, legs.ask)
    legs["p_leg_model"] = legs[["p_xgb_cuda", "p_cat_gpu", "p_torch_resid"]].mean(axis=1)
    return legs

def ticket_features(legs_u):
    rows = []
    for t, g in legs_u.groupby("ticker"):
        n = len(g)
        asks = g.ask.values.astype(float)
        gc = g.event.value_counts()
        team_pairs = 0
        gg = g[g.kind == "player"]
        if len(gg):
            tc = gg.groupby(["event", gg.sel.astype(str).str.extract(r"^([A-Z]+)")[0].values]).size()
            team_pairs = float((tc * (tc - 1) / 2).sum())
        sg_pairs = float((gc * (gc - 1) / 2).sum())
        tot_pairs = max(1.0, n * (n - 1) / 2)
        sports = g.sport.value_counts(normalize=True)
        smk = g.sharp_minus_kalshi
        bust = 1 - g.p_leg_model.values
        rows.append({
            "ticker": t, "n_legs": n, "log_n": math.log(n),
            "log_prod_ask": float(np.log(clip(asks, 1e-3, 1)).sum()),
            "log_prod_cal": float(np.log(clip(g.cal_any.fillna(g.ask).values, 1e-3, 1)).sum()),
            "log_prod_sharp_adj": float(np.log(clip(g.p_sharp_adj.values, 1e-3, 1)).sum()),
            "log_prod_leg_model": float(np.log(clip(g.p_leg_model.values, 1e-3, 1)).sum()),
            "mean_ask": float(asks.mean()), "min_ask": float(asks.min()),
            "share_sharp_matched": float(g.sharp_matched.mean()),
            "sharp_disc_mean": float(smk.mean()) if smk.notna().any() else 0.0,
            "sharp_disc_min": float(smk.min()) if smk.notna().any() else 0.0,
            "sharp_disc_max": float(smk.max()) if smk.notna().any() else 0.0,
            "n_sharp_overpriced": int((smk < -0.02).sum()),
            "disp_mean": float(g.book_dispersion_std.mean()) if g.book_dispersion_std.notna().any() else 0.0,
            "worst_leg_bust_risk": float(np.max(bust)), "mean_leg_bust_risk": float(np.mean(bust)),
            "same_game_pair_share": sg_pairs / tot_pairs, "same_team_prop_pair_share": team_pairs / tot_pairs,
            "max_legs_game": int(gc.max()), "n_games": int(g.event.nunique()), "n_sports": int(g.sport.nunique()),
            "sport_entropy": float(-(sports * np.log(sports)).sum()),
            "share_prot": float(g.prot.mean()), "share_no": float((g.side == "NO").mean()),
            "share_ncaab": float((g.sport == "NCAAB").mean()),
            **{f"share_{s}": float((g.sport == s).mean()) for s in CORE},
        })
    F = pd.DataFrame(rows).set_index("ticker")
    F.columns = sanitize(F.columns)
    return F

def stage_b(u, F, device, gpu, smoke, n_blocks):
    df = u.join(F, how="inner").sort_values(["slate_date"]).reset_index()
    blocks = walk_forward_blocks(df.slate_date.values, n_blocks, 0.35)
    feats = [c for c in F.columns if c not in ("log_prod_ask",)]
    outs = []
    folds = []
    for fi, (d0, d1) in enumerate(blocks):
        # purge: training tickets must have their LAST leg date before test block start
        tr = df[df.last_date < d0]
        te = df[(df.slate_date >= d0) & (df.slate_date <= d1)]
        if len(tr) < 30 or len(te) < 5: continue
        Xtr = tr[feats].astype(np.float32).fillna(0.0); Xte = te[feats].astype(np.float32).fillna(0.0)
        ytr = tr.all_hit.values.astype(float)
        otr = tr.log_prod_ask.values; ote = te.log_prod_ask.values
        out = te[["ticker", "slate_date", "last_date", "n_legs", "all_hit", "share_ncaab", "log_prod_ask", "log_prod_cal",
                  "log_prod_sharp_adj", "log_prod_leg_model", "share_sharp_matched"]].copy()
        out["fold"] = fi
        out["p_prod_ask"] = np.exp(out.log_prod_ask)
        out["p_prod_cal"] = np.exp(out.log_prod_cal)
        out["p_prod_sharp_adj"] = np.exp(out.log_prod_sharp_adj)
        out["p_prod_leg_model"] = np.exp(out.log_prod_leg_model)
        bx = train_xgb(Xtr, ytr, otr, gpu, rounds=80 if smoke else 200, depth=3)
        out["p_xgb_joint"] = pred_xgb(bx, Xte, ote)
        bc = train_cat(Xtr, ytr, otr, gpu, iters=100 if smoke else 400)
        out["p_cat_joint"] = pred_cat(bc, Xte, ote)
        bt = train_torch(Xtr, ytr, otr, device, epochs=100 if smoke else 400, hidden=24, wd=3e-2)
        out["p_torch_joint"] = pred_torch(bt, Xte, ote, device)
        outs.append(out)
        folds.append({"fold": fi, "train_tickets": int(len(tr)), "test_tickets": int(len(te)), "test_start": str(d0.date()),
                      "test_end": str(d1.date()), "test_wins": int(te.all_hit.sum())})
        log(f"stageB fold {fi}: train {len(tr)} test {len(te)} {d0.date()}..{d1.date()}")
    J = pd.concat(outs, ignore_index=True) if outs else pd.DataFrame()
    return J, folds, feats

JOINT_MODELS = ["prod_ask", "prod_cal", "prod_sharp_adj", "prod_leg_model", "xgb_joint", "cat_joint", "torch_joint"]

def joint_scores(J, fwd_start):
    res = []
    if not len(J): return res
    for label, d in [("wf_oos_all", J), ("wf_oos_ex_ncaab", J[J.share_ncaab == 0]), ("forward", J[J.slate_date >= fwd_start]),
                     ("ncaab_shadow_only", J[J.share_ncaab > 0]), ("sharp_covered_tickets", J[J.share_sharp_matched > 0])]:
        row = {"slice": label, "tickets": int(len(d)), "wins": int(d.all_hit.sum()) if len(d) else 0}
        if len(d):
            row["realized_all_hit"] = float(d.all_hit.mean())
            for m in JOINT_MODELS:
                row[f"mean_{m}"] = float(d[f"p_{m}"].mean())
                row[f"brier_{m}"] = brier(d.all_hit, d[f"p_{m}"])
                row[f"logloss_{m}"] = logloss(d.all_hit, d[f"p_{m}"])
        res.append(row)
    return res
