"""Build strictly leak-free NHL CoS-061 Track A (deployment/rotation/PP-trends/score-effects/ENG)
and Track B (line/pair matchup, shot-quality HD xG, goalie GSAx) features across 2023-24 .. 2026-27.
Output: research/matchup_features/cos061_tactical/nhl_tactical_features.parquet keyed by (gid, pid).
"""
import gc, glob, json, math, os
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

def stream_pbp_2026():
    """Stream 600 2026-27 PBP JSONs 1 game at a time (RAM-lean) for HD shots, xG, O-zone FO, and goalie GSAx."""
    pbps = sorted(glob.glob(f"{BASE}/research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json"))
    p_rows, t_rows, g_rows = [], [], []
    for fp in pbps:
        with open(fp) as f:
            d = json.load(f)
        gid = str(d.get("id", ""))
        gdate = d.get("gameDate", "")
        ht = (d.get("homeTeam") or {})
        at = (d.get("awayTeam") or {})
        hid, habbr = ht.get("id"), ht.get("abbrev", "")
        aid, aabbr = at.get("id"), at.get("abbrev", "")
        id2abbr = {hid: habbr, aid: aabbr}

        p_hd, p_xg, p_sog5, p_ozfo, p_totfo = {}, {}, {}, {}, {}
        t_hd_a, t_xg_a = {habbr: 0.0, aabbr: 0.0}, {habbr: 0.0, aabbr: 0.0}
        g_xg, g_ga = {}, {}

        for pl in d.get("plays", []):
            tk = pl.get("typeDescKey")
            det = pl.get("details") or {}
            sit = str(pl.get("situationCode") or "")
            if tk in ("shot-on-goal", "goal"):
                pid = str(det.get("scoringPlayerId") if tk == "goal" else det.get("shootingPlayerId") or "")
                own_tm = id2abbr.get(det.get("eventOwnerTeamId"), "")
                opp_tm = aabbr if own_tm == habbr else habbr if own_tm == aabbr else ""
                x = det.get("xCoord")
                y = det.get("yCoord")
                # Distance to nearest net (x = +-89, y = 0)
                if x is not None and y is not None:
                    dist = math.hypot(89.0 - abs(float(x)), float(y))
                    ang = math.atan2(abs(float(y)), max(1.0, 89.0 - abs(float(x))))
                    # Standard distance+angle logistic xG proxy
                    xg = 1.0 / (1.0 + math.exp(-( -0.65 - 0.055 * dist - 0.45 * ang)))
                    is_hd = 1.0 if (dist <= 25.0 and abs(float(y)) <= 16.0) else 0.0
                else:
                    xg, is_hd = 0.075, 0.0
                is_goal = 1.0 if tk == "goal" else 0.0
                gid_goalie = det.get("goalieInNetId")
                if pid:
                    p_hd[pid] = p_hd.get(pid, 0.0) + is_hd
                    p_xg[pid] = p_xg.get(pid, 0.0) + xg
                    if sit == "1551":
                        p_sog5[pid] = p_sog5.get(pid, 0.0) + 1.0
                if opp_tm in t_hd_a and gid_goalie is not None:
                    t_hd_a[opp_tm] += is_hd
                    t_xg_a[opp_tm] += xg
                if gid_goalie is not None:
                    gk = str(gid_goalie)
                    g_xg[gk] = g_xg.get(gk, 0.0) + xg
                    g_ga[gk] = g_ga.get(gk, 0.0) + is_goal
            elif tk == "faceoff":
                zc = det.get("zoneCode")
                for key_p in ("winningPlayerId", "losingPlayerId"):
                    pid = str(det.get(key_p) or "")
                    if pid:
                        p_totfo[pid] = p_totfo.get(pid, 0.0) + 1.0
                        if zc == "O":
                            p_ozfo[pid] = p_ozfo.get(pid, 0.0) + 1.0

        for pid in set(p_hd) | set(p_xg) | set(p_totfo):
            p_rows.append({
                "gid": gid, "pid": pid,
                "pbp_hd": p_hd.get(pid, 0.0),
                "pbp_xg": p_xg.get(pid, 0.0),
                "pbp_sog5": p_sog5.get(pid, 0.0),
                "pbp_ozfo": p_ozfo.get(pid, 0.0),
                "pbp_totfo": p_totfo.get(pid, 0.0),
            })
        for tm in (habbr, aabbr):
            if tm:
                t_rows.append({"gid": gid, "team": tm, "date": gdate, "t_hd_a": t_hd_a[tm], "t_xg_a": t_xg_a[tm]})
        for gk in g_xg:
            g_rows.append({"gid": gid, "date": gdate, "goalie_id": gk, "g_xg": g_xg[gk], "g_ga": g_ga[gk]})

    return pd.DataFrame(p_rows), pd.DataFrame(t_rows), pd.DataFrame(g_rows)

def build_features(nhl_raw_in, contracts_in, gflags_in, pbp_p, pbp_t, pbp_g):
    raw = nhl_raw_in.copy()
    raw["gid"] = raw["gid"].astype(str)
    raw["pid"] = raw["pid"].astype(str)
    raw["date"] = pd.to_datetime(raw["date"])
    raw["season_yr"] = np.where(raw["date"].dt.month >= 9, raw["date"].dt.year, raw["date"].dt.year - 1)
    raw["pos_D"] = raw["defense"].fillna(0).astype(int)
    raw["toi"] = raw["opportunity"].fillna(0.0).astype(float)
    raw["pp_toi"] = raw["pp_toi"].fillna(0.0).astype(float)
    raw["ev_toi"] = np.maximum(0.0, raw["toi"] - raw["pp_toi"])
    raw["pp_share"] = np.where(raw["toi"] > 0.5, raw["pp_toi"] / raw["toi"], 0.0)
    raw["shifts"] = raw["shifts"].fillna(0.0).astype(float)
    raw["shift_len"] = np.where(raw["shifts"] > 0, raw["toi"] / raw["shifts"], np.nan)

    # Map opponent per gid
    g_teams = raw[["gid", "team"]].drop_duplicates()
    opp_map = g_teams.merge(g_teams, on="gid", suffixes=("", "_opp"))
    opp_map = opp_map[opp_map["team"] != opp_map["team_opp"]].drop_duplicates(["gid", "team"])
    raw = raw.merge(opp_map.rename(columns={"team_opp": "opp"}), on=["gid", "team"], how="left")

    # Merge 2026 PBP player stats
    if len(pbp_p) > 0:
        raw = raw.merge(pbp_p, on=["gid", "pid"], how="left")
        raw["has_pbp_2026"] = raw["pbp_xg"].notna().astype(float)
        for c in ("pbp_hd", "pbp_xg", "pbp_sog5", "pbp_ozfo", "pbp_totfo"):
            raw[c] = raw[c].fillna(0.0)
    else:
        raw["has_pbp_2026"] = 0.0
        for c in ("pbp_hd", "pbp_xg", "pbp_sog5", "pbp_ozfo", "pbp_totfo"):
            raw[c] = 0.0

    # ---- 1. PLAYER PRIOR DEPLOYMENT (TRACK A) & SHOT-QUALITY (TRACK B) ----
    raw = raw.sort_values(["pid", "season_yr", "date", "gid"]).reset_index(drop=True)
    gp = raw.groupby(["pid", "season_yr"], sort=False)
    raw["n_prior_p"] = gp.cumcount()

    toi10 = gp["toi"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum()).fillna(0.0)
    ev10 = gp["ev_toi"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum()).fillna(0.0)
    pp10 = gp["pp_toi"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum()).fillna(0.0)
    toi3 = gp["toi"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum()).fillna(0.0)
    pp3 = gp["pp_toi"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum()).fillna(0.0)
    sog10 = gp["sog"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum()).fillna(0.0)
    pts10 = gp["points"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum()).fillna(0.0)
    pp_pts10 = gp["pp_points"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum()).fillna(0.0)

    raw["ta_nhl_toi_std10"] = gp["toi"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std()).fillna(2.2)
    toi_m10 = gp["toi"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(16.0)
    raw["ta_nhl_toi_cv10"] = raw["ta_nhl_toi_std10"] / np.maximum(toi_m10, 6.0)
    raw["ta_nhl_shift_len_prior"] = gp["shift_len"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.78)
    raw["ta_nhl_pp_share_prior10"] = (pp10 + 0.12 * 30.0) / (toi10 + 30.0)
    pp_share3 = (pp3 + 0.12 * 15.0) / (toi3 + 15.0)
    raw["ta_nhl_pp_share_trend"] = pp_share3 - raw["ta_nhl_pp_share_prior10"]
    raw["ev_toi_prior5"] = gp["ev_toi"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(14.0)

    # Prior EV TOI rank within team & position group (F vs D) — strictly computed from prior5 EV TOI!
    raw["ta_nhl_ev_toi_rank_prior"] = raw.groupby(["gid", "team", "pos_D"])["ev_toi_prior5"].rank(ascending=False, method="average")
    team_ev_sum = raw.groupby(["gid", "team", "pos_D"])["ev_toi_prior5"].transform("sum").replace(0, np.nan)
    raw["tb_nhl_ev_toi_share_prior"] = (raw["ev_toi_prior5"] / team_ev_sum).fillna(0.10)
    is_top_deploy = np.where(raw["pos_D"] == 0, (raw["ta_nhl_ev_toi_rank_prior"] <= 6.0).astype(float), (raw["ta_nhl_ev_toi_rank_prior"] <= 2.0).astype(float))
    raw["ta_nhl_home_last_change_top"] = raw["home"].fillna(0).astype(float) * is_top_deploy

    # Track B player shot/scoring profile (shrunk per-60 rates)
    raw["tb_nhl_p_sog60_prior"] = (sog10 * 60.0 + 7.5 * 60.0) / (toi10 + 60.0)
    raw["tb_nhl_p_pts60_prior"] = (pts10 * 60.0 + 1.8 * 60.0) / (toi10 + 60.0)
    raw["tb_nhl_p_pp_pts_share_prior"] = (pp_pts10 + 0.25 * 3.0) / (pts10 + 3.0)

    # 2026 PBP player HD shot rate, xG/60, and O-zone faceoff share (strictly shift(1)!)
    hd10 = gp["pbp_hd"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum()).fillna(0.0)
    xg10 = gp["pbp_xg"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum()).fillna(0.0)
    oz10 = gp["pbp_ozfo"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum()).fillna(0.0)
    tfo10 = gp["pbp_totfo"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum()).fillna(0.0)
    raw["tb_nhl_p_hd60_prior"] = np.where(raw["has_pbp_2026"] > 0, (hd10 * 60.0 + 2.0 * 60.0) / (toi10 + 60.0), 2.0)
    raw["tb_nhl_p_xg60_prior"] = np.where(raw["has_pbp_2026"] > 0, (xg10 * 60.0 + 0.65 * 60.0) / (toi10 + 60.0), 0.65)
    raw["ta_nhl_p_oz_fo_share_prior"] = np.where(raw["has_pbp_2026"] > 0, (oz10 + 0.35 * 10.0) / (tfo10 + 10.0), 0.35)

    # ---- 2. TEAM & OPPONENT PRIOR SCORE-EFFECTS, ENG, DEFENSE & GOALIE ----
    # Pull strictly prior team/opp fields from fs_nhl_contracts_features (keyed by gid, home)
    c_cols = [
        "gid", "home", "close_p_ml", "close_tot", "pull_secs", "en_gf", "en_ga",
        "pens_drawn", "block_rate", "hits", "fo_pct", "ppg_for", "ppg_against",
        "opp_pull_secs", "opp_en_gf", "opp_en_ga", "opp_pens_drawn", "opp_block_rate",
        "opp_hits", "opp_fo_pct", "opp_ppg_for", "opp_ppg_against", "opp_backup",
        "opp_team_ga10", "opp_team_sog_a10",
    ]
    c_sub = contracts_in[[c for c in c_cols if c in contracts_in.columns]].copy()
    c_sub["gid"] = c_sub["gid"].astype(str)
    c_sub["home"] = c_sub["home"].astype(int)
    c_team = c_sub.groupby(["gid", "home"], as_index=False).first()
    raw = raw.merge(c_team, on=["gid", "home"], how="left")

    # Goalie flags (team_goalie_flags.pkl: opp_g_q, opp_g_sv_reg, opp_backup)
    gf = gflags_in[["gameId", "team", "opp_g_q", "opp_g_sv_reg", "opp_backup", "opp_starter"]].copy()
    gf["gid"] = gf["gameId"].astype(str)
    gf = gf.rename(columns={"opp_backup": "gf_opp_backup"}).drop(columns=["gameId"]).drop_duplicates(["gid", "team"])
    raw = raw.merge(gf, on=["gid", "team"], how="left")

    # 2026 PBP team HD shots allowed prior & goalie GSAx prior (strictly shift(1)!)
    if len(pbp_t) > 0:
        pt = pbp_t.copy()
        pt["date"] = pd.to_datetime(pt["date"])
        pt = pt.sort_values(["team", "date", "gid"]).reset_index(drop=True)
        pt["opp_hd_a_prior"] = pt.groupby("team")["t_hd_a"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(8.0)
        pt["opp_xg_a_prior"] = pt.groupby("team")["t_xg_a"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(2.6)
        raw = raw.merge(pt[["gid", "team", "opp_hd_a_prior", "opp_xg_a_prior"]].rename(columns={"team": "opp"}), on=["gid", "opp"], how="left")
    else:
        raw["opp_hd_a_prior"] = 8.0
        raw["opp_xg_a_prior"] = 2.6

    if len(pbp_g) > 0:
        pg = pbp_g.copy()
        pg["date"] = pd.to_datetime(pg["date"])
        pg["gsax_g"] = pg["g_xg"] - pg["g_ga"]
        pg = pg.sort_values(["goalie_id", "date", "gid"]).reset_index(drop=True)
        pg["g_gsax_prior_pbp"] = pg.groupby("goalie_id")["gsax_g"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)
        raw["opp_starter_str"] = raw["opp_starter"].fillna(-1).astype(int).astype(str)
        raw = raw.merge(pg[["gid", "goalie_id", "g_gsax_prior_pbp"]], left_on=["gid", "opp_starter_str"], right_on=["gid", "goalie_id"], how="left")
    else:
        raw["g_gsax_prior_pbp"] = 0.0

    # Clean neutral fills for Track A & Track B team/opp/market features
    raw["ta_nhl_close_p_ml"] = raw["close_p_ml"].fillna(0.5)
    raw["ta_nhl_fav_mag"] = raw["ta_nhl_close_p_ml"] - 0.5
    raw["ta_nhl_close_tot"] = raw["close_tot"].fillna(6.0)
    raw["ta_nhl_pull_secs_prior"] = raw["pull_secs"].fillna(60.0)
    raw["ta_nhl_opp_pull_secs_prior"] = raw["opp_pull_secs"].fillna(60.0)
    raw["ta_nhl_opp_en_ga_prior"] = raw["opp_en_ga"].fillna(0.15)
    raw["ta_nhl_team_en_gf_prior"] = raw["en_gf"].fillna(0.15)

    raw["tb_nhl_opp_ga10"] = raw["opp_team_ga10"].fillna(3.0)
    raw["tb_nhl_opp_sog_a10"] = raw["opp_team_sog_a10"].fillna(30.0)
    raw["tb_nhl_opp_block_rate"] = raw["opp_block_rate"].fillna(0.25)
    raw["tb_nhl_opp_hits"] = raw["opp_hits"].fillna(22.0)
    raw["tb_nhl_opp_fo_pct"] = raw["opp_fo_pct"].fillna(0.50)
    raw["tb_nhl_opp_ppg_against"] = raw["opp_ppg_against"].fillna(0.60)
    raw["tb_nhl_opp_pens_taken_proxy"] = raw["opp_pens_drawn"].fillna(3.2)
    raw["tb_nhl_opp_backup"] = raw["opp_backup"].fillna(raw["gf_opp_backup"]).fillna(0.0)
    raw["tb_nhl_opp_g_q_prior"] = raw["opp_g_q"].fillna(0.0)
    raw["tb_nhl_opp_hd_a_prior"] = raw["opp_hd_a_prior"].fillna(8.0)
    raw["tb_nhl_opp_xg_a_prior"] = raw["opp_xg_a_prior"].fillna(2.6)
    raw["tb_nhl_opp_gsax_pbp_prior"] = raw["g_gsax_prior_pbp"].fillna(0.0)

    # ---- 3. EXPLICIT TRACK A & TRACK B INTERACTIONS ----
    raw["ta_nhl_fav_x_opp_pull_secs"] = np.maximum(0.0, raw["ta_nhl_fav_mag"]) * raw["ta_nhl_opp_pull_secs_prior"]
    raw["ta_nhl_dog_x_own_pull_secs"] = np.maximum(0.0, -raw["ta_nhl_fav_mag"]) * raw["ta_nhl_pull_secs_prior"]
    raw["ta_nhl_top_x_eng_script"] = is_top_deploy * raw["ta_nhl_fav_x_opp_pull_secs"]
    raw["ta_nhl_pp_share_x_opp_pk"] = raw["ta_nhl_pp_share_prior10"] * (raw["tb_nhl_opp_ppg_against"] - 0.60)

    raw["tb_nhl_ix_sog_x_opp_sog_a"] = raw["tb_nhl_p_sog60_prior"] * (raw["tb_nhl_opp_sog_a10"] - 30.0)
    raw["tb_nhl_ix_sog_x_opp_blk"] = raw["tb_nhl_p_sog60_prior"] * (raw["tb_nhl_opp_block_rate"] - 0.25)
    raw["tb_nhl_ix_top_x_opp_ga"] = raw["tb_nhl_ev_toi_share_prior"] * (raw["tb_nhl_opp_ga10"] - 3.0)
    raw["tb_nhl_ix_top_x_home_last_change"] = raw["ta_nhl_home_last_change_top"] * (raw["tb_nhl_opp_ga10"] - 3.0)
    raw["tb_nhl_ix_sog_x_opp_gq"] = raw["tb_nhl_p_sog60_prior"] * (-raw["tb_nhl_opp_g_q_prior"])
    raw["tb_nhl_ix_hd_x_opp_hd_a"] = raw["tb_nhl_p_hd60_prior"] * (raw["tb_nhl_opp_hd_a_prior"] - 8.0)
    raw["tb_nhl_ix_xg_x_opp_gsax"] = raw["tb_nhl_p_xg60_prior"] * (-raw["tb_nhl_opp_gsax_pbp_prior"])

    ta_cols = sorted([c for c in raw.columns if c.startswith("ta_nhl_")])
    tb_cols = sorted([c for c in raw.columns if c.startswith("tb_nhl_")])
    keep = ["gid", "pid", "date", "season_yr", "team", "opp", "pos_D", "n_prior_p", "has_pbp_2026"] + ta_cols + tb_cols
    return raw[keep], ta_cols, tb_cols

def run_causality_mutation_test(nhl_raw, contracts, gflags, pbp_p, pbp_t, pbp_g, out_df, feat_cols):
    max_date = pd.to_datetime(nhl_raw["date"]).max()
    max_gids = set(nhl_raw.loc[pd.to_datetime(nhl_raw["date"]) == max_date, "gid"].astype(str))

    raw_m = nhl_raw.copy()
    raw_m.loc[raw_m["gid"].astype(str).isin(max_gids), ["opportunity", "pp_toi", "shifts", "points", "sog", "pp_points"]] = 999.0
    pbp_pm = pbp_p.copy()
    pbp_pm.loc[pbp_pm["gid"].isin(max_gids), ["pbp_hd", "pbp_xg", "pbp_ozfo"]] = 999.0
    pbp_tm = pbp_t.copy()
    pbp_tm.loc[pbp_tm["gid"].isin(max_gids), ["t_hd_a", "t_xg_a"]] = 999.0
    pbp_gm = pbp_g.copy()
    pbp_gm.loc[pbp_gm["gid"].isin(max_gids), ["g_xg", "g_ga"]] = 999.0

    out_m, _, _ = build_features(raw_m, contracts, gflags, pbp_pm, pbp_tm, pbp_gm)
    a = out_df[out_df["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    b = out_m[out_m["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    max_diff = float(np.nanmax(np.abs(a.values - b.values)))
    assert max_diff < 1e-12, f"NHL CAUSALITY MUTATION FAILED: max_diff={max_diff}"
    return {"max_date": str(max_date.date()), "n_mutated_gids": len(max_gids), "mutation_test_max_diff": max_diff}

def main():
    nhl_raw = pd.read_pickle(f"{BASE}/data/projection_cache/nhl_raw.pkl")
    contracts = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nhl_contracts_features.parquet")
    gflags = pd.read_pickle(f"{BASE}/research/nhl/goalie_features_cache/team_goalie_flags.pkl")
    pbp_p, pbp_t, pbp_g = stream_pbp_2026()

    out_df, ta_cols, tb_cols = build_features(nhl_raw, contracts, gflags, pbp_p, pbp_t, pbp_g)
    leak = run_causality_mutation_test(nhl_raw, contracts, gflags, pbp_p, pbp_t, pbp_g, out_df, ta_cols + tb_cols)

    out_path = os.path.join(OUT_DIR, "nhl_tactical_features.parquet")
    out_df.to_parquet(out_path, index=False)
    null_max = float(out_df[ta_cols + tb_cols].isna().mean().max())
    print(f"NHL tactical features built: shape={out_df.shape}, ta={len(ta_cols)}, tb={len(tb_cols)}, max_null_rate={null_max:.6f}")
    print(f"2026 PBP games streamed: p_rows={len(pbp_p)}, t_rows={len(pbp_t)}, g_rows={len(pbp_g)}")
    print("Mutation test:", leak)
    del nhl_raw, contracts, gflags, pbp_p, pbp_t, pbp_g, out_df
    gc.collect()

if __name__ == "__main__":
    main()
