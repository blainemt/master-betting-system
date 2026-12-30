import re
from pathlib import Path
src = Path("../fbq_fs_20261228_1733_0018_work/bench_agent37.py").read_text()
src = src.replace("FBQ-FS-20261228-1733-0018", "FBQ-FS-20261229-0500-0045")
src = src.replace("fbq_fs_20261228_1733_0018_work/input", "fbq_fs_20261229_0500_0045_work/input")
src = src.replace('SEED = 2026122818', 'SEED = 2026122905')

helpers = '''

# ---------------------------------------------------------------------------
# NEW variant feature builders (FBQ-FS-20261229-0500-0045)
# ---------------------------------------------------------------------------
def extra_box_features(box, id_col, date_col, order_col, stat_cols, phys_cols=None,
                       min_col="min", has_played=True, has_starter=True):
    """Causal cross-stat prior features + physicality + availability from box scores."""
    box = box.copy()
    box[date_col] = box[date_col].astype(str)
    box = box.sort_values([id_col, date_col, order_col]).reset_index(drop=True)
    feat_rows = []
    for pid, g in box.groupby(id_col, sort=False):
        g = g.sort_values([date_col, order_col])
        n = len(g)
        res = pd.DataFrame(index=g.index)
        res[id_col] = pid
        res[date_col] = g[date_col].values
        mins = pd.to_numeric(g[min_col], errors="coerce").astype(float).to_numpy()
        for sc in stat_cols:
            if sc not in g.columns:
                continue
            vals = pd.to_numeric(g[sc], errors="coerce").astype(float).to_numpy()
            f = _prior_seq_feats(vals)
            res[f"xs_{sc}_level"] = f["slow"]
            res[f"xs_{sc}_track"] = f["fast"] - f["slow"]
            res[f"xs_{sc}_vol"] = f["vol"]
            with np.errstate(divide="ignore", invalid="ignore"):
                pm = np.where(np.isfinite(mins) & (mins > 0), vals / mins, np.nan)
            pf = _prior_seq_feats(pm)
            res[f"xs_{sc}_rate"] = pf["slow"]
        if phys_cols:
            psum = np.zeros(n, dtype=float)
            anyp = np.zeros(n, dtype=bool)
            for pc in phys_cols:
                if pc not in g.columns:
                    continue
                pv = pd.to_numeric(g[pc], errors="coerce").astype(float).to_numpy()
                pf = _prior_seq_feats(pv)
                res[f"xs_phys_{pc}"] = pf["slow"]
                psum = psum + np.where(np.isfinite(pv), pv, 0.0)
                anyp = anyp | np.isfinite(pv)
            if anyp.any():
                with np.errstate(divide="ignore", invalid="ignore"):
                    pidx = np.where(np.isfinite(mins) & (mins > 0), psum / mins, np.nan)
                pf = _prior_seq_feats(pidx)
                res["xs_phys_index"] = pf["slow"]
        played = pd.to_numeric(g["played"], errors="coerce").astype(float).to_numpy() if (has_played and "played" in g.columns) else np.ones(n)
        dnp = 1.0 - played
        fd = _prior_seq_feats(dnp)
        res["av_dnp_rate"] = fd["slow"]
        ps = pd.Series(played)
        res["av_last3_played"] = ps.shift(1).rolling(3, min_periods=1).mean().values
        res["av_last10_played"] = ps.shift(1).rolling(10, min_periods=1).mean().values
        feat_rows.append(res)
    if not feat_rows:
        return pd.DataFrame(columns=[id_col, date_col])
    return pd.concat(feat_rows, ignore_index=True)


def add_hist_nhl_cross(c):
    """Cross-market prior stat sequence from historical NHL modal contract actuals."""
    g = c[c["is_main"].astype(bool)].drop_duplicates(["gid", "pid", "market"]).copy()
    if len(g) == 0:
        return c
    p = g.pivot_table(index=["pid", "gid", "date"], columns="market", values="actual", aggfunc="mean").reset_index()
    mkts = [("player_points", "pts"), ("player_shots_on_goal", "sog")]
    for mkt, st in mkts:
        if mkt not in p.columns:
            p[mkt] = np.nan
    out = []
    for pid, grp in p.groupby("pid", sort=False):
        grp = grp.sort_values(["date", "gid"])
        d = grp[["pid", "gid"]].copy()
        for mkt, st in mkts:
            vals = pd.to_numeric(grp[mkt], errors="coerce").astype(float).to_numpy()
            f = _prior_seq_feats(vals)
            d[f"xs_{st}_level"] = f["slow"]
            d[f"xs_{st}_track"] = f["fast"] - f["slow"]
            d[f"xs_{st}_vol"] = f["vol"]
        out.append(d)
    x = pd.concat(out, ignore_index=True)
    return c.merge(x, on=["pid", "gid"], how="left")


def add_alt_curve_features(df, group_cols):
    """Alt-rung curve geometry from pregame mid only (no outcomes)."""
    df = df.copy()
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["mid_yes"] = pd.to_numeric(df["mid_yes"], errors="coerce")
    if "_line_rank" not in df.columns:
        df["_line_rank"] = df.groupby(group_cols)["line"].rank(method="dense")
    if "is_main" not in df.columns:
        df["is_main"] = df.get("line_role", pd.Series("", index=df.index)).astype(str).eq("main")
    df["is_main"] = df["is_main"].fillna(False).astype(bool)
    if "_main_rank" not in df.columns:
        mr = df[df["is_main"]].groupby(group_cols)["_line_rank"].first()
        df["_main_rank"] = df.set_index(group_cols).index.map(mr)
        df["_main_rank"] = pd.to_numeric(df["_main_rank"], errors="coerce")
    if "_main_line" not in df.columns:
        ml = df[df["is_main"]].groupby(group_cols)["line"].first()
        df["_main_line"] = df.set_index(group_cols).index.map(ml)
        df["_main_line"] = pd.to_numeric(df["_main_line"], errors="coerce")
    mm = df[df["is_main"]].groupby(group_cols)["mid_yes"].first()
    df["_main_mid"] = pd.to_numeric(df.set_index(group_cols).index.map(mm), errors="coerce")
    df["ac_rung_offset"] = df["_line_rank"] - df["_main_rank"]
    df["ac_abs_offset"] = df["ac_rung_offset"].abs()
    df["ac_line_dist"] = df["line"] - df["_main_line"]
    df["ac_abs_line_dist"] = df["ac_line_dist"].abs()
    df["ac_is_main"] = df["is_main"].astype(float)
    df["ac_group_n"] = df.groupby(group_cols)["line"].transform("nunique")
    df["ac_mid_vs_main"] = df["mid_yes"] - df["_main_mid"]
    df = df.sort_values(group_cols + ["line"], kind="mergesort").reset_index(drop=True)
    gb = df.groupby(group_cols, sort=False)
    prev_mid = gb["mid_yes"].shift(1)
    next_mid = gb["mid_yes"].shift(-1)
    prev_line = gb["line"].shift(1)
    next_line = gb["line"].shift(-1)
    mid = df["mid_yes"]
    line = df["line"]
    df["ac_step_prev"] = line - prev_line
    df["ac_step_next"] = next_line - line
    df["ac_prev_mid"] = prev_mid
    df["ac_next_mid"] = next_mid
    both = prev_mid.notna() & next_mid.notna() & (next_line > prev_line)
    slope = pd.Series(np.nan, index=df.index)
    slope[both] = ((next_mid - prev_mid) / (next_line - prev_line))[both]
    only_next = (~both) & next_mid.notna() & (next_line > line)
    slope[only_next] = ((next_mid - mid) / (next_line - line))[only_next]
    only_prev = (~both) & (~only_next) & prev_mid.notna() & (line > prev_line)
    slope[only_prev] = ((mid - prev_mid) / (line - prev_line))[only_prev]
    df["ac_slope"] = slope
    lg = logit(mid)
    lprev = np.log(np.clip(prev_mid, 1e-6, 1 - 1e-6) / (1 - np.clip(prev_mid, 1e-6, 1 - 1e-6)))
    lnext = np.log(np.clip(next_mid, 1e-6, 1 - 1e-6) / (1 - np.clip(next_mid, 1e-6, 1 - 1e-6)))
    lslope = pd.Series(np.nan, index=df.index)
    lslope[both] = ((lnext - lprev) / (next_line - prev_line))[both]
    lslope[only_next] = ((lnext - lg) / (next_line - line))[only_next]
    lslope[only_prev] = ((lg - lprev) / (line - prev_line))[only_prev]
    df["ac_logit_slope"] = lslope.replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    df["ac_local_density"] = df["ac_slope"]
    curv = pd.Series(np.nan, index=df.index)
    curv[both] = (((next_mid - mid) / (next_line - line)) - ((mid - prev_mid) / (line - prev_line)))[both] / ((next_line - prev_line) / 2)[both]
    df["ac_curvature"] = curv.replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    return df


def add_model_ask_features(df):
    """Signed served-model vs market/ask shrinkage features (F3 only; NaN elsewhere)."""
    df = df.copy()
    if "model_p_yes" in df.columns and pd.to_numeric(df["model_p_yes"], errors="coerce").notna().any():
        mp = pd.to_numeric(df["model_p_yes"], errors="coerce")
        mid = pd.to_numeric(df["mid_yes"], errors="coerce")
        ask = pd.to_numeric(df["ask_yes"], errors="coerce")
        gap = mp - mid
        df["ma_gap"] = gap
        df["ma_abs_gap"] = gap.abs()
        df["ma_gap_sq"] = gap * gap
        df["ma_sign"] = np.sign(gap)
        df["ma_gap_x_mid"] = gap * (mid - 0.5)
        df["ma_model_minus_ask"] = mp - ask
        df["ma_model_minus_ask_abs"] = (mp - ask).abs()
        df["ma_spread"] = pd.to_numeric(df.get("spread_yes", np.nan), errors="coerce")
    else:
        for c in ["ma_gap", "ma_abs_gap", "ma_gap_sq", "ma_sign", "ma_gap_x_mid",
                  "ma_model_minus_ask", "ma_model_minus_ask_abs", "ma_spread"]:
            df[c] = np.nan
    return df


def add_f3_availability(df):
    df = df.copy()
    if "proj_minutes" in df.columns:
        df["av_proj_minutes"] = pd.to_numeric(df["proj_minutes"], errors="coerce")
    else:
        df["av_proj_minutes"] = np.nan
    if "injury_status" in df.columns:
        st = df["injury_status"].astype(str).str.strip().str.lower()
        df["av_injury_flag"] = np.where(st.isin(["day-to-day", "questionable", "doubtful", "out", "probable"]), 1.0,
                                        np.where(st.isin(["not listed", "", "nan", "none"]), 0.0, np.nan))
    else:
        df["av_injury_flag"] = np.nan
    return df


CROSS_COLS = (
    [f"xs_{st}_{suf}" for st in ["pts", "reb", "ast", "tpm", "sog", "goals"] for suf in ["level", "track", "vol", "rate"]]
    + ["xs_phys_fga", "xs_phys_fta", "xs_phys_tov", "xs_phys_pf", "xs_phys_stl", "xs_phys_blk", "xs_phys_index"]
)
ALT_COLS = ["ac_rung_offset", "ac_abs_offset", "ac_line_dist", "ac_abs_line_dist", "ac_is_main",
            "ac_group_n", "ac_mid_vs_main", "ac_slope", "ac_logit_slope", "ac_curvature",
            "ac_local_density", "ac_step_prev", "ac_step_next"]
MODEL_ASK_COLS = ["ma_gap", "ma_abs_gap", "ma_gap_sq", "ma_sign", "ma_gap_x_mid",
                  "ma_model_minus_ask", "ma_model_minus_ask_abs", "ma_spread"]
DNP_COLS = ["av_dnp_rate", "av_last3_played", "av_last10_played", "ss_played_rate", "ss_starter_rate",
            "ss_min_level", "ss_min_vol", "md_gp_prior", "md_proj_minus_box_min", "av_injury_flag",
            "av_proj_minutes"]
ALL_VARIANT_COLS = sorted(set(CROSS_COLS + ALT_COLS + MODEL_ASK_COLS + DNP_COLS))


def ensure_variant_cols(df):
    for c in ALL_VARIANT_COLS:
        if c not in df.columns:
            df[c] = np.nan
    return df


'''

anchor = "def build_hist_nba():"
assert anchor in src
src = src.replace(anchor, helpers + "\n" + anchor, 1)

# hist nba: add extra features after bf merge
old = '''    bf = bf.rename(columns={"date_et": "date"})
    c = c.merge(bf, on=["gid", "pid", "date"], how="left")
    stat_map = {"player_assists": "ast", "player_points": "pts", "player_rebounds": "reb", "player_threes": "tpm"}'''
new = '''    bf = bf.rename(columns={"date_et": "date"})
    c = c.merge(bf, on=["gid", "pid", "date"], how="left")
    xf = extra_box_features(box, "pid", "date_et", "gid", ["pts", "reb", "ast", "tpm"],
                            ["fga", "fta", "tov", "pf", "stl", "blk"], min_col="min",
                            has_played=True, has_starter=True)
    xf = xf.rename(columns={"date_et": "date"})
    c = c.merge(xf, on=["gid", "pid", "date"], how="left")
    c = add_alt_curve_features(c, ["gid", "pid", "market"])
    c = add_model_ask_features(c)
    c = ensure_variant_cols(c)
    stat_map = {"player_assists": "ast", "player_points": "pts", "player_rebounds": "reb", "player_threes": "tpm"}'''
assert old in src
src = src.replace(old, new, 1)

# hist nhl: add cross + alt + model ask after fs merge
old = '''    fs = pd.concat(feats, ignore_index=True)
    c = c.merge(fs, on=["gid", "pid", "market"], how="left")
    c = add_line_features(c)'''
new = '''    fs = pd.concat(feats, ignore_index=True)
    c = c.merge(fs, on=["gid", "pid", "market"], how="left")
    c = add_hist_nhl_cross(c)
    c = add_line_features(c)
    c = add_alt_curve_features(c, ["gid", "pid", "market"])
    c = add_model_ask_features(c)
    c = ensure_variant_cols(c)'''
assert old in src
src = src.replace(old, new, 1)

# f3 nba: add extra features after bf merge
old = '''    c_nb = c[nb_mask].drop(columns=[x for x in box_cols + ["md_proj_minus_box_min"] if x in c.columns]).merge(bf, on=["player_key", "date"], how="left", suffixes=("", "_box"))'''
new = '''    c_nb = c[nb_mask].drop(columns=[x for x in box_cols + ["md_proj_minus_box_min"] if x in c.columns]).merge(bf, on=["player_key", "date"], how="left", suffixes=("", "_box"))
    xf_nb = extra_box_features(bnb, "key", "date", "game_id", ["pts", "reb", "ast", "tpm"],
                               ["stl", "blk"], min_col="minutes", has_played=True, has_starter=True)
    xf_nb = xf_nb.rename(columns={"key": "player_key"})
    c_nb = c_nb.merge(xf_nb, on=["player_key", "date"], how="left")'''
assert old in src
src = src.replace(old, new, 1)

# f3 nhl: add extra features after bf2 merge
old = '''    c_nh = c[nh_mask].drop(columns=[x for x in box_cols + ["md_proj_minus_box_min"] if x in c.columns]).merge(bf2, on=["player_key", "date"], how="left", suffixes=("", "_box"))'''
new = '''    c_nh = c[nh_mask].drop(columns=[x for x in box_cols + ["md_proj_minus_box_min"] if x in c.columns]).merge(bf2, on=["player_key", "date"], how="left", suffixes=("", "_box"))
    xf_nh = extra_box_features(bnh, "key", "date", "game_id", ["goals", "ast", "pts", "sog"],
                               None, min_col="minutes", has_played=False, has_starter=False)
    xf_nh = xf_nh.rename(columns={"key": "player_key"})
    c_nh = c_nh.merge(xf_nh, on=["player_key", "date"], how="left")'''
assert old in src
src = src.replace(old, new, 1)

# f3 final: add extra features before _dataset set
old = '''    c["logit_model"] = logit(c["model_p_yes"].fillna(c["mid_yes"]))
    c["_dataset"] = "f3"
    return c'''
new = '''    c["logit_model"] = logit(c["model_p_yes"].fillna(c["mid_yes"]))
    c = add_alt_curve_features(c, ["_group"])
    c = add_model_ask_features(c)
    c = add_f3_availability(c)
    c = ensure_variant_cols(c)
    c["_dataset"] = "f3"
    return c'''
assert old in src
src = src.replace(old, new, 1)

# variant feats
old_v = src[src.index("VARIANT_FEATS = {"):src.index("}\n\n\ndef feature_applicable")]
new_v = '''VARIANT_FEATS = {
    "CROSS_STAT": CROSS_COLS,
    "ALT_CURVE": ALT_COLS,
    "MODEL_ASK_SHRINK": MODEL_ASK_COLS,
    "DNP_VOID": DNP_COLS,
'''
src = src.replace(old_v, new_v, 1)

# skip conditions (old variant names no longer exist)
src = src.replace('if vname == "MIN_DRIFT" and dataset_name == "hist_nhl":\n                    continue', '')
src = src.replace('if vname in ("SS_FORM", "MIN_DRIFT") and ser.startswith("KXNCAAM"):\n                    continue', '')

# feature coverage cols
old = 'cols = SS_COLS + EB_COLS + MD_COLS'
new = 'cols = ALL_VARIANT_COLS'
assert old in src
src = src.replace(old, new, 1)

# leakage feature construction note
src = src.replace('"feature_construction": "box/actual state uses strictly prior dates/games (prior shift); EB bias uses strictly prior dates only; no same-game/current outcome used",',
                  '"feature_construction": "cross-stat/physicality/availability features use strictly prior dates/games; alt-rung geometry uses pregame mid only; model-ask shrinkage uses served pregame model_p and quotes only; no same-game/current outcome used",')

# save
Path("bench_new.py").write_text(src)
print("wrote bench_new.py", len(src))
