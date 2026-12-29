from part_b import *
import json


def load_travel_shadow():
    rows = []
    with open(ROOT / "research/cbb_track_2026-11-30/shadow/forecasts.jsonl", errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("record_type", "forecast") != "forecast":
                continue
            rows.append((str(r.get("game_id")), r.get("observed_at"), r.get("start_utc"), r.get("mean_margin"), r.get("sd_margin"),
                         r.get("mean_total"), r.get("sd_total"), r.get("p_home_win")))
    t = pd.DataFrame(rows, columns=["game_id", "obs", "start", "tv_m", "tv_sd_m", "tv_t", "tv_sd_t", "tv_ph"])
    t["obs"] = pd.to_datetime(t["obs"], utc=True, format="mixed"); t["start"] = pd.to_datetime(t["start"], utc=True, format="mixed")
    t = t[t["obs"] < t["start"]].sort_values("obs").groupby("game_id", as_index=False).last()
    return t


def kalshi_ladder_anchor(contracts):
    from scipy.stats import norm
    c = contracts
    out = {}
    for gid, g in c.groupby("game_id"):
        rec = {}
        sp = g[(g["series"] == "KXNCAAMBSPREAD") & (g["mid"] > 0.03) & (g["mid"] < 0.97)]
        if len(sp) >= 3:
            sd = float(g["sd_margin"].iloc[0])
            rec["lad_m"] = float(np.median(sp["side"] * (sp["strike"] + 0.5 - sd * norm.ppf(1 - sp["mid"]))))
        to = g[(g["series"] == "KXNCAAMBTOTAL") & (g["mid"] > 0.03) & (g["mid"] < 0.97)]
        if len(to) >= 3:
            sd = float(g["sd_total"].iloc[0])
            rec["lad_t"] = float(np.median(to["strike"] + 0.5 - sd * norm.ppf(1 - to["mid"])))
        out[str(gid)] = rec
    return out


def logit_(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def sig_(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35, 35)))


def fit_platt3(p_c, mid, y):
    from sklearn.linear_model import LogisticRegression
    X = np.c_[logit_(p_c), logit_(mid)]
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(X, y)
    return lr


def part_b_dec(ft, Tmulti):
    from model import gt_probability
    out = {}
    dg = ROOT / "research/ncaab/ask_gap_diagnosis"
    fresh = pd.read_parquet(dg / "fresh_contracts.parquet")
    allc = pd.read_parquet(dg / "contracts.parquet")
    gmi = pd.read_parquet(dg / "game_market_implied.parquet")
    # verify diagnosis headline on fresh full-game YES contracts
    fg = fresh[fresh["market"].isin(["GAME", "SPREAD", "TOTAL"]) & fresh["p_model"].notna()]
    yv = fg["outcome"].astype(float).to_numpy()
    d = (fg["p_model"].to_numpy() - yv) ** 2 - (fg["ya"].to_numpy() - yv) ** 2
    out["diagnosis_check_fresh_fullgame_yes"] = {"n": int(len(fg)), "games": int(fg["game_id"].nunique()), "dates": int(fg["pt_date"].nunique()),
                                                 "d_brier_model_minus_ask": boot_mean(d, fg["game_id"].astype(str).to_numpy())}
    wf = pd.read_parquet(dg / "wf_preds_FULLGAME_3.parquet")
    yv = wf["outcome"].astype(float).to_numpy()
    chk = {}
    for col in ["p_model", "p_platt", "p_blend", "p_blend_ask", "p_midcal", "p_width"]:
        dd = (wf[col].to_numpy() - yv) ** 2 - (wf["ya"].to_numpy() - yv) ** 2
        chk[col] = {"d_brier_vs_ask": float(np.mean(dd))}
    gap = chk["p_model"]["d_brier_vs_ask"]
    for col in chk:
        chk[col]["share_of_gap_removed"] = float(1 - chk[col]["d_brier_vs_ask"] / gap) if col != "p_model" else 0.0
    chk["n"] = int(len(wf)); chk["dates"] = int(wf["pt_date"].nunique())
    out["diagnosis_check_wf_fullgame3"] = chk

    # ---------- tracker legs ----------
    n = ft[ft["sport"] == "NCAAB"].copy()
    cc = allc.copy(); cc["game_id"] = cc["game_id"].astype(str)
    keep = ["ticker", "series", "game_id", "strike", "side", "outcome", "p_model", "ya", "yb", "mean_margin", "sd_margin", "mean_total", "sd_total",
            "home_conference", "away_conference", "neutral", "min_games", "pt_date"]
    n = n.merge(cc[keep], on="ticker", how="left", suffixes=("", "_c"))
    out["tracker_legs"] = {"n": int(len(n)), "matched_to_capture": int(n["series"].notna().sum())}
    n = n[n["series"].notna()].copy()
    n["p_off_yes"] = n["p_model"]
    n["p_off"] = np.where(n["side"] == "YES", n["p_off_yes"], 1 - n["p_off_yes"])
    n["mid_side"] = n["mid"]
    lad = kalshi_ladder_anchor(allc)
    n["lad_m"] = n["game_id"].map(lambda g: lad.get(str(g), {}).get("lad_m"))
    n["lad_t"] = n["game_id"].map(lambda g: lad.get(str(g), {}).get("lad_t"))
    tv = load_travel_shadow()
    n = n.merge(tv[["game_id", "tv_m", "tv_sd_m", "tv_t", "tv_sd_t"]], on="game_id", how="left")
    n = add_ctx(n)
    # sportsbook close fallback anchor
    cl = pd.read_parquet(ROOT / "data/cbb/closing_lines.parquet"); cl["game_id"] = cl["game_id"].astype(str)
    n = n.merge(cl[["game_id", "home_spread", "total"]].rename(columns={"total": "close_total"}), on="game_id", how="left")
    n["anc_m"] = n["lad_m"].fillna(-n["home_spread"])
    n["anc_t"] = n["lad_t"].fillna(n["close_total"])
    out["anchors"] = {"lad_m_missing_legs": int(n["lad_m"].isna().sum()), "lad_t_missing_legs": int(n["lad_t"].isna().sum()),
                      "anc_m_missing": int(n["anc_m"].isna().sum()), "anc_t_missing": int(n["anc_t"].isna().sum()),
                      "travel_missing": int(n["tv_m"].isna().sum())}
    cp = pd.read_parquet(ROOT / "research/ncaab/coaching_pace_look/factor_frame_ext.parquet", columns=["game_id", "coaching_pace"]); cp["game_id"] = cp["game_id"].astype(str)
    n = n.merge(cp.drop_duplicates("game_id"), on="game_id", how="left")

    # structural coefficients: fit on multi-season proxy rows strictly before Dec 3 2026 (and before Nov 28 per spec F3 cutoff: use all < Dec 3 except barred dates)
    tr = Tmulti[(Tmulti["start"] < pd.Timestamp("2026-12-03", tz="America/Los_Angeles").tz_convert("UTC")) & (Tmulti["season"] >= 2024)].copy()
    coefs = {}
    X1 = design_c1_margin(tr, tr["mu_m"].to_numpy(), tr["anc_m"].to_numpy()); y1 = (tr["margin"] - tr["anc_m"]).to_numpy()
    c1m = ridge(X1, y1, choose_lam(X1, y1, tr["date"].to_numpy())); sd1m = float(np.std(y1 - X1 @ c1m))
    X1t = design_c1_total(tr, tr["mu_t"].to_numpy(), tr["anc_t"].to_numpy()); y1t = (tr["tot"] - tr["anc_t"]).to_numpy()
    c1t = ridge(X1t, y1t, choose_lam(X1t, y1t, tr["date"].to_numpy())); sd1t = float(np.std(y1t - X1t @ c1t))
    X2 = design_c2_margin(tr, tr["mu_m"].to_numpy()); y2 = tr["margin"].to_numpy()
    c2m = ridge(X2, y2, choose_lam(X2, y2, tr["date"].to_numpy())); sd2m = float(np.std(y2 - X2 @ c2m))
    X2t = design_c2_total(tr, tr["mu_t"].to_numpy()); y2t = tr["tot"].to_numpy()
    c2t = ridge(X2t, y2t, choose_lam(X2t, y2t, tr["date"].to_numpy())); sd2t = float(np.std(y2t - X2t @ c2t))
    coefs = {"train_games": int(len(tr)), "train_max_date": str(tr["date"].max()),
             "C1_margin_[intercept, b_model_resid, MAJ, NEU, D1x_sign, early]": list(map(float, c1m)),
             "C1_total_[intercept, b_model_resid, NEU, D1x, early, coaching_pace]": list(map(float, c1t)),
             "C2_margin_[intercept, mu, MAJ, NEU, D1x_sign]": list(map(float, c2m)),
             "C2_total_[intercept, mu, NEU, D1x, coaching_pace]": list(map(float, c2t)),
             "sd": {"c1_m": sd1m, "c1_t": sd1t, "c2_m": sd2m, "c2_t": sd2t}}
    out["structural_coefs_fit_before_dec3"] = coefs

    def cand_probs(df, mu_m, sd_m, mu_t, sd_t):
        ser = df["series"].to_numpy(); side = df["side_c"].fillna(1.0).to_numpy(float) if "side_c" in df else df["side"].to_numpy(float)
        k = df["strike"].to_numpy(float)
        p = np.full(len(df), np.nan)
        m = ser == "KXNCAAMBGAME"
        ph = gt_probability(mu_m[m], sd_m[m], 0, no_ties=True)
        p[m] = np.where(side[m] == 1, ph, 1 - ph)
        m = ser == "KXNCAAMBSPREAD"
        p[m] = gt_probability(side[m] * mu_m[m], sd_m[m], k[m])
        m = ser == "KXNCAAMBTOTAL"
        p[m] = gt_probability(mu_t[m], sd_t[m], k[m])
        return p

    side_c = n["side_c"] if "side_c" in n else None
    # official reproduction check
    p_off_yes_re = cand_probs(n, n["mean_margin"].to_numpy(float), n["sd_margin"].to_numpy(float), n["mean_total"].to_numpy(float), n["sd_total"].to_numpy(float))
    out["official_reproduction_max_abs_diff"] = float(np.nanmax(np.abs(p_off_yes_re - n["p_off_yes"].to_numpy(float))))

    # anchors missing -> fall back to official mean (rare)
    am = n["anc_m"].fillna(n["mean_margin"]).to_numpy(float); at = n["anc_t"].fillna(n["mean_total"]).to_numpy(float)
    mu_off_m = n["mean_margin"].to_numpy(float); mu_off_t = n["mean_total"].to_numpy(float)
    c1_m = am + design_c1_margin(n, mu_off_m, am) @ c1m
    c1_t = at + design_c1_total(n, mu_off_t, at) @ c1t
    c2_m = design_c2_margin(n, mu_off_m) @ c2m
    c2_t = design_c2_total(n, mu_off_t) @ c2t
    tv_m = n["tv_m"].fillna(n["mean_margin"]).to_numpy(float); tv_t = n["tv_t"].fillna(n["mean_total"]).to_numpy(float)
    c4_m = am + design_c1_margin(n, tv_m, am) @ c1m
    c4_t = at + design_c1_total(n, tv_t, at) @ c1t
    L = len(n)
    P = {}
    P["MKT_anchor"] = cand_probs(n, am, n["sd_margin"].to_numpy(float), at, n["sd_total"].to_numpy(float))
    P["C1"] = cand_probs(n, c1_m, np.full(L, sd1m), c1_t, np.full(L, sd1t))
    P["C2"] = cand_probs(n, c2_m, np.full(L, sd2m), c2_t, np.full(L, sd2t))
    P["C4_travel_in_C1"] = cand_probs(n, c4_m, np.full(L, sd1m), c4_t, np.full(L, sd1t))
    P["TRAVEL_model_alone"] = cand_probs(n, tv_m, n["tv_sd_m"].fillna(n["sd_margin"]).to_numpy(float), tv_t, n["tv_sd_t"].fillna(n["sd_total"]).to_numpy(float))
    flip = (n["side"] == "NO").to_numpy()
    for k in list(P):
        P[k] = np.where(flip, 1 - P[k], P[k])
    P["B0_official"] = n["p_off"].to_numpy(float)
    P["TRACKER_model_p"] = n["model_p"].to_numpy(float)
    P["TRACKER_cal_p"] = n["cal_p"].to_numpy(float)
    P["ASK"] = n["ask"].to_numpy(float)
    P["MID"] = n["mid_side"].to_numpy(float)

    # C3: daily expanding blend per market family on strictly earlier tracker dates (burn-in 5 dates)
    dates = np.sort(n["date"].unique())
    fam = n["market"].to_numpy()
    for base in ["C1", "B0_official", "C4_travel_in_C1", "MKT_anchor"]:
        p_c3 = np.full(L, np.nan); coefs_b = []
        for i, dt in enumerate(dates):
            if i < 5:
                continue
            for fm_ in np.unique(fam):
                trm = (n["date"].to_numpy() < dt) & (fam == fm_)
                tem = (n["date"].to_numpy() == dt) & (fam == fm_)
                if trm.sum() < 100 or tem.sum() == 0:
                    continue
                try:
                    lr = fit_platt3(P[base][trm], P["MID"][trm], n["y"].to_numpy(float)[trm])
                except Exception:
                    continue
                p_c3[tem] = lr.predict_proba(np.c_[logit_(P[base][tem]), logit_(P["MID"][tem])])[:, 1]
                coefs_b.append({"date": dt, "family": fm_, "b_cand": float(lr.coef_[0][0]), "c_mid": float(lr.coef_[0][1])})
        P["C3_on_" + base] = p_c3
        out.setdefault("c3_blend_coefs_last_date", {})[base] = [c for c in coefs_b if c["date"] == dates[-1]]
    # mid recalibrated alone (C3 with candidate dropped) as reference
    p_midcal = np.full(L, np.nan)
    for i, dt in enumerate(dates):
        if i < 5:
            continue
        for fm_ in np.unique(fam):
            trm = (n["date"].to_numpy() < dt) & (fam == fm_); tem = (n["date"].to_numpy() == dt) & (fam == fm_)
            if trm.sum() < 100 or tem.sum() == 0:
                continue
            from sklearn.linear_model import LogisticRegression
            lr = LogisticRegression(C=1e6, max_iter=1000).fit(logit_(P["MID"][trm]).reshape(-1, 1), n["y"].to_numpy(float)[trm])
            p_midcal[tem] = lr.predict_proba(logit_(P["MID"][tem]).reshape(-1, 1))[:, 1]
    P["MID_recal"] = p_midcal

    y = n["y"].to_numpy(float); ask = n["ask"].to_numpy(float); gid = n["gid"].to_numpy(); date = n["date"].to_numpy()
    scored = np.isfinite(P["C3_on_C1"])
    out["scored_window"] = {"rule": "C3 needs 5 burn-in PT dates; all candidates scored on the same post-burn-in legs",
                            "n": int(scored.sum()), "dates": sorted(set(date[scored])), "games": int(pd.Series(gid[scored]).nunique()),
                            "burnin_dates": list(dates[:5])}
    res = {}
    for k, p in P.items():
        m = scored & np.isfinite(p)
        r = score_block(y[m], p[m], gid[m], date[m])
        r["d_vs_ask"] = delta_block(y[m], p[m], ask[m], gid[m], date[m])
        r["d_vs_tracker_cal_p"] = delta_block(y[m], p[m], P["TRACKER_cal_p"][m], gid[m], date[m])
        fc = fee_ceil(ask)
        sel = p > ask + fc
        r["taker_rule_p_gt_ask_plus_fee"] = roi_block(y, ask, sel & m, gid, date)
        # also the opposite side? legs are side-specific already; skip
        by_mkt = {}
        for fm_ in np.unique(fam):
            mm = m & (fam == fm_)
            if mm.sum() == 0:
                continue
            by_mkt[fm_] = {"n": int(mm.sum()), "brier": float(np.mean((p[mm] - y[mm]) ** 2)), "ece10": ece(p[mm], y[mm]),
                           "d_brier_vs_ask": delta_block(y[mm], p[mm], ask[mm], gid[mm], date[mm])["d_brier"],
                           "d_brier_vs_ask_game_ci": delta_block(y[mm], p[mm], ask[mm], gid[mm], date[mm])["d_brier_game_ci"]}
        r["by_market"] = by_mkt
        res[k] = r
    out["tracker_scores"] = res
    # reliability slope for key candidates
    from sklearn.linear_model import LogisticRegression
    rel = {}
    for k in ["ASK", "MID", "TRACKER_cal_p", "B0_official", "C1", "C2", "C3_on_C1", "MKT_anchor"]:
        m = scored & np.isfinite(P[k])
        lr = LogisticRegression(C=1e6, max_iter=1000).fit(logit_(P[k][m]).reshape(-1, 1), y[m])
        rel[k] = {"slope": float(lr.coef_[0][0]), "intercept": float(lr.intercept_[0])}
    out["reliability"] = rel
    return out
