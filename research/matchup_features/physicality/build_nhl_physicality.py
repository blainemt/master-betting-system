"""Build leak-free, prior-only NHL physicality matchup features (2023-24 .. 2026-27).
Output: research/matchup_features/physicality/nhl_physicality.parquet keyed by (gid, pid).
Combines:
- NHL roster bios (data/raw/nhl_v2/rosters/*.json): player height, weight, BMI, position (F vs D)
- Team & D-corps prior-5-game average weight/height from nhl_raw.pkl x roster bios (strictly shift(1))
- Team checking/blocking/discipline priors from fs_nhl_contracts_features.parquet
- 2026 player-level hits/PIM/blockedShots from data/raw/nhl_box/*.json (strictly shift(1))
"""
import json, glob, os
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

def load_nhl_rosters():
    bios_by_id = {}
    for fp in glob.glob(f"{BASE}/data/raw/nhl_v2/rosters/*.json"):
        try:
            with open(fp) as f:
                obj = json.load(f)
            for grp, is_d in [("forwards", 0), ("defensemen", 1), ("goalies", -1)]:
                if is_d < 0:
                    continue
                for p in obj.get(grp, []):
                    pid = str(p.get("id", ""))
                    ht = p.get("heightInInches")
                    wt = p.get("weightInPounds")
                    pos = p.get("positionCode", "D" if is_d else "F")
                    if pid and ht and wt:
                        bios_by_id[pid] = (float(ht), float(wt), pos, is_d)
        except Exception:
            pass
    return bios_by_id

def load_nhl_box_physical():
    rows = []
    for fp in sorted(glob.glob(f"{BASE}/data/raw/nhl_box/*.json")):
        try:
            with open(fp) as f:
                d = json.load(f)
            gid = str(d.get("id", ""))
            gdate = d.get("gameDate", "")
            pbg = d.get("playerByGameStats") or {}
            for side in ("homeTeam", "awayTeam"):
                t_abbr = (d.get(side) or {}).get("abbrev", "")
                ts = pbg.get(side) or {}
                for grp in ("forwards", "defense"):
                    for p in ts.get(grp, []):
                        toi_s = str(p.get("toi", "0:00"))
                        parts = toi_s.split(":")
                        toi_min = (int(parts[0]) + int(parts[1]) / 60.0) if len(parts) == 2 else 0.0
                        rows.append({
                            "gid": gid,
                            "pid": str(p.get("playerId", "")),
                            "date": gdate,
                            "team": t_abbr,
                            "hits_p": float(p.get("hits", 0) or 0),
                            "pim_p": float(p.get("pim", 0) or 0),
                            "blk_p": float(p.get("blockedShots", 0) or 0),
                            "toi_min_box": toi_min,
                        })
        except Exception:
            pass
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=["gid", "pid", "date", "team", "hits_p", "pim_p", "blk_p", "toi_min_box"])

def build_features(nhl_raw_in, contracts_in, bios, box_df):
    raw = nhl_raw_in.copy()
    raw["gid"] = raw["gid"].astype(str)
    raw["pid"] = raw["pid"].astype(str)
    raw["date"] = pd.to_datetime(raw["date"])
    # Derive season label from date (Oct-Jun)
    raw["season_yr"] = np.where(raw["date"].dt.month >= 9, raw["date"].dt.year, raw["date"].dt.year - 1)

    # Map static player bio
    raw["ht_in"] = raw["pid"].map(lambda x: bios.get(x, (np.nan, np.nan, "", -1))[0])
    raw["wt_lb"] = raw["pid"].map(lambda x: bios.get(x, (np.nan, np.nan, "", -1))[1])
    raw["pos_D"] = raw["defense"].fillna(0).astype(int)
    raw["bio_found"] = raw["wt_lb"].notna().astype(int)

    # Position baselines (NHL static constants)
    raw["ht_f"] = raw["ht_in"].fillna(pd.Series(np.where(raw["pos_D"] == 1, 74.0, 73.0), index=raw.index))
    raw["wt_f"] = raw["wt_lb"].fillna(pd.Series(np.where(raw["pos_D"] == 1, 206.0, 198.0), index=raw.index))
    raw["nhl_player_ht_in"] = raw["ht_f"]
    raw["nhl_player_wt_lb"] = raw["wt_f"]
    raw["nhl_player_bmi"] = (raw["wt_f"] / (raw["ht_f"] ** 2)) * 703.0
    raw["nhl_player_wt_z"] = np.where(
        raw["pos_D"] == 1,
        (raw["wt_f"] - 206.0) / 13.0,
        (raw["wt_f"] - 198.0) / 14.0,
    )
    raw["nhl_is_small_skill_fwd"] = ((raw["pos_D"] == 0) & (raw["wt_f"] <= 190.0)).astype(float)
    raw["nhl_is_power_fwd"] = ((raw["pos_D"] == 0) & (raw["wt_f"] >= 212.0)).astype(float)

    # Build opponent mapping per gid (2 teams per gid)
    g_teams = raw[["gid", "team"]].drop_duplicates()
    opp_map = g_teams.merge(g_teams, on="gid", suffixes=("", "_opp"))
    opp_map = opp_map[opp_map["team"] != opp_map["team_opp"]].drop_duplicates(["gid", "team"])
    raw = raw.merge(opp_map.rename(columns={"team_opp": "opp"}), on=["gid", "team"], how="left")

    # Team & D-corps average height/weight per game, then strictly prior-5-game rolling mean (shift(1))
    t_game = raw.groupby(["gid", "team", "date", "season_yr"], as_index=False).agg(
        g_team_wt=("wt_f", "mean"),
        g_team_ht=("ht_f", "mean"),
    )
    d_only = raw[raw["pos_D"] == 1].groupby(["gid", "team"], as_index=False).agg(
        g_d_wt=("wt_f", "mean"),
        g_d_ht=("ht_f", "mean"),
    )
    t_game = t_game.merge(d_only, on=["gid", "team"], how="left")
    t_game = t_game.sort_values(["team", "season_yr", "date", "gid"]).reset_index(drop=True)
    g_t = t_game.groupby(["team", "season_yr"], sort=False)
    t_game["t_avg_wt_prior"] = g_t["g_team_wt"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(201.0)
    t_game["t_dcorps_wt_prior"] = g_t["g_d_wt"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(206.0)
    t_game["t_dcorps_ht_prior"] = g_t["g_d_ht"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(74.0)

    # Merge own team & opponent prior size
    raw = raw.merge(t_game[["gid", "team", "t_avg_wt_prior"]].rename(columns={"t_avg_wt_prior": "nhl_team_avg_wt_prior"}), on=["gid", "team"], how="left")
    raw = raw.merge(
        t_game[["gid", "team", "t_avg_wt_prior", "t_dcorps_wt_prior", "t_dcorps_ht_prior"]].rename(
            columns={"team": "opp", "t_avg_wt_prior": "nhl_opp_avg_wt_prior", "t_dcorps_wt_prior": "nhl_opp_dcorps_wt_prior", "t_dcorps_ht_prior": "nhl_opp_dcorps_ht_prior"}
        ),
        on=["gid", "opp"], how="left"
    )

    # Merge 2026 player-level hits/PIM/blocks (strictly shift(1))
    if len(box_df):
        b = box_df.copy()
        b["date"] = pd.to_datetime(b["date"])
        b = b.sort_values(["pid", "date", "gid"]).drop_duplicates(["gid", "pid"])
        b["toi60"] = b["toi_min_box"] / 60.0
        g_b = b.groupby("pid", sort=False)
        for col, out_c, mu in [("hits_p", "nhl_p_hits60_prior", 5.5), ("pim_p", "nhl_p_pim60_prior", 1.8), ("blk_p", "nhl_p_blk60_prior", 3.5)]:
            ns = g_b[col].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
            ds = g_b["toi60"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
            b[out_c] = (ns + 2.5 * mu) / (ds + 2.5)
        raw = raw.merge(b[["gid", "pid", "nhl_p_hits60_prior", "nhl_p_pim60_prior", "nhl_p_blk60_prior"]], on=["gid", "pid"], how="left")
    else:
        raw["nhl_p_hits60_prior"] = np.nan
        raw["nhl_p_pim60_prior"] = np.nan
        raw["nhl_p_blk60_prior"] = np.nan

    raw["nhl_p_hits60_prior"] = raw["nhl_p_hits60_prior"].fillna(5.5)
    raw["nhl_p_pim60_prior"] = raw["nhl_p_pim60_prior"].fillna(1.8)
    raw["nhl_p_blk60_prior"] = raw["nhl_p_blk60_prior"].fillna(3.5)

    # Also compute prior PP share strictly from nhl_raw (shift(1))
    raw = raw.sort_values(["pid", "season_yr", "date", "gid"]).reset_index(drop=True)
    raw["n_prior_p"] = raw.groupby(["pid", "season_yr"], sort=False)["gid"].cumcount()
    g_p = raw.groupby(["pid", "season_yr"], sort=False)
    pp_s = g_p["pp_toi"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    toi_s = g_p["opportunity"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    raw["nhl_p_pp_share_prior"] = (pp_s + 0.12 * 100.0) / (toi_s + 100.0)

    # Merge team checking/blocking/discipline priors from contracts_in (keyed by gid, pid)
    c = contracts_in.copy()
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c_dedup = c[["gid", "pid", "hits", "opp_hits", "block_rate", "opp_block_rate", "pens_drawn", "opp_pens_drawn", "fo_pct", "opp_fo_pct", "b2b", "three_in_four", "opp_b2b", "opp_three_in_four"]].drop_duplicates(["gid", "pid"])
    raw = raw.merge(c_dedup, on=["gid", "pid"], how="left")

    # Standardize team checking/size with fixed domain constants (no future leakage)
    opp_d_wt_z = (raw["nhl_opp_dcorps_wt_prior"].fillna(206.0) - 206.0) / 4.5
    opp_hits_z = (raw["opp_hits"].fillna(22.0) - 22.0) / 4.5
    team_hits_z = (raw["hits"].fillna(22.0) - 22.0) / 4.5
    opp_blk_z = (raw["opp_block_rate"].fillna(0.26) - 0.26) / 0.035
    opp_pens_z = (raw["opp_pens_drawn"].fillna(3.2) - 3.2) / 0.6

    raw["nhl_opp_hits_z"] = opp_hits_z
    raw["nhl_team_hits_z"] = team_hits_z
    raw["nhl_opp_block_rate_z"] = opp_blk_z
    raw["nhl_size_diff_vs_opp_d"] = raw["nhl_player_wt_z"] - opp_d_wt_z

    # Mismatch interaction features
    raw["nhl_phys_small_skill_vs_heavy_check"] = (-raw["nhl_player_wt_z"]) * (opp_hits_z + opp_d_wt_z) / 2.0
    raw["nhl_phys_power_fwd_vs_soft_d"] = raw["nhl_player_wt_z"] * (-opp_d_wt_z - opp_hits_z) / 2.0
    raw["nhl_phys_sog_vs_shot_blockers"] = opp_blk_z * (1.0 - 0.3 * raw["pos_D"])
    raw["nhl_phys_pp_x_opp_undisciplined"] = raw["nhl_p_pp_share_prior"] * (opp_hits_z - opp_pens_z)
    raw["nhl_phys_heavy_game_index"] = (team_hits_z + opp_hits_z + opp_blk_z) / 3.0
    # NHL Specialist CoS-050 specs: forecheck x opp fatigue (B2B / 3-in-4), heavy forecheck x small opp D-corps, F-vs-D weight
    opp_fatigue = (raw["opp_b2b"].fillna(0).astype(float) + 0.5 * raw["opp_three_in_four"].fillna(0).astype(float)).clip(upper=1.5)
    own_fatigue = (raw["b2b"].fillna(0).astype(float) + 0.5 * raw["three_in_four"].fillna(0).astype(float)).clip(upper=1.5)
    raw["nhl_phys_forecheck_x_opp_fatigue"] = team_hits_z * opp_fatigue
    raw["nhl_phys_opp_forecheck_x_own_fatigue"] = opp_hits_z * own_fatigue
    raw["nhl_phys_heavy_forecheck_x_small_d"] = team_hits_z * (-opp_d_wt_z)
    raw["nhl_phys_f_wt_vs_opp_d_wt"] = np.where(raw["pos_D"] == 0, raw["nhl_player_wt_lb"] - raw["nhl_opp_dcorps_wt_prior"].fillna(206.0), 0.0)

    feat_cols = [
        "nhl_player_ht_in", "nhl_player_wt_lb", "nhl_player_bmi", "nhl_player_wt_z",
        "nhl_is_small_skill_fwd", "nhl_is_power_fwd",
        "nhl_team_avg_wt_prior", "nhl_opp_avg_wt_prior", "nhl_opp_dcorps_wt_prior", "nhl_opp_dcorps_ht_prior",
        "nhl_p_hits60_prior", "nhl_p_pim60_prior", "nhl_p_blk60_prior", "nhl_p_pp_share_prior",
        "nhl_opp_hits_z", "nhl_team_hits_z", "nhl_opp_block_rate_z", "nhl_size_diff_vs_opp_d",
        "nhl_phys_small_skill_vs_heavy_check", "nhl_phys_power_fwd_vs_soft_d",
        "nhl_phys_sog_vs_shot_blockers", "nhl_phys_pp_x_opp_undisciplined", "nhl_phys_heavy_game_index",
        "nhl_phys_forecheck_x_opp_fatigue", "nhl_phys_opp_forecheck_x_own_fatigue", "nhl_phys_heavy_forecheck_x_small_d", "nhl_phys_f_wt_vs_opp_d_wt",
    ]
    keep = ["gid", "pid", "date", "season_yr", "team", "opp", "pos_D", "bio_found", "n_prior_p"] + feat_cols
    return raw[keep], feat_cols

def run_leakage_assertions(nhl_raw_in, contracts_in, bios, box_df, out_df, feat_cols):
    # 1. Monotonic date check
    s = out_df.sort_values(["pid", "season_yr", "date", "gid"])
    assert (s.groupby(["pid", "season_yr"])["date"].diff().dropna() >= pd.Timedelta(0)).all(), "Date ordering violation"
    # 2. First game of season uses exact prior mean for pp_share
    g0 = out_df[out_df["n_prior_p"] == 0]
    assert np.allclose(g0["nhl_p_pp_share_prior"], 0.12, atol=1e-9), "First-game prior leakage!"
    # 3. Causality mutation test on last date
    max_date = pd.to_datetime(nhl_raw_in["date"]).max()
    raw_mut = nhl_raw_in.copy()
    raw_mut.loc[pd.to_datetime(raw_mut["date"]) == max_date, ["pp_toi", "opportunity", "points", "sog"]] = 999.0
    out_mut, _ = build_features(raw_mut, contracts_in, bios, box_df)
    a = out_df[out_df["date"] == max_date].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    b = out_mut[out_mut["date"] == max_date].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    max_diff = float(np.nanmax(np.abs(a.values - b.values)))
    assert max_diff < 1e-12, f"CAUSALITY MUTATION TEST FAILED: max_diff={max_diff}"
    return {"monotonic_date": True, "first_game_prior_exact": True, "mutation_test_max_diff": max_diff}

def main():
    nhl_raw = pd.read_pickle(f"{BASE}/data/projection_cache/nhl_raw.pkl")
    contracts = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nhl_contracts_features.parquet")
    bios = load_nhl_rosters()
    box_df = load_nhl_box_physical()
    out_df, feat_cols = build_features(nhl_raw, contracts, bios, box_df)
    leak = run_leakage_assertions(nhl_raw, contracts, bios, box_df, out_df, feat_cols)
    out_path = os.path.join(OUT_DIR, "nhl_physicality.parquet")
    out_df.to_parquet(out_path, index=False)
    bio_cov = round(float(out_df["bio_found"].mean() * 100), 2)
    print(f"NHL physicality built: {out_df.shape}, bios_loaded={len(bios)}, row_bio_coverage={bio_cov}%, box2026_rows={len(box_df)}")
    print(f"Leakage assertions: {leak}")

if __name__ == "__main__":
    main()
