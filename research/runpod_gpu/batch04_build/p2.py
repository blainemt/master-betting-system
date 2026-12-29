
# ----------------------------------------------------------------------------- loading
BASE_NUM = ["line", "alt_dist", "f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24",
            "f_pct_min20", "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four", "f_travel",
            "f_tz", "f_opp_b2b", "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
            "f_n_prior", "f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr",
            "f_route", "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest",
            "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts",
            "f_rate_prior", "f_toi_trend", "f_backup", "f_close_ml", "f_close_tot", "f_team_gf10",
            "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10", "f_p_model", "f_p_market",
            "f_tempo", "f_pred_tempo", "f_neutral"]
KEEP_ID = ["sport", "season", "date", "gid", "entity", "player_key", "market", "side", "line", "alt_dist",
           "ask", "fair", "hit", "price_source"]

def _std(df):
    for c in ["sport", "market", "side"]:
        if c in df: df[c] = df[c].astype(str)
    df["sport"] = df["sport"].str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    df["market"] = df["market"].replace(MARKET_NORM)
    df["side"] = df["side"].str.upper()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    try:
        if df["date"].dt.tz is not None: df["date"] = df["date"].dt.tz_localize(None)
    except Exception:
        pass
    return df

def load_sources(dd):
    import pyarrow.parquet as pq
    src = {}
    p = lambda n: os.path.join(dd, n)
    names = pq.ParquetFile(p("fs_parlay_legs.parquet")).schema.names
    keep = [c for c in names if c in set(BASE_NUM + KEEP_ID)]
    legs = _std(pd.read_parquet(p("fs_parlay_legs.parquet"), columns=keep))
    legs["gid_raw"] = legs["gid"].astype(str)
    legs["gid"] = legs["sport"] + "|" + legs["gid_raw"]
    legs["player_key"] = legs["player_key"].astype(str)
    legs["source"] = "fs_parlay_legs"
    legs["real_ask"] = True
    legs = legs[legs.sport.isin(CORE) & legs.hit.notna() & legs.ask.notna() & legs.date.notna()].copy()
    src["legs"] = legs
    log("fs_parlay_legs", legs.shape, legs.sport.value_counts().to_dict())

    fw = _std(pd.read_parquet(p("fs_parlay_forward_legs.parquet")))
    fw["gid_raw"] = fw["gid"].astype(str)
    fw["gid"] = fw["sport"] + "|F|" + fw["gid_raw"]
    fw["player_key"] = fw["player_key"].astype(str)
    fw["source"] = "forward_2026_27"
    fw["real_ask"] = fw["price_source"].astype(str).eq("kalshi_ask") if "price_source" in fw else True
    fw = fw[fw.sport.isin(CORE) & fw.hit.notna() & fw.ask.notna() & fw.date.notna()].copy()
    src["forward"] = fw
    log("forward", fw.shape, fw.sport.value_counts().to_dict())

    m = pd.read_parquet(p("mlb_wf_legs.parquet"))
    parts = m["g"].astype(str).str.split("|")
    mlb = pd.DataFrame({
        "sport": "MLB", "date": pd.to_datetime(parts.str[0]), "gid": "MLB|" + m["g"].astype(str),
        "gid_raw": m["g"].astype(str), "entity": "mlb_" + m["c"].astype(str), "player_key": "mlb_" + m["c"].astype(str),
        "market": "mlb_" + m["c"].astype(str), "side": "YES", "line": np.nan, "alt_dist": np.nan,
        "ask": m["p0"].astype(float), "fair": m["p0"].astype(float), "hit": m["y"].astype(float),
        "f_p_model": m["p1"].astype(float), "season": m["s"].astype(str),
        "price_source": "mlb_wf_p0_" + m["bk"].astype(str), "source": "mlb_wf_legs", "real_ask": False})
    # NOTE: g encodes the final score (date|team|runs|runs) -> gid only, never a feature (leak).
    src["mlb"] = mlb[mlb.hit.notna() & mlb.ask.notna()].copy()
    log("mlb", src["mlb"].shape)

    n = pd.read_parquet(p("ncaaf_oof.parquet"))
    nc = pd.DataFrame({
        "sport": "NCAAF", "date": pd.to_datetime(n["sd"]), "gid": "NCAAF|" + n["e"].astype(str),
        "gid_raw": n["e"].astype(str), "entity": n["id"].astype(str), "player_key": n["id"].astype(str),
        "market": "ncaaf_" + n["mk"].astype(str) + "_" + n["rg"].astype(str), "side": "YES",
        "line": n["k"].astype(float), "alt_dist": np.nan, "ask": n["p0"].astype(float),
        "fair": n["p0"].astype(float), "hit": n["y"].astype(float), "f_p_model": n["p1"].astype(float),
        "f_mean": n["mu"].astype(float), "season": "2026", "price_source": "ncaaf_oof_p0_" + n["grp"].astype(str),
        "source": "ncaaf_oof", "real_ask": False})
    src["ncaaf"] = nc[nc.hit.notna() & nc.ask.notna()].copy()
    log("ncaaf", src["ncaaf"].shape)

    hp = p("fs_nhl_dataset.parquet")
    cols = ["gid", "pid", "team", "opp", "date", "season", "toi_prior", "n_prior"]
    have = set(pq.ParquetFile(hp).schema.names)
    src["nhl_ds"] = pd.read_parquet(hp, columns=[c for c in cols if c in have])
    src["nhl_ds"]["date"] = pd.to_datetime(src["nhl_ds"]["date"])
    log("nhl_ds", src["nhl_ds"].shape)
    return src

# ----------------------------------------------------------------------------- regime features
def blowout_bucket(x):
    x = np.asarray(x, float)
    out = np.full(len(x), "unknown", dtype=object)
    f = np.isfinite(x)
    out[f & (x < 4)] = "lt4"
    out[f & (x >= 4) & (x < 9)] = "4_8.5"
    out[f & (x >= 9) & (x < 14)] = "9_13.5"
    out[f & (x >= 14)] = "14plus"
    return out

def lineup_vacated(pg, usage_col, group_cols, window=5, min_appear=3):
    """pg: one row per (group, date, player) with a PRIOR-only usage column.
    For each (group, date): regulars = players appearing in >= min_appear of the group's previous
    `window` games; vacated = sum of their prior usage if absent from today's listing.
    Strictly uses games before the current date."""
    pg = pg.dropna(subset=["date"]).copy()
    pg["player"] = pg["player"].astype(str)
    recs = []
    for key, g in pg.groupby(group_cols, sort=False):
        by_date = {d: sub for d, sub in g.groupby("date")}
        dates = sorted(by_date)
        hist = []
        for d in dates:
            sub = by_date[d]
            present = set(sub["player"])
            prev = hist[-window:]
            vac = 0.0; nabs = 0; nreg = 0
            if len(prev) >= 2:
                cnt = {}; us = {}
                for dct in prev:
                    for pl, u in dct.items():
                        cnt[pl] = cnt.get(pl, 0) + 1
                        us.setdefault(pl, []).append(u)
                need = min(min_appear, len(prev))
                for pl, c in cnt.items():
                    if c >= need:
                        nreg += 1
                        if pl not in present:
                            nabs += 1
                            arr = np.asarray(us[pl], float)
                            uu = np.nanmean(arr) if np.isfinite(arr).any() else 0.0
                            vac += float(uu)
            lu = sub[usage_col].astype(float).values if usage_col in sub else np.ones(len(sub))
            listed_usage = float(np.nansum(lu))
            k = key if isinstance(key, tuple) else (key,)
            recs.append(tuple(k) + (d, len(present), vac, nabs, nreg, listed_usage, len(prev)))
            hist.append(dict(zip(sub["player"], lu)))
    cols = list(group_cols) + ["date", "lu_n_listed", "lu_vacated", "lu_n_absent_reg", "lu_n_reg", "lu_listed_usage", "lu_hist_games"]
    return pd.DataFrame(recs, columns=cols)

def build_lineup_features(src, cache_path):
    if os.path.exists(cache_path):
        import pickle
        with open(cache_path, "rb") as f:
            out = pickle.load(f)
        log("lineup features loaded from checkpoint", cache_path)
        return out
    out = {}
    legs = src["legs"]
    for sport, ucol in [("NBA", "f_min_mean"), ("NFL", "f_ewm5_usage")]:
        x = legs[legs.sport == sport][["gid", "date", "player_key", ucol]].drop_duplicates(["gid", "player_key"])
        x = x.rename(columns={"player_key": "player"})
        lf = lineup_vacated(x, ucol, ["gid"])
        out[sport] = lf
        log(f"lineup proxy {sport}: games {len(lf)}, mean vacated {lf.lu_vacated.mean():.3f}, mean absent regulars {lf.lu_n_absent_reg.mean():.3f}")
    h = src["nhl_ds"].copy()
    h["gid"] = h["gid"].astype(str)
    h = h.rename(columns={"pid": "player"})
    h["player"] = h["player"].astype(str)
    team_lf = lineup_vacated(h[["team", "gid", "date", "player", "toi_prior"]].drop_duplicates(["gid", "player"]), "toi_prior", ["team"], window=6, min_appear=3)
    td = h[["gid", "team", "date"]].drop_duplicates()
    team_lf = team_lf.merge(td, on=["team", "date"], how="left")
    g = team_lf.groupby("gid").agg(nhl_vacated_total=("lu_vacated", "sum"), nhl_absent_reg_total=("lu_n_absent_reg", "sum"),
                                   nhl_vacated_max=("lu_vacated", "max")).reset_index()
    out["NHL_game"] = g
    log(f"lineup NHL: team-games {len(team_lf)}, games {len(g)}, mean vacated TOI total {g.nhl_vacated_total.mean():.2f}")
    import pickle
    with open(cache_path + ".tmp", "wb") as f:
        pickle.dump(out, f)
    os.replace(cache_path + ".tmp", cache_path)
    return out

def attach_lineup(df, lf):
    df = df.copy()
    for c in ["lu_vacated", "lu_n_absent_reg", "lu_n_listed", "lu_listed_usage"]:
        df[c] = np.nan
    for sport in ["NBA", "NFL"]:
        if sport not in lf: continue
        sub = lf[sport].drop_duplicates("gid").set_index("gid")
        m = (df.sport == sport) & df.source.eq("fs_parlay_legs")
        for c in ["lu_vacated", "lu_n_absent_reg", "lu_n_listed", "lu_listed_usage"]:
            df.loc[m, c] = df.loc[m, "gid"].map(sub[c]).astype(float).values
    g = lf["NHL_game"].copy(); g["gid"] = "NHL|" + g["gid"].astype(str)
    g = g.drop_duplicates("gid").set_index("gid")
    m = (df.sport == "NHL") & df.source.eq("fs_parlay_legs")
    df.loc[m, "lu_vacated"] = df.loc[m, "gid"].map(g["nhl_vacated_total"]).astype(float).values
    df.loc[m, "lu_n_absent_reg"] = df.loc[m, "gid"].map(g["nhl_absent_reg_total"]).astype(float).values
    return df

def add_regime_features(df):
    df = df.copy()
    ask = df["ask"].astype(float); df["ask"] = ask
    fair = df["fair"].astype(float) if "fair" in df else ask
    df["fair"] = fair.fillna(ask)
    df["logit_ask"] = logit(ask)
    df["is_yes"] = (df["side"] == "YES").astype(np.float32)
    for c in BASE_NUM:
        if c not in df: df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(np.float32)
    mean = df["f_mean"].astype(float); line = df["line"].astype(float)
    df["line_minus_mean"] = line - mean
    df["alt_dist_from_mean"] = (line - mean).abs()
    df["cushion_sd"] = np.where(df["is_yes"] == 1, mean - line, line - mean) / df["f_sd"].astype(float).replace(0, np.nan)
    df["month"] = df["date"].dt.to_period("M").astype(str)
    df["dstr"] = df["date"].dt.strftime("%Y-%m-%d")
    sp = df["sport"]; mk = df["market"].astype(str)
    em = pd.Series(np.nan, index=df.index, dtype=float)
    m = (sp == "NBA") & df["f_blowout"].notna()
    em[m] = df.loc[m, "f_blowout"]
    m = (sp == "NFL") & df["f_abs_spread"].notna()
    em[m] = df.loc[m, "f_abs_spread"]
    m = (sp == "NHL") & df["f_close_ml"].notna()
    em[m] = (df.loc[m, "f_close_ml"] - 0.5).abs() * 12.0
    m = (sp == "NCAAB") & (mk == "spread") & df["line"].notna()
    em[m] = df.loc[m, "line"].abs()
    m = (sp == "NCAAB") & (mk == "moneyline")
    pm = df.loc[m, "f_p_market"].astype(float)
    pm = pm.fillna(df.loc[m, "ask"].where(df.loc[m, "side"] == "YES", 1 - df.loc[m, "ask"])).clip(0.02, 0.98)
    em[m] = logit(pm).abs() * 4.5
    df["exp_margin"] = em.astype(np.float32)
    df["blowout_regime"] = blowout_bucket(em.values)
    tot = pd.Series(np.nan, index=df.index, dtype=float)
    tot[sp == "NFL"] = df.loc[sp == "NFL", "f_total"]
    tot[sp == "NHL"] = df.loc[sp == "NHL", "f_close_tot"]
    if (sp == "NCAAB").any():
        tt = df[(sp == "NCAAB") & (mk == "total")].groupby("gid")["line"].median()
        mm = (sp == "NCAAB")
        tot[mm] = df.loc[mm, "gid"].map(tt).astype(float)
    df["game_total"] = tot
    df["total_vs_spread_ratio"] = tot / (em + 1.0)
    pace = pd.Series(np.nan, index=df.index, dtype=float)
    pace[sp == "NBA"] = df.loc[sp == "NBA", "f_pace"]
    pace[sp == "NCAAB"] = df.loc[sp == "NCAAB", "f_pred_tempo"]
    pace[sp == "NHL"] = df.loc[sp == "NHL", "f_team_gf10"] + df.loc[sp == "NHL", "f_opp_team_gf10"]
    pace[sp == "NFL"] = df.loc[sp == "NFL", "f_total"]
    df["pace_proxy"] = pace
    # pace mismatch: deviation from sport median pace
    df["pace_dev"] = df["pace_proxy"] - df.groupby("sport")["pace_proxy"].transform("median")
    # favorite / underdog: identifiable pregame only for NCAAB team markets (entity side + market prob)
    fav = pd.Series("unknown", index=df.index, dtype=object)
    ent = df["entity"].astype(str)
    nc = sp == "NCAAB"
    home_side = ent.str.endswith("home_or_over"); away_side = ent.str.endswith("away_or_under")
    pml = df["f_p_market"].astype(float)
    # for moneyline/spread legs, f_p_market ~ prob of the listed side; >0.5 => that side favored
    team_mk = nc & mk.isin(["moneyline", "spread", "game"])
    fav[team_mk & (pml > 0.53)] = "favorite_side"
    fav[team_mk & (pml < 0.47)] = "underdog_side"
    fav[team_mk & (pml >= 0.47) & (pml <= 0.53)] = "pickem"
    # NFL: f_implied is team implied points; compare with total/2 (team perspective unknown -> skip)
    df["fav_dog"] = fav
    us = pd.Series(np.nan, index=df.index, dtype=float)
    us[sp == "NBA"] = df.loc[sp == "NBA", "f_min_mean"]
    us[sp == "NFL"] = df.loc[sp == "NFL", "f_snap"]
    us[sp == "NHL"] = df.loc[sp == "NHL", "f_toi"]
    df["usage_proxy"] = us
    st = pd.Series(np.nan, index=df.index, dtype=float)
    st[sp == "NBA"] = df.loc[sp == "NBA", "f_pct_min24"]
    st[sp == "NFL"] = df.loc[sp == "NFL", "f_snap"]
    nh = sp == "NHL"
    st[nh] = (df.loc[nh, "f_toi"] >= 17).astype(float).where(df.loc[nh, "f_toi"].notna())
    df["starter_proxy"] = st
    df["usage_x_margin"] = df["usage_proxy"] * df["exp_margin"]
    df["starter_x_margin"] = df["starter_proxy"] * df["exp_margin"]
    df["usage_x_yes"] = df["usage_proxy"] * df["is_yes"]
    rest = df["f_rest_days"].astype(float).fillna(df["f_rest"].astype(float))
    df["rest_any"] = rest
    df["sched_density"] = df["f_three_in_four"].astype(float)
    for c in ["lu_vacated", "lu_n_absent_reg", "lu_n_listed", "lu_listed_usage"]:
        if c not in df: df[c] = np.nan
    df["vacated_x_usage"] = df["lu_vacated"] * df["usage_proxy"]
    df["vacated_share"] = df["lu_vacated"] / (df["lu_listed_usage"].fillna(0) + df["lu_vacated"] + 1e-6)
    df["vacated_x_margin"] = df["lu_vacated"] * df["exp_margin"]
    # usage tier for evaluation
    tier = pd.Series("unknown", index=df.index, dtype=object)
    for sport in ["NBA", "NFL", "NHL"]:
        mm = (sp == sport) & df["usage_proxy"].notna()
        if mm.sum() > 100:
            q1, q2 = df.loc[mm, "usage_proxy"].quantile([0.33, 0.67]).values
            tier[mm & (df["usage_proxy"] <= q1)] = "low_usage"
            tier[mm & (df["usage_proxy"] > q1) & (df["usage_proxy"] <= q2)] = "mid_usage"
            tier[mm & (df["usage_proxy"] > q2)] = "high_usage"
    df["usage_tier"] = tier
    vt = pd.Series("unknown", index=df.index, dtype=object)
    hv = df["lu_vacated"].notna()
    vt[hv & (df["lu_n_absent_reg"].fillna(0) == 0)] = "no_regular_absent"
    vt[hv & (df["lu_n_absent_reg"].fillna(0) >= 1)] = "regular_absent"
    df["vacated_tier"] = vt
    # PROT-style proxy (Batch 01/02 definition): player-prop YES, ask >= 0.80, line <= prior mean
    prop = mk.isin(PROP_MARKETS)
    yes = df["side"] == "YES"
    df["prot_style"] = (prop & yes & (ask >= 0.80) & mean.notna() & (line <= mean)).astype(np.int8)
    df["prot_label"] = np.where(df["prot_style"] == 1, "prot_style", "non_prot")
    df.loc[~prop, "prot_label"] = "non_prop"
    return df

def carry_forward_player_state(hist, fw):
    fw = fw.copy()
    h = hist[(hist.sport == "NBA")].sort_values("date")
    cols = ["f_mean", "f_sd", "f_min_mean", "f_pct_min24", "f_blowout_rate", "f_pace", "f_prior_over"]
    last = h.groupby("player_key")[cols].last()
    m = fw.sport == "NBA"
    for c in cols:
        if c not in fw: fw[c] = np.nan
        fw.loc[m, c] = fw.loc[m, "player_key"].map(last[c]).astype(float).values
    fw["fwd_state_matched"] = np.where(m, fw["player_key"].isin(last.index).astype(float), np.nan)
    log("forward NBA player-state matched frac", round(float(fw.loc[m, "fwd_state_matched"].mean()), 3) if m.any() else None)
    return fw
