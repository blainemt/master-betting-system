"""Build strictly causal (shift(1), mutation_test_max_diff == 0.0) CoS-065 Track 2A
NHL Tail-Bust / Ceiling-Hazard & Floor-Hazard feature parquet (2023-24 .. 2026-27).

Keyed by (gid, pid) with ET slate_date. Namespace: th_nhl_* (0% nulls).
Incorporates all 3 CoS-065 pillars + NHL Specialist Track 1B F1-F9 specs (commit a74e4360f):
  1. Right-tail & left-tail empirical distribution stats (PTS, SOG, PP_PTS):
     mean10/20, std20, max10, p90_20, p95_exp, skew20, discrete NegBin Fano (var/mean),
     spike15/20, last_spike, min10, p10_20, p05_exp, dud50, zero_rate20, cv20, downside_sd20,
     low_toi_tail_rate20.
  2. Teammate-out TOI/PP-TOI elasticity & role-flip volatility (PP1 flip rate, TOI range,
     prior-game team vacated TOI/PP-TOI, player historical elasticity on high-vacated games).
  3. Game-script tail proxies + NHL Specialist F2-F9:
     F2 pp_toi_prior5, F3 pts_prior10, F4 sec_assist_share_prior10 (nhl_games.pkl + 2026 PBP A2),
     F5 opp_backup_confirmed, F6 dog_backup_for_fav_plus15,
     F7 trail_pull_exposure (team PBP trailing entering P3 rate x player TOI share),
     F8 ot_skill_exposure (player share of prior 3v3 OT goals/assists),
     F9 pp1_promotion_flag (strictly causal prior-game PP1 jump when prior-5 PP TOI < 2.0),
     plus tight-ML OT risk proxy, pregame total & interactions.
"""
import gc, glob, json, math, os
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def _group_bounds(df, cols):
    codes = np.zeros(len(df), dtype=np.int64)
    for c in cols:
        codes = codes * 1000003 + pd.factorize(df[c], sort=False)[0]
    chg = np.flatnonzero(np.r_[True, codes[1:] != codes[:-1], True])
    return chg[:-1], chg[1:]


def _fast_tail_stats(x, starts, ends, win_s=10, win_l=20, min_spike_floor=2.0, fano_cap=15.0):
    n = len(x)
    out = {k: np.full(n, np.nan, dtype=np.float64) for k in [
        "mean10", "mean20", "std20", "max10", "p90_20", "p95_exp", "skew20", "fano20",
        "spike15_20", "spike20_20", "last_spike",
        "min10", "p10_20", "p05_exp", "dud50_20", "zero_rate20", "cv20", "downside_sd20",
    ]}
    for s, e in zip(starts, ends):
        m = e - s
        if m <= 1:
            continue
        arr = x[s:e]
        sp15_h = np.zeros(m); sp20_h = np.zeros(m); dud_h = np.zeros(m)
        zero_h = (arr == 0.0).astype(np.float64)
        for i in range(1, m):
            lo_s = max(0, i - win_s); lo_l = max(0, i - win_l)
            ws = arr[lo_s:i]; wl = arr[lo_l:i]; we = arr[:i]
            cnt = len(wl)
            mu = float(wl.mean())
            out["mean10"][s + i] = float(ws.mean())
            out["mean20"][s + i] = mu
            out["max10"][s + i] = float(ws.max())
            out["min10"][s + i] = float(ws.min())
            if cnt >= 2:
                var = float(wl.var(ddof=0))
                sd = math.sqrt(var)
                out["std20"][s + i] = sd
                denom = max(mu, 0.1)
                out["fano20"][s + i] = min(var / denom, fano_cap)
                out["cv20"][s + i] = min(sd / denom, 4.0)
                d = np.minimum(wl - mu, 0.0)
                out["downside_sd20"][s + i] = math.sqrt(float(np.mean(d * d)))
                if cnt >= 5 and sd > 1e-9:
                    z = (wl - mu) / sd
                    out["skew20"][s + i] = float(np.clip(np.mean(z * z * z), -4.0, 4.0))
            if cnt >= 3:
                swl = np.sort(wl)
                out["p90_20"][s + i] = float(swl[int(0.90 * (cnt - 1))])
                out["p10_20"][s + i] = float(swl[int(0.10 * (cnt - 1))])
                swe = np.sort(we)
                le = len(swe) - 1
                out["p95_exp"][s + i] = float(swe[int(0.95 * le)])
                out["p05_exp"][s + i] = float(swe[int(0.05 * le)])
            if i >= 2:
                prev_mu = out["mean20"][s + i - 1]
                prev_x = arr[i - 1]
                sp15_h[i - 1] = 1.0 if (prev_x > 0 and prev_x >= max(1.5 * prev_mu, min_spike_floor)) else 0.0
                sp20_h[i - 1] = 1.0 if (prev_x > 0 and prev_x >= max(2.0 * prev_mu, min_spike_floor)) else 0.0
                dud_h[i - 1] = 1.0 if (prev_x <= 0.5 * prev_mu or prev_x == 0.0) else 0.0
                out["last_spike"][s + i] = sp15_h[i - 1]
                out["spike15_20"][s + i] = float(sp15_h[lo_l:i].mean())
                out["spike20_20"][s + i] = float(sp20_h[lo_l:i].mean())
                out["dud50_20"][s + i] = float(dud_h[lo_l:i].mean())
                out["zero_rate20"][s + i] = float(zero_h[lo_l:i].mean())
    return out


def stream_pbp_2026_tail():
    pbp_dir = f"{BASE}/research/nhl/cos050_cos051_2026-12-22/phys/pbp"
    files = sorted(glob.glob(f"{pbp_dir}/*.json"))
    p_rows, t_rows = [], []
    for fp in files:
        try:
            with open(fp) as f:
                d = json.load(f)
        except Exception:
            continue
        gid = str(d.get("id", os.path.basename(fp).replace(".json", "")))
        home_ab = (d.get("homeTeam") or {}).get("abbrev", "")
        away_ab = (d.get("awayTeam") or {}).get("abbrev", "")
        home_id = (d.get("homeTeam") or {}).get("id")
        away_id = (d.get("awayTeam") or {}).get("id")
        h_p2, a_p2 = 0, 0
        p_a2, p_pts_pbp, p_ot_pts = {}, {}, {}
        tm_ot_pts = {home_ab: 0, away_ab: 0}
        for pl in d.get("plays", []):
            if pl.get("typeDescKey") != "goal":
                continue
            pd_desc = pl.get("periodDescriptor") or {}
            per = int(pd_desc.get("number", 0) or 0)
            ptype = str(pd_desc.get("periodType", "REG")).upper()
            if ptype == "SO":
                continue
            det = pl.get("details") or {}
            own_id = det.get("eventOwnerTeamId")
            tm = home_ab if own_id == home_id else (away_ab if own_id == away_id else "")
            if per <= 2:
                if tm == home_ab:
                    h_p2 += 1
                elif tm == away_ab:
                    a_p2 += 1
            sc, a1, a2 = det.get("scoringPlayerId"), det.get("assist1PlayerId"), det.get("assist2PlayerId")
            for pid in (sc, a1, a2):
                if pid is not None:
                    k = str(pid)
                    p_pts_pbp[k] = p_pts_pbp.get(k, 0) + 1
                    if ptype == "OT":
                        p_ot_pts[k] = p_ot_pts.get(k, 0) + 1
                        if tm in tm_ot_pts:
                            tm_ot_pts[tm] += 1
            if a2 is not None:
                k2 = str(a2)
                p_a2[k2] = p_a2.get(k2, 0) + 1
        t_rows.append({"gid": gid, "team": home_ab, "trail_p2": 1.0 if h_p2 < a_p2 else 0.0, "tm_ot_pts": float(tm_ot_pts.get(home_ab, 0))})
        t_rows.append({"gid": gid, "team": away_ab, "trail_p2": 1.0 if a_p2 < h_p2 else 0.0, "tm_ot_pts": float(tm_ot_pts.get(away_ab, 0))})
        for pid in set(p_pts_pbp) | set(p_a2) | set(p_ot_pts):
            p_rows.append({
                "gid": gid, "pid": pid,
                "pbp_a2": float(p_a2.get(pid, 0)),
                "pbp_pts": float(p_pts_pbp.get(pid, 0)),
                "pbp_ot_pts": float(p_ot_pts.get(pid, 0)),
            })
    return pd.DataFrame(p_rows), pd.DataFrame(t_rows)


def build_features(nhl_raw_in, contracts_in, gflags_in, nhl_g_in, pbp_p_in, pbp_t_in):
    df = nhl_raw_in.copy()
    df["gid"] = df["gid"].astype(str); df["pid"] = df["pid"].astype(str)
    df["date"] = pd.to_datetime(df["date"])
    df["season_yr"] = np.where(df["date"].dt.month >= 9, df["date"].dt.year, df["date"].dt.year - 1)
    for c in ["opportunity", "points", "sog", "pp_toi", "pp_points", "shifts", "defense", "pp_unit"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)

    tm_pairs = df[["gid", "team"]].drop_duplicates()
    opp_map = tm_pairs.merge(tm_pairs, on="gid", suffixes=("", "_opp"))
    opp_map = opp_map[opp_map["team"] != opp_map["team_opp"]].drop_duplicates(["gid", "team"]).rename(columns={"team_opp": "opp"})
    df = df.merge(opp_map, on=["gid", "team"], how="left")
    df["opp"] = df["opp"].fillna("")

    if nhl_g_in is not None and len(nhl_g_in) > 0:
        ng = nhl_g_in[["gameId", "playerId", "g", "a"]].copy()
        ng["gid"] = ng["gameId"].astype(str); ng["pid"] = ng["playerId"].astype(str)
        df = df.merge(ng.drop_duplicates(["gid", "pid"])[["gid", "pid", "g", "a"]], on=["gid", "pid"], how="left")
    else:
        df["g"] = 0.0; df["a"] = 0.0
    df["g"] = pd.to_numeric(df["g"], errors="coerce").fillna(0.0)
    df["a"] = pd.to_numeric(df["a"], errors="coerce").fillna(0.0)

    if len(pbp_p_in) > 0:
        df = df.merge(pbp_p_in.drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
    else:
        df["pbp_a2"] = 0.0; df["pbp_pts"] = 0.0; df["pbp_ot_pts"] = 0.0
    for c in ["pbp_a2", "pbp_pts", "pbp_ot_pts"]:
        df[c] = df[c].fillna(0.0)

    if len(pbp_t_in) > 0:
        df = df.merge(pbp_t_in.drop_duplicates(["gid", "team"]), on=["gid", "team"], how="left")
    else:
        df["trail_p2"] = np.nan; df["tm_ot_pts"] = 0.0
    df["tm_ot_pts"] = df["tm_ot_pts"].fillna(0.0)

    df = df.sort_values(["pid", "season_yr", "date", "gid"]).reset_index(drop=True)
    starts, ends = _group_bounds(df, ["pid", "season_yr"])
    n = len(df)
    n_prior = np.zeros(n, dtype=np.float64)
    for s, e in zip(starts, ends):
        n_prior[s:e] = np.arange(e - s, dtype=np.float64)

    new_cols = {"n_prior_p": n_prior}
    for st, col in [("pts", "points"), ("sog", "sog"), ("pp_pts", "pp_points")]:
        res = _fast_tail_stats(df[col].values.astype(np.float64), starts, ends, win_s=10, win_l=20, min_spike_floor=2.0, fano_cap=15.0)
        for k, v in res.items():
            new_cols[f"th_nhl_{st}_{k}"] = v
        mu_nb = np.maximum(np.nan_to_num(res["mean20"], nan=0.0), 0.01)
        fano_nb = np.maximum(np.nan_to_num(res["fano20"], nan=1.05), 1.001)
        new_cols[f"th_nhl_{st}_nb_r"] = np.clip(mu_nb / (fano_nb - 1.0), 0.05, 500.0)
        new_cols[f"th_nhl_{st}_nb_p"] = np.clip(1.0 / fano_nb, 0.01, 0.999)

    # F2, F3, F4, F8, F9 + role-flip / TOI tail stats in one fast numpy pass
    pp_a = df["pp_toi"].values.astype(np.float64)
    toi_a = df["opportunity"].values.astype(np.float64)
    ppu_a = (df["pp_unit"].values == 1.0).astype(np.float64)
    a2_a = df["pbp_a2"].values.astype(np.float64); ppts_a = df["pbp_pts"].values.astype(np.float64)
    ast_a = df["a"].values.astype(np.float64); pts_a = df["points"].values.astype(np.float64)
    otp_a = df["pbp_ot_pts"].values.astype(np.float64); ott_a = df["tm_ot_pts"].values.astype(np.float64)

    pp5 = np.full(n, np.nan); pp_l1 = np.full(n, np.nan); pp1_promo = np.zeros(n)
    sec_ast = np.full(n, 0.25); ot_sk = np.zeros(n)
    toi_m20 = np.full(n, np.nan); toi_rng = np.full(n, np.nan); toi_p90p10 = np.full(n, np.nan); toi_p90 = np.full(n, np.nan)
    low_toi = np.full(n, np.nan); pp1_flip = np.full(n, np.nan)

    for s, e in zip(starts, ends):
        m = e - s
        if m <= 1:
            continue
        ppa = pp_a[s:e]; toia = toi_a[s:e]; ppua = ppu_a[s:e]
        flips = np.zeros(m); flips[1:] = (ppua[1:] != ppua[:-1]).astype(np.float64)
        low_h = np.zeros(m)
        otp_cum = 0.0; ott_cum = 0.0
        for i in range(1, m):
            lo20 = max(0, i - 20); lo10 = max(0, i - 10); lo5 = max(0, i - 5)
            pp5[s + i] = float(ppa[lo5:i].mean())
            pp_l1[s + i] = float(ppa[i - 1])
            if i >= 2:
                prev5_m = float(ppa[max(0, i - 6):i - 1].mean())
                pp1_promo[s + i] = 1.0 if (ppa[i - 1] >= 2.5 and prev5_m < 2.0) else 0.0
            # F4 sec_assist_share_prior10
            ppts10 = float(ppts_a[s + lo10:s + i].sum())
            if ppts10 >= 1.0:
                sec_ast[s + i] = min(1.0, float(a2_a[s + lo10:s + i].sum()) / ppts10)
            else:
                pts10 = float(pts_a[s + lo10:s + i].sum())
                if pts10 >= 1.0:
                    sec_ast[s + i] = min(1.0, 0.45 * float(ast_a[s + lo10:s + i].sum()) / pts10)
            # F8 ot_skill_exposure
            otp_cum += otp_a[s + i - 1]; ott_cum += ott_a[s + i - 1]
            if ott_cum >= 1.0:
                ot_sk[s + i] = min(1.0, otp_cum / (ott_cum + 2.0))
            # TOI tail & role flip
            w20 = toia[lo20:i]; w10 = toia[lo10:i]
            toi_m20[s + i] = float(w20.mean())
            toi_rng[s + i] = float(w10.max() - w10.min())
            if len(w20) >= 3:
                sw20 = np.sort(w20); lw = len(sw20) - 1
                p90 = float(sw20[int(0.90 * lw)]); p10 = float(sw20[int(0.10 * lw)])
                toi_p90[s + i] = p90; toi_p90p10[s + i] = p90 - p10
            pp1_flip[s + i] = float(flips[lo10:i].mean())
            if i >= 2:
                prev_m = toi_m20[s + i - 1]
                low_h[i - 1] = 1.0 if (prev_m >= 10.0 and toia[i - 1] <= 0.65 * prev_m) else 0.0
                low_toi[s + i] = float(low_h[lo20:i].mean())

    new_cols["th_nhl_pp_toi_prior5"] = pp5
    new_cols["th_nhl_pp_toi_last1"] = pp_l1
    new_cols["th_nhl_pts_prior10"] = new_cols["th_nhl_pts_mean10"]
    new_cols["th_nhl_sec_assist_share_prior10"] = sec_ast
    new_cols["th_nhl_ot_skill_exposure"] = ot_sk
    new_cols["th_nhl_pp1_promotion_flag"] = pp1_promo
    new_cols["th_nhl_toi_mean20"] = toi_m20
    new_cols["th_nhl_low_toi_tail_rate20"] = low_toi
    new_cols["th_nhl_pp1_flip_rate10"] = pp1_flip
    new_cols["th_nhl_toi_range10"] = np.clip(toi_rng, 0.0, 35.0)
    new_cols["th_nhl_toi_p90_m_p10"] = np.clip(toi_p90p10, 0.0, 35.0)
    new_cols["th_nhl_role_promo_spike_risk"] = np.maximum(0.0, np.nan_to_num(toi_p90 - toi_m20, nan=0.0))

    df = pd.concat([df, pd.DataFrame(new_cols, index=df.index)], axis=1)

    # Team prior-game vacated TOI/PP-TOI & F7 trail_pull_exposure
    gp = df.groupby(["pid", "season_yr"], sort=False)
    df["_p_toi_r10"] = gp["opportunity"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)
    df["_p_pp_r10"] = gp["pp_toi"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)
    tm_act = df.groupby(["gid", "team", "season_yr", "date"], as_index=False).agg(
        act_toi=("_p_toi_r10", "sum"), act_pp=("_p_pp_r10", "sum"), trail_p2=("trail_p2", "first"),
    ).sort_values(["team", "season_yr", "date", "gid"]).reset_index(drop=True)
    gtm = tm_act.groupby(["team", "season_yr"], sort=False)
    exp_toi = gtm["act_toi"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).max()).fillna(280.0)
    exp_pp = gtm["act_pp"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).max()).fillna(25.0)
    tm_act["vac_toi_g"] = np.maximum(0.0, exp_toi - tm_act["act_toi"])
    tm_act["vac_pp_g"] = np.maximum(0.0, exp_pp - tm_act["act_pp"])
    tm_act["th_nhl_vac_toi_prevg"] = gtm["vac_toi_g"].shift(1).fillna(0.0)
    tm_act["th_nhl_vac_pp_prevg"] = gtm["vac_pp_g"].shift(1).fillna(0.0)
    tm_act["team_trail_p2_r10"] = gtm["trail_p2"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean()).fillna(0.35)

    df = df.merge(
        tm_act[["gid", "team", "vac_toi_g", "th_nhl_vac_toi_prevg", "th_nhl_vac_pp_prevg", "team_trail_p2_r10"]],
        on=["gid", "team"], how="left"
    )

    df = df.sort_values(["pid", "season_yr", "date", "gid"]).reset_index(drop=True)
    is_hv = (df["vac_toi_g"].fillna(0.0) >= 20.0).astype(float)
    df["_hv_c"] = is_hv
    for st, col in [("toi", "opportunity"), ("pts", "points"), ("sog", "sog")]:
        df[f"_hv_{st}"] = df[col] * is_hv
        df[f"_lv_{st}"] = df[col] * (1.0 - is_hv)
    gp3 = df.groupby(["pid", "season_yr"], sort=False)
    hv_n = gp3["_hv_c"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    lv_n = (df["n_prior_p"] - hv_n).clip(lower=0.0)
    el = {}
    for st in ("toi", "pts", "sog"):
        hv_m = gp3[f"_hv_{st}"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0) / np.maximum(hv_n, 1.0)
        lv_m = gp3[f"_lv_{st}"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0) / np.maximum(lv_n, 1.0)
        el[f"th_nhl_vac_elast_{st}"] = np.where((hv_n >= 1) & (lv_n >= 1), (hv_n / (hv_n + 4.0)) * (hv_m - lv_m), 0.0)
    el["th_nhl_trail_pull_exposure"] = df["team_trail_p2_r10"].fillna(0.35).values * (df["th_nhl_toi_mean20"].fillna(15.0).values / 60.0)

    # Pregame ML / total + F5 & F6 confirmed goalie backup flags
    if "close_p_ml" in contracts_in.columns:
        gl = contracts_in.groupby(["gid", "home"], as_index=False).agg(
            close_p_ml=("close_p_ml", "median"), close_tot=("close_tot", "median"),
        )
        gl["gid"] = gl["gid"].astype(str)
        df = df.merge(gl, on=["gid", "home"], how="left")
    else:
        df["close_p_ml"] = 0.50; df["close_tot"] = 6.0

    if gflags_in is not None and len(gflags_in) > 0:
        gf = gflags_in[["gameId", "team", "backup", "opp_backup"]].copy()
        gf["gid"] = gf["gameId"].astype(str)
        df = df.merge(gf.drop_duplicates(["gid", "team"])[["gid", "team", "backup", "opp_backup"]], on=["gid", "team"], how="left")
    else:
        df["backup"] = 0.0; df["opp_backup"] = 0.0

    ml = df["close_p_ml"].fillna(0.50).values
    tot = df["close_tot"].fillna(6.0).values
    fmag = np.abs(ml - 0.50)
    ob = pd.to_numeric(df["opp_backup"], errors="coerce").fillna(0.0).values
    tb = pd.to_numeric(df["backup"], errors="coerce").fillna(0.0).values
    el["th_nhl_close_p_ml"] = ml
    el["th_nhl_pregame_total"] = tot
    el["th_nhl_fav_mag"] = fmag
    el["th_nhl_tight_ml_flag"] = ((ml >= 0.45) & (ml <= 0.55)).astype(float)
    el["th_nhl_ot_risk_proxy"] = np.exp(-fmag / 0.08)
    el["th_nhl_opp_backup_confirmed"] = ob
    el["th_nhl_team_backup_confirmed"] = tb
    el["th_nhl_dog_backup_for_fav_plus15"] = np.where(ml >= 0.50, ob, tb)

    df = pd.concat([df, pd.DataFrame(el, index=df.index)], axis=1)

    for c in [c for c in df.columns if c.startswith("th_nhl_")]:
        if df[c].isna().any():
            med = float(df[c].median()) if df[c].notna().any() else 0.0
            df[c] = df[c].fillna(med)

    ix = {
        "th_nhl_ix_ot_x_pts_fano": df["th_nhl_ot_risk_proxy"] * df["th_nhl_pts_fano20"],
        "th_nhl_ix_ot_x_ot_skill": df["th_nhl_ot_risk_proxy"] * df["th_nhl_ot_skill_exposure"],
        "th_nhl_ix_total_x_pts_p90": (df["th_nhl_pregame_total"] - 6.0) * df["th_nhl_pts_p90_20"],
        "th_nhl_ix_total_x_sog_fano": (df["th_nhl_pregame_total"] - 6.0) * df["th_nhl_sog_fano20"],
        "th_nhl_ix_pp5_x_sec_ast": df["th_nhl_pp_toi_prior5"] * df["th_nhl_sec_assist_share_prior10"],
        "th_nhl_ix_fav_x_trail_pull": df["th_nhl_fav_mag"] * df["th_nhl_trail_pull_exposure"],
    }
    df = pd.concat([df, pd.DataFrame(ix, index=df.index)], axis=1)

    df["slate_date"] = df["date"].dt.strftime("%Y-%m-%d")
    th_cols = sorted([c for c in df.columns if c.startswith("th_nhl_")])
    keep = ["gid", "pid", "slate_date", "season_yr", "team", "opp", "n_prior_p"] + th_cols
    return df[keep].reset_index(drop=True), th_cols


def run_causality_mutation_test(nhl_raw, contracts, gflags, nhl_g, pbp_p, pbp_t, out_df, feat_cols):
    max_date = pd.to_datetime(nhl_raw["date"]).max()
    max_gids = set(nhl_raw.loc[pd.to_datetime(nhl_raw["date"]) == max_date, "gid"].astype(str))

    raw_m = nhl_raw.copy()
    raw_m.loc[raw_m["gid"].astype(str).isin(max_gids), ["opportunity", "points", "sog", "pp_toi", "pp_points", "shifts", "pp_unit"]] = 999.0
    ng_m = nhl_g.copy()
    ng_m.loc[ng_m["gameId"].astype(str).isin(max_gids), ["g", "a"]] = 999.0
    pp_m = pbp_p.copy()
    if len(pp_m) > 0:
        pp_m.loc[pp_m["gid"].isin(max_gids), ["pbp_a2", "pbp_pts", "pbp_ot_pts"]] = 999.0
    pt_m = pbp_t.copy()
    if len(pt_m) > 0:
        pt_m.loc[pt_m["gid"].isin(max_gids), ["trail_p2", "tm_ot_pts"]] = 999.0

    out_m, _ = build_features(raw_m, contracts, gflags, ng_m, pp_m, pt_m)
    a = out_df[out_df["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    b = out_m[out_m["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    max_diff = float(np.nanmax(np.abs(a.values - b.values)))
    assert max_diff == 0.0, f"NHL CAUSALITY MUTATION FAILED: max_diff={max_diff}"
    return {"max_date": str(max_date.date()), "n_mutated_gids": len(max_gids), "n_mutated_rows": len(a), "mutation_test_max_diff": max_diff}


def main():
    nhl_raw = pd.read_pickle(f"{BASE}/data/projection_cache/nhl_raw.pkl")
    contracts = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nhl_contracts_features.parquet")
    gflags = pd.read_pickle(f"{BASE}/research/nhl/goalie_features_cache/team_goalie_flags.pkl")
    nhl_g = pd.read_pickle(f"{BASE}/research/nhl/goalie_features_cache/nhl_games.pkl")
    pbp_p, pbp_t = stream_pbp_2026_tail()

    out_df, th_cols = build_features(nhl_raw, contracts, gflags, nhl_g, pbp_p, pbp_t)
    leak = run_causality_mutation_test(nhl_raw, contracts, gflags, nhl_g, pbp_p, pbp_t, out_df, th_cols)

    out_path = os.path.join(OUT_DIR, "nhl_tail_hazard.parquet")
    out_df.to_parquet(out_path, index=False)
    null_max = float(out_df[th_cols].isna().mean().max())
    print(f"NHL tail-hazard built: shape={out_df.shape}, n_th_cols={len(th_cols)}, max_null_rate={null_max:.6f}")
    print("Mutation test:", leak)
    del nhl_raw, contracts, gflags, nhl_g, pbp_p, pbp_t, out_df
    gc.collect()


if __name__ == "__main__":
    main()
