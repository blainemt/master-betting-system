#!/usr/bin/env python3
"""Patch copied v2 scripts in v3 work dir to NEW stage-6 variants."""
import pathlib

WORK = pathlib.Path(__file__).resolve().parent

def patch(text, pairs, fname):
    for old, new in pairs:
        n = text.count(old)
        assert n == 1, f"{fname}: pattern count={n}: {old[:100]!r}"
        text = text.replace(old, new)
        print(f"{fname}: patched {old[:60]!r}")
    return text

# ---------------- bench_wf.py ----------------
bf = (WORK / "bench_wf.py").read_text()

new_funcs = '''

def _kalman_seq_feats(vals, q_level=0.05, q_trend=0.002, r_var=0.5):
    """Causal local-linear-trend Kalman filter; row i uses only values < i."""
    v = np.asarray(vals, dtype=float)
    n = len(v)
    level = np.full(n, np.nan); trend = np.full(n, np.nan)
    sd = np.full(n, np.nan); innov = np.full(n, np.nan)
    if n == 0:
        return dict(level=level, trend=trend, sd=sd, innov=innov)
    mu = None; P = None; last_z = 0.0
    F = np.array([[1.0, 1.0], [0.0, 1.0]])
    Q = np.diag([q_level, q_trend])
    for i in range(n):
        if i == 0:
            if np.isfinite(v[0]):
                mu = np.array([v[0], 0.0]); P = np.diag([r_var, 4.0])
            else:
                mu = np.array([0.0, 0.0]); P = np.diag([10.0, 4.0])
            continue
        mu_p = F @ mu
        P_p = F @ P @ F.T + Q
        level[i] = mu_p[0]; trend[i] = mu_p[1]
        sd[i] = float(np.sqrt(max(P_p[0, 0], 1e-9)))
        innov[i] = last_z
        if np.isfinite(v[i]):
            S = float(P_p[0, 0] + r_var)
            S = max(S, 1e-9)
            last_z = float(np.clip((v[i] - mu_p[0]) / np.sqrt(S), -5.0, 5.0))
            K = P_p[:, 0] / S
            mu = mu_p + K * (v[i] - mu_p[0])
            P = P_p - np.outer(K, P_p[0, :])
            P = 0.5 * (P + P.T)
        else:
            mu = mu_p; P = P_p
    return dict(level=level, trend=trend, sd=sd, innov=innov)


def _min_accel_feats(vals):
    """Causal minutes acceleration/regime features; strictly prior values."""
    v = pd.Series(np.asarray(vals, dtype=float))
    prev = v.shift(1)
    m3 = prev.rolling(3, min_periods=1).mean()
    m10 = prev.rolling(10, min_periods=1).mean()
    vol8 = prev.rolling(8, min_periods=3).std(ddof=1)
    drift = m3 - m10
    accel = drift - drift.shift(1)
    base_vol = prev.expanding(min_periods=2).std(ddof=1)
    scale = vol8.fillna(base_vol).fillna(1.0) + 0.5
    shock = (prev - m3) / scale
    vol3 = prev.rolling(3, min_periods=2).std(ddof=1)
    volratio = vol3 / scale
    return dict(
        accel=np.clip((accel / scale).to_numpy(), -5, 5),
        ratio=np.clip(((m3 + 0.5) / (m10 + 0.5) - 1.0).to_numpy(), -2, 2),
        shock=np.clip(shock.to_numpy(), -5, 5),
        volratio=np.clip(volratio.fillna(0.0).to_numpy(), 0, 5),
    )

'''
marker = "\ndef box_features(box, id_col, date_col, order_col, stat_cols, has_played=True, has_starter=True, min_col=\"min\"):"
assert bf.count(marker) == 1
bf = bf.replace(marker, new_funcs + marker[1:])

old_box = '''        for sc in stat_cols:
            f = _prior_seq_feats(g[sc].astype(float).to_numpy())
            res[f"ss_{sc}_level"] = f["slow"]
            res[f"ss_{sc}_track"] = f["fast"] - f["slow"]
            res[f"ss_{sc}_vol"] = f["vol"]
            res[f"ss_{sc}_innov"] = f["innov"]
        feat_rows.append(res)'''
new_box = '''        ma = _min_accel_feats(g[min_col].astype(float).to_numpy())
        res["kf_min_accel"] = ma["accel"]
        res["kf_min_ratio"] = ma["ratio"]
        res["kf_min_shock"] = ma["shock"]
        res["kf_min_volratio"] = ma["volratio"]
        for sc in stat_cols:
            f = _prior_seq_feats(g[sc].astype(float).to_numpy())
            res[f"ss_{sc}_level"] = f["slow"]
            res[f"ss_{sc}_track"] = f["fast"] - f["slow"]
            res[f"ss_{sc}_vol"] = f["vol"]
            res[f"ss_{sc}_innov"] = f["innov"]
            kf = _kalman_seq_feats(g[sc].astype(float).to_numpy())
            res[f"kf_{sc}_level"] = kf["level"]
            res[f"kf_{sc}_trend"] = kf["trend"]
            res[f"kf_{sc}_sd"] = kf["sd"]
            res[f"kf_{sc}_innov"] = kf["innov"]
        feat_rows.append(res)'''
bf = patch(bf, [(old_box, new_box)], "bench_wf.py")

ebh_func = '''
def add_eb_hierarchy(df, player_col, k_player=20.0, recent_n=5):
    """Causal hierarchical EB: player-level prior residual across markets/rungs (parent of entity bias)."""
    df = df.copy()
    if "_resid" not in df.columns:
        df["_resid"] = pd.to_numeric(df["y_yes"], errors="coerce") - pd.to_numeric(df["mid_yes"], errors="coerce")
    mm = df["is_main"].fillna(False).astype(bool) if "is_main" in df.columns else pd.Series(True, index=df.index)
    g = df[mm].dropna(subset=["_resid"]).copy()
    if player_col not in g.columns or len(g) == 0 or g[player_col].astype(str).isin(["", "nan", "None"]).all():
        for c in ["ebh_player_resid", "ebh_player_n", "ebh_player_recent", "ebh_gap", "ebh_series_gap"]:
            df[c] = 0.0
        return df
    g[player_col] = g[player_col].astype(str)
    g = g[~g[player_col].isin(["", "nan", "None"])]
    agg = g.groupby([player_col, "date"])["_resid"].agg(["mean", "count"]).reset_index().sort_values([player_col, "date"])
    grp = agg.groupby(player_col, sort=False)
    cum_n = grp["count"].cumsum() - agg["count"]
    cum_sum = (grp["mean"] * grp["count"]).cumsum() - agg["mean"] * agg["count"]
    agg["prior_n"] = cum_n
    agg["prior_mean"] = np.where(cum_n > 0, cum_sum / cum_n, 0.0)
    agg["ebh_player_resid"] = agg["prior_mean"] * (agg["prior_n"] / (agg["prior_n"] + k_player))
    agg["ebh_player_n"] = np.log1p(agg["prior_n"].clip(lower=0))
    prev_vals = agg.groupby(player_col, sort=False)["mean"].shift(1)
    rec_mean = prev_vals.groupby(agg[player_col]).transform(lambda s: s.rolling(recent_n, min_periods=1).mean())
    rec_cnt = prev_vals.groupby(agg[player_col]).transform(lambda s: s.expanding(min_periods=1).count())
    rec_cnt = np.minimum(rec_cnt, recent_n)
    agg["ebh_player_recent"] = rec_mean.fillna(0.0) * (rec_cnt / (rec_cnt + 5.0))
    mcols = [player_col, "date", "ebh_player_resid", "ebh_player_n", "ebh_player_recent"]
    df = df.merge(agg[mcols], on=[player_col, "date"], how="left")
    df["ebh_player_resid"] = df["ebh_player_resid"].fillna(0.0)
    df["ebh_player_n"] = df["ebh_player_n"].fillna(0.0)
    df["ebh_player_recent"] = df["ebh_player_recent"].fillna(0.0)
    er = pd.to_numeric(df.get("eb_entity_resid", 0.0), errors="coerce").fillna(0.0)
    sr = pd.to_numeric(df.get("eb_series_resid", 0.0), errors="coerce").fillna(0.0)
    df["ebh_gap"] = er - df["ebh_player_resid"]
    df["ebh_series_gap"] = sr - df["ebh_player_resid"]
    return df


'''
marker = "\ndef add_line_features(df):"
assert bf.count(marker) == 1
bf = bf.replace(marker, ebh_func + marker[1:])

old_alt = '''    df["ac_curvature"] = curv.replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    return df'''
new_alt = '''    df["ac_curvature"] = curv.replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    # v3: alt-rung asymmetry/skew and side-specific curvature (pregame mid only)
    up_slope = pd.Series(np.nan, index=df.index)
    mask_up = next_mid.notna() & (next_line > line)
    up_slope[mask_up] = ((next_mid - mid) / (next_line - line))[mask_up]
    dn_slope = pd.Series(np.nan, index=df.index)
    mask_dn = prev_mid.notna() & (line > prev_line)
    dn_slope[mask_dn] = ((mid - prev_mid) / (line - prev_line))[mask_dn]
    df["iv3_alt_skew"] = (up_slope - dn_slope).replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    tot = up_slope.abs() + dn_slope.abs() + 1e-3
    df["iv3_alt_skew_rel"] = ((up_slope - dn_slope) / tot).replace([np.inf, -np.inf], np.nan).clip(-2, 2)
    prev2_mid = gb["mid_yes"].shift(2); next2_mid = gb["mid_yes"].shift(-2)
    prev2_line = gb["line"].shift(2); next2_line = gb["line"].shift(-2)
    up_curv = pd.Series(np.nan, index=df.index)
    m2u = next2_mid.notna() & next_mid.notna() & (next_line > line) & (next2_line > next_line)
    up_curv[m2u] = (((next2_mid - next_mid) / (next2_line - next_line)) - ((next_mid - mid) / (next_line - line)))[m2u] / np.maximum((next2_line - line) / 2.0, 1e-3)[m2u]
    dn_curv = pd.Series(np.nan, index=df.index)
    m2d = prev2_mid.notna() & prev_mid.notna() & (line > prev_line) & (prev_line > prev2_line)
    dn_curv[m2d] = (((mid - prev_mid) / (line - prev_line)) - ((prev_mid - prev2_mid) / (prev_line - prev2_line)))[m2d] / np.maximum((line - prev2_line) / 2.0, 1e-3)[m2d]
    df["iv3_alt_up_curv"] = up_curv.replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    df["iv3_alt_dn_curv"] = dn_curv.replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    return df'''
bf = patch(bf, [(old_alt, new_alt)], "bench_wf.py")

old_iv = '''IV_COLS = [
    "iv2_eb_slope", "iv2_eb_absdist", "iv2_eb_offset",
    "iv2_track_logit_sq", "iv2_innov_mid_sq", "iv2_innov_ask_asym",
    "iv2_b2b_slope", "iv2_rest_absdist", "iv2_close_slope",
    "iv2_gap_ptsvol", "iv2_gap_minvol", "iv2_absgap_ptsvol",
]'''
new_iv = '''IV_COLS = [
    "iv3_kal_rel_line", "iv3_kal_trend_z", "iv3_kal_innov", "iv3_kal_sd",
    "iv3_min_accel", "iv3_min_ratio", "iv3_min_shock", "iv3_min_volratio",
    "iv3_alt_skew", "iv3_alt_skew_rel", "iv3_alt_up_curv", "iv3_alt_dn_curv",
    "iv3_ebh_player_resid", "iv3_ebh_gap", "iv3_ebh_series_gap", "iv3_ebh_player_recent",
]'''
bf = patch(bf, [(old_iv, new_iv)], "bench_wf.py")

old_vf = '''VARIANT_FEATS = {
    "EB_X_ALT": ["iv2_eb_slope", "iv2_eb_absdist", "iv2_eb_offset"],
    "FORM_X_PRICE": ["iv2_track_logit_sq", "iv2_innov_mid_sq", "iv2_innov_ask_asym"],
    "REST_X_ALT": ["iv2_b2b_slope", "iv2_rest_absdist", "iv2_close_slope"],
    "MODEL_X_VOL": ["iv2_gap_ptsvol", "iv2_gap_minvol", "iv2_absgap_ptsvol"],
}'''
new_vf = '''VARIANT_FEATS = {
    "KALMAN_STATE": ["iv3_kal_rel_line", "iv3_kal_trend_z", "iv3_kal_innov", "iv3_kal_sd"],
    "MIN_ACCEL": ["iv3_min_accel", "iv3_min_ratio", "iv3_min_shock", "iv3_min_volratio"],
    "ALT_ASYM": ["iv3_alt_skew", "iv3_alt_skew_rel", "iv3_alt_up_curv", "iv3_alt_dn_curv"],
    "EB_HIERARCH": ["iv3_ebh_player_resid", "iv3_ebh_gap", "iv3_ebh_series_gap", "iv3_ebh_player_recent"],
}'''
assert bf.count(old_vf) == 2
bf = bf.replace(old_vf, new_vf)

v3_map = '''
def add_v3_variant_features(c):
    """Map raw prior-state/box/alt/hierarchy columns to v3 variant features."""
    c = c.copy()

    def num(col):
        return pd.to_numeric(c[col], errors="coerce") if col in c.columns else pd.Series(np.nan, index=c.index)

    line = num("line")
    lvl = num("kf_stat_level"); trend = num("kf_stat_trend")
    sd = num("kf_stat_sd"); innov = num("kf_stat_innov")
    denom = sd.fillna(0.0) + 0.25 * np.sqrt(np.maximum(lvl.fillna(0.0), 0.0) + 1.0) + 0.5
    c["iv3_kal_rel_line"] = np.where(line.notna(), np.clip((lvl - line) / denom, -5, 5), np.nan)
    c["iv3_kal_trend_z"] = np.where(line.notna(), np.clip(trend / denom, -5, 5), np.nan)
    c["iv3_kal_innov"] = innov.clip(-5, 5)
    c["iv3_kal_sd"] = sd.clip(0, 50)
    for srccol, dst in [("kf_min_accel", "iv3_min_accel"), ("kf_min_ratio", "iv3_min_ratio"),
                        ("kf_min_shock", "iv3_min_shock"), ("kf_min_volratio", "iv3_min_volratio")]:
        c[dst] = num(srccol)
    for col in ["iv3_alt_skew", "iv3_alt_skew_rel", "iv3_alt_up_curv", "iv3_alt_dn_curv"]:
        c[col] = num(col)
    for srccol, dst in [("ebh_player_resid", "iv3_ebh_player_resid"), ("ebh_gap", "iv3_ebh_gap"),
                        ("ebh_series_gap", "iv3_ebh_series_gap"), ("ebh_player_recent", "iv3_ebh_player_recent")]:
        c[dst] = num(srccol)
    return c


'''
marker = "\ndef _rest_table(entities, dates, prefix):"
assert bf.count(marker) == 1
bf = bf.replace(marker, v3_map + marker[1:])

old_nba_map = '''    for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                      ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
        c[outn] = np.nan
    for mkt, st in stat_map.items():
        mm = c["market"] == mkt
        for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                          ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
            col = f"ss_{st}_{src}"
            c.loc[mm, outn] = c.loc[mm, col] if col in c.columns else np.nan
    c = add_line_features(c)'''
new_nba_map = '''    for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                      ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
        c[outn] = np.nan
    for mkt, st in stat_map.items():
        mm = c["market"] == mkt
        for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                          ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
            col = f"ss_{st}_{src}"
            c.loc[mm, outn] = c.loc[mm, col] if col in c.columns else np.nan
    kf_map = [("kf_stat_level", "level"), ("kf_stat_trend", "trend"), ("kf_stat_sd", "sd"), ("kf_stat_innov", "innov")]
    for outn, src in kf_map:
        c[outn] = np.nan
    for mkt, st in stat_map.items():
        mm = c["market"] == mkt
        for outn, src in kf_map:
            col = f"kf_{st}_{src}"
            c.loc[mm, outn] = c.loc[mm, col] if col in c.columns else np.nan
    c = add_line_features(c)'''
bf = patch(bf, [(old_nba_map, new_nba_map)], "bench_wf.py")

old_nba_eb = '''    c = add_eb_bias(c, ["eb_entity"], "market", date_col="date", y_col="y_yes", p_col="mid_yes",
                    main_mask_col="is_main", k=10.0)
    c["logit_mid"] = logit(c["mid_yes"])
    c["md_proj_minus_box_min"] = np.nan'''
new_nba_eb = '''    c = add_eb_bias(c, ["eb_entity"], "market", date_col="date", y_col="y_yes", p_col="mid_yes",
                    main_mask_col="is_main", k=10.0)
    c = add_eb_hierarchy(c, "pid")
    c["logit_mid"] = logit(c["mid_yes"])
    c["md_proj_minus_box_min"] = np.nan'''
bf = patch(bf, [(old_nba_eb, new_nba_eb)], "bench_wf.py")

old_nhl_f = '''        f = _prior_seq_feats(grp["actual"].astype(float).to_numpy())
        t = pd.DataFrame({
            "gid": grp["gid"].values, "pid": pid, "market": mkt,
            "ss_stat_level": f["slow"], "ss_stat_track": f["fast"] - f["slow"],
            "ss_stat_vol": f["vol"], "ss_stat_innov": f["innov"],
        })'''
new_nhl_f = '''        f = _prior_seq_feats(grp["actual"].astype(float).to_numpy())
        kf = _kalman_seq_feats(grp["actual"].astype(float).to_numpy())
        t = pd.DataFrame({
            "gid": grp["gid"].values, "pid": pid, "market": mkt,
            "ss_stat_level": f["slow"], "ss_stat_track": f["fast"] - f["slow"],
            "ss_stat_vol": f["vol"], "ss_stat_innov": f["innov"],
            "kf_stat_level": kf["level"], "kf_stat_trend": kf["trend"],
            "kf_stat_sd": kf["sd"], "kf_stat_innov": kf["innov"],
        })'''
bf = patch(bf, [(old_nhl_f, new_nhl_f)], "bench_wf.py")

old_nhl_eb = '''    c = add_eb_bias(c, ["eb_entity"], "market", date_col="date", y_col="y_yes", p_col="mid_yes",
                    main_mask_col="is_main", k=10.0)
    c["logit_mid"] = logit(c["mid_yes"])
    c["_dataset"] = "hist_nhl"'''
new_nhl_eb = '''    c = add_eb_bias(c, ["eb_entity"], "market", date_col="date", y_col="y_yes", p_col="mid_yes",
                    main_mask_col="is_main", k=10.0)
    c = add_eb_hierarchy(c, "pid")
    c["logit_mid"] = logit(c["mid_yes"])
    c["_dataset"] = "hist_nhl"'''
bf = patch(bf, [(old_nhl_eb, new_nhl_eb)], "bench_wf.py")

old_box_cols = '''    box_cols = ["ss_stat_level", "ss_stat_track", "ss_stat_vol", "ss_stat_innov",
                "ss_min_level", "ss_min_trend", "ss_min_vol", "ss_played_rate", "ss_starter_rate",
                "md_min_3v10", "md_starter_3v10", "md_gp_prior", "md_late_x_drift"]'''
new_box_cols = '''    box_cols = ["ss_stat_level", "ss_stat_track", "ss_stat_vol", "ss_stat_innov",
                "ss_min_level", "ss_min_trend", "ss_min_vol", "ss_played_rate", "ss_starter_rate",
                "md_min_3v10", "md_starter_3v10", "md_gp_prior", "md_late_x_drift"]
    kf_raw_cols = [f"kf_{st}_{a}" for st in ["pts", "reb", "ast", "tpm", "sog"]
                   for a in ["level", "trend", "sd", "innov"]] + [
                   "kf_min_accel", "kf_min_ratio", "kf_min_shock", "kf_min_volratio"]
    box_cols = box_cols + kf_raw_cols'''
bf = patch(bf, [(old_box_cols, new_box_cols)], "bench_wf.py")

old_f3_nb_map = '''    for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                      ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
        c_nb[outn] = np.nan
    for ser, st in stat_map.items():
        mm = c_nb["series"] == ser
        for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                          ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
            col = f"ss_{st}_{src}"
            if col in c_nb.columns:
                c_nb.loc[mm, outn] = c_nb.loc[mm, col]'''
new_f3_nb_map = old_f3_nb_map + '''
    kf_map = [("kf_stat_level", "level"), ("kf_stat_trend", "trend"), ("kf_stat_sd", "sd"), ("kf_stat_innov", "innov")]
    for outn, src in kf_map:
        c_nb[outn] = np.nan
    for ser, st in stat_map.items():
        mm = c_nb["series"] == ser
        for outn, src in kf_map:
            col = f"kf_{st}_{src}"
            if col in c_nb.columns:
                c_nb.loc[mm, outn] = c_nb.loc[mm, col]'''
bf = patch(bf, [(old_f3_nb_map, new_f3_nb_map)], "bench_wf.py")

old_f3_nh_map = '''    for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                      ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
        c_nh[outn] = np.nan
    for ser, st in [("KXNHLPTS", "pts")]:
        mm = c_nh["series"] == ser
        for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                          ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
            col = f"ss_{st}_{src}"
            if col in c_nh.columns:
                c_nh.loc[mm, outn] = c_nh.loc[mm, col]'''
new_f3_nh_map = old_f3_nh_map + '''
    for outn, src in kf_map:
        c_nh[outn] = np.nan
    for ser, st in [("KXNHLPTS", "pts")]:
        mm = c_nh["series"] == ser
        for outn, src in kf_map:
            col = f"kf_{st}_{src}"
            if col in c_nh.columns:
                c_nh.loc[mm, outn] = c_nh.loc[mm, col]'''
bf = patch(bf, [(old_f3_nh_map, new_f3_nh_map)], "bench_wf.py")

old_f3_eb = '''    c = add_eb_bias(c, ["eb_entity"], "series", date_col="date", y_col="y_yes", p_col="mid_yes",
                    main_mask_col="is_main", k=10.0)
    c["logit_mid"] = logit(c["mid_yes"])'''
new_f3_eb = '''    c["ebh_player"] = np.where(c["player_key"].astype(str).str.len() > 0,
                               c["player_key"].astype(str),
                               "__series__|" + c["series"].astype(str))
    c = add_eb_bias(c, ["eb_entity"], "series", date_col="date", y_col="y_yes", p_col="mid_yes",
                    main_mask_col="is_main", k=10.0)
    c = add_eb_hierarchy(c, "ebh_player")
    c["logit_mid"] = logit(c["mid_yes"])'''
bf = patch(bf, [(old_f3_eb, new_f3_eb)], "bench_wf.py")

bf = patch(bf, [
    ('''    d_nba = add_interaction_features(d_nba)
    d_nhl = add_interaction_features(d_nhl)
    d_f3 = add_interaction_features(d_f3)''',
     '''    d_nba = add_v3_variant_features(d_nba)
    d_nhl = add_v3_variant_features(d_nhl)
    d_f3 = add_v3_variant_features(d_f3)'''),
    ('''"feature_construction": "stage-5 (v2) interaction features use strictly prior-only inputs, namely: EB entity residual x alt-rung geometry (ac_slope/ac_abs_line_dist/ac_rung_offset, pregame mid only); prior stat track/innovation x price curvature (pc_logit_sq/pc_mid_sq/pc_ask_asym, pregame quotes only); prior schedule (sr_b2b/sr_rest_days/tc_close_rate_prior) x alt-rung geometry; served model gap (ma_gap/ma_abs_gap, pregame) x prior cross-stat/minutes volatility (xs_pts_vol/ss_min_vol); alt-rung geometry uses pregame mid only; model-ask shrinkage uses served pregame model_p and quotes only; no same-game/current outcome used",''',
     '''"feature_construction": "stage-6 (v3) features use strictly prior-only inputs, namely: local-linear-trend Kalman filter state on prior player stat sequence (level relative to line, trend z, prior standardized innovation, state sd); prior minutes acceleration/regime features (m3-m10 drift change, m3/m10 ratio, shocked deviation, short/long vol ratio); alt-rung curve asymmetry/skew and side-specific curvature from pregame mid only; hierarchical player-level empirical-Bayes prior residual across markets/rungs (parent) with entity-minus-player and series-minus-player gaps and recent-5 residual; all sequences shifted to exclude current game; model-ask shrinkage uses served pregame model_p and quotes only; no same-game/current outcome used",'''),
    ('"variants": list(VARIANT_FEATS.keys()), "run": "v2_refill_stage5",',
     '"variants": list(VARIANT_FEATS.keys()), "run": "v3_refill_stage6",'),
], "bench_wf.py (main)")

# docstring update
bf = bf.replace(
    "FBQ-FS-20261229-1819-0138 v2 refill bench stage (run on Agent37 Tier 2).\nTests NEW stage-5 interaction features (EB residual x alt geometry, prior form x price\ncurvature, schedule x alt geometry, served-model gap x volatility)",
    "FBQ-FS-20261229-1819-0138 v3 refill bench stage (run on Agent37 Tier 2).\nTests NEW stage-6 features (Kalman state, minutes acceleration, alt-curve asymmetry, hierarchical EB)")
bf = bf.replace(
    "stage-5 (v2) interaction features use strictly prior-only inputs",
    "stage-6 (v3) features use strictly prior-only inputs")
bf = bf.replace(
    "/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1819_0138_work/input",
    "/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1819_0138_v3_work/input")
bf = bf.replace(
    "/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1819_0138_v2_work/input",
    "/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1819_0138_v3_work/input")

(WORK / "bench_wf.py").write_text(bf)
print("bench_wf.py patched, size", len(bf))
