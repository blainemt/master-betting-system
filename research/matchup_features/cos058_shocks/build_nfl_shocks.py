"""Build CoS-058 NFL Information-Shock & Role-Redistribution features (2023 .. 2025).
Strictly obeys NFL Specialist zero-leakage rules (commit ce64566d0):
  1. pretip_* : Strictly prior-week lagged teammate absence + timestamped depth_charts_2025.csv
                (strictly dt < game_date 00:00 UTC <= kickoff - 5m).
  2. oracle_* : Clearly labeled EX-POST / ORACLE UPPER BOUND:
                - Same-week actual teammate DNP (oracle_vac_tgt, oracle_vac_car, oracle_wr1_out, oracle_rb1_out)
                - Untimestamped weekly injuries_2025.csv Out/Doubtful (oracle_inj_vac_tgt, oracle_inj_vac_car)
                - Note: nflverse game-time wind/temp are also placed in the oracle/ex-post set during evaluation.
Output: research/matchup_features/cos058_shocks/nfl_shocks.parquet
"""
import os
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
RAW = "/workspace/nfl_cos050_051/raw"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

def load_pbp_usage():
    rows = []
    cols = ["game_id", "season", "week", "game_date", "posteam", "pass_attempt", "rush_attempt",
            "receiver_player_id", "rusher_player_id"]
    for yr in (2023, 2024, 2025):
        fp = f"{RAW}/play_by_play_{yr}.csv.gz"
        df = pd.read_csv(fp, usecols=cols, low_memory=False)
        df = df[df["posteam"].notna()].copy()
        rec = df[df["receiver_player_id"].notna() & (df["pass_attempt"] == 1)].groupby(
            ["game_id", "season", "week", "game_date", "posteam", "receiver_player_id"], as_index=False
        ).size().rename(columns={"posteam": "team", "receiver_player_id": "pid", "size": "targets"})
        rsh = df[df["rusher_player_id"].notna() & (df["rush_attempt"] == 1)].groupby(
            ["game_id", "season", "week", "game_date", "posteam", "rusher_player_id"], as_index=False
        ).size().rename(columns={"posteam": "team", "rusher_player_id": "pid", "size": "carries"})
        m = pd.merge(rec, rsh, on=["game_id", "season", "week", "game_date", "team", "pid"], how="outer")
        m["targets"] = m["targets"].fillna(0.0)
        m["carries"] = m["carries"].fillna(0.0)
        rows.append(m)
    return pd.concat(rows, ignore_index=True)

def build_team_redistribution(usage_in: pd.DataFrame):
    u = usage_in.copy()
    u["season"] = u["season"].astype(int)
    u["week"] = u["week"].astype(int)
    tg = u[["game_id", "team", "season", "week", "game_date"]].drop_duplicates(["game_id", "team"]).copy()
    tg = tg.sort_values(["team", "season", "week", "game_id"]).reset_index(drop=True)
    tg["tg_idx"] = tg.groupby(["team", "season"], sort=False).cumcount()
    u = u.merge(tg[["game_id", "team", "tg_idx"]], on=["game_id", "team"], how="left")

    u_by_ts = {k: g for k, g in u.groupby(["team", "season"], sort=False)}
    out_rows, p_prior_rows = [], []

    for (team, season), tdf in tg.groupby(["team", "season"], sort=False):
        tdf = tdf.sort_values("tg_idx")
        udf = u_by_ts.get((team, season))
        if udf is None:
            continue
        by_g = {int(k): g for k, g in udf.groupby("tg_idx", sort=False)}
        pstate = {}
        prev_vac = {"tgt": 0.0, "car": 0.0, "wr1_out": 0.0, "rb1_out": 0.0}

        for row in tdf.itertuples(index=False):
            gi = int(row.tg_idx)
            gid = row.game_id
            wk = int(row.week)

            for pid, st in pstate.items():
                if gi - st["last_g"] <= 5:
                    p_prior_rows.append({
                        "game_id": gid, "team": team, "season": season, "week": wk, "pid": pid,
                        "prior_tgt_m": st["tgt_m"], "prior_car_m": st["car_m"],
                    })

            rec = {
                "game_id": gid, "team": team, "season": season, "week": wk,
                "pretip_vac_tgt_prevg": prev_vac["tgt"],
                "pretip_vac_car_prevg": prev_vac["car"],
                "pretip_wr1_out_prevg": prev_vac["wr1_out"],
                "pretip_rb1_out_prevg": prev_vac["rb1_out"],
            }

            gdf = by_g.get(gi)
            played_pids = set(gdf["pid"].values) if gdf is not None else set()
            roster = [(pid, st) for pid, st in pstate.items() if gi - st["last_g"] <= 5 and (st["tgt_m"] >= 3.0 or st["car_m"] >= 4.0)]
            top_rec = max(roster, key=lambda x: x[1]["tgt_m"])[0] if roster and max(x[1]["tgt_m"] for x in roster) >= 5.0 else None
            top_rsh = max(roster, key=lambda x: x[1]["car_m"])[0] if roster and max(x[1]["car_m"] for x in roster) >= 8.0 else None

            o_tgt, o_car, o_wr1, o_rb1 = 0.0, 0.0, 0.0, 0.0
            for pid, st in roster:
                if pid not in played_pids:
                    o_tgt += st["tgt_m"]
                    o_car += st["car_m"]
                    if pid == top_rec:
                        o_wr1 = 1.0
                    if pid == top_rsh:
                        o_rb1 = 1.0

            rec.update({
                "oracle_vac_tgt": o_tgt,
                "oracle_vac_car": o_car,
                "oracle_wr1_out": o_wr1,
                "oracle_rb1_out": o_rb1,
            })
            out_rows.append(rec)
            prev_vac = {"tgt": o_tgt, "car": o_car, "wr1_out": o_wr1, "rb1_out": o_rb1}

            if gdf is not None:
                for pr in gdf.itertuples(index=False):
                    st = pstate.get(pr.pid)
                    if st is None:
                        st = {"last_g": gi, "tgts": [], "cars": []}
                        pstate[pr.pid] = st
                    st["last_g"] = gi
                    st["tgts"].append(float(pr.targets))
                    st["cars"].append(float(pr.carries))
                    if len(st["tgts"]) > 6:
                        st["tgts"].pop(0); st["cars"].pop(0)
                    st["tgt_m"] = float(np.mean(st["tgts"]))
                    st["car_m"] = float(np.mean(st["cars"]))

    return pd.DataFrame(out_rows), pd.DataFrame(p_prior_rows)

def build_2025_inj_and_timestamped_dc(nfl_df: pd.DataFrame, p_prior_df: pd.DataFrame):
    # 1) Untimestamped weekly injuries_2025.csv -> strictly labeled ORACLE/EX-POST!
    inj = pd.read_csv(f"{RAW}/injuries_2025.csv")
    inj_out = inj[inj["report_status"].isin(["Out", "Doubtful"])][["season", "week", "team", "gsis_id"]].drop_duplicates()
    inj_out = inj_out.rename(columns={"gsis_id": "pid"})
    p25 = p_prior_df[p_prior_df["season"] == 2025].merge(inj_out, on=["season", "week", "pid"], how="inner")
    inj_team = p25.groupby(["game_id", "team_x"], as_index=False).agg(
        oracle_inj_vac_tgt=("prior_tgt_m", "sum"),
        oracle_inj_vac_car=("prior_car_m", "sum"),
    ).rename(columns={"team_x": "team"})

    # 2) Timestamped depth_charts_2025.csv -> strictly dt < game_date 00:00 UTC (<= kickoff - 5m)!
    dc = pd.read_csv(f"{RAW}/depth_charts_2025.csv", usecols=["dt", "gsis_id", "pos_abb", "pos_rank"])
    dc["dt"] = pd.to_datetime(dc["dt"], utc=True, errors="coerce")
    dc = dc.dropna(subset=["dt", "gsis_id", "pos_rank"]).sort_values(["gsis_id", "dt"])
    dc["dc_ts"] = dc["dt"].dt.tz_localize(None)
    dc = dc.rename(columns={"gsis_id": "pid"})
    dc_s = dc[["pid", "dc_ts", "pos_abb", "pos_rank"]].sort_values("dc_ts")

    n25 = nfl_df[nfl_df["nfl_season"] == 2025][["game_id", "pid", "date"]].drop_duplicates().copy()
    n25["gdate"] = pd.to_datetime(n25["date"])
    n25["gdate_prev7"] = n25["gdate"] - pd.Timedelta(days=7)

    # Latest depth chart strictly before game_date 00:00 UTC
    m_now = pd.merge_asof(n25.sort_values("gdate"), dc_s, left_on="gdate", right_on="dc_ts", by="pid", direction="backward", allow_exact_matches=False)
    # Depth chart 7 days earlier (to detect week-over-week promotion to pos_rank == 1)
    m_prev = pd.merge_asof(n25.sort_values("gdate_prev7"), dc_s[["pid", "dc_ts", "pos_rank"]].rename(columns={"pos_rank": "pos_rank_prev7"}),
                           left_on="gdate_prev7", right_on="dc_ts", by="pid", direction="backward", allow_exact_matches=False)
    m_dc = m_now[["game_id", "pid", "pos_abb", "pos_rank"]].merge(
        m_prev[["game_id", "pid", "pos_rank_prev7"]], on=["game_id", "pid"], how="left"
    )
    m_dc["pretip_dc_pos_rank"] = m_dc["pos_rank"].fillna(3.0).clip(upper=5.0)
    m_dc["pretip_dc_is_rb2"] = ((m_dc["pos_abb"] == "RB") & (m_dc["pos_rank"] == 2)).astype(float)
    m_dc["pretip_dc_promo_to_1"] = ((m_dc["pos_rank"] == 1) & (m_dc["pos_rank_prev7"] > 1)).astype(float)
    return inj_team, m_dc[["game_id", "pid", "pretip_dc_pos_rank", "pretip_dc_is_rb2", "pretip_dc_promo_to_1"]]

def main():
    nfl = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nfl_contracts_features.parquet")
    nfl["team"] = np.where(nfl["opponent"] == nfl["home_team"], nfl["away_team"], nfl["home_team"])

    usage = load_pbp_usage()
    tv, p_prior = build_team_redistribution(usage)

    # Causality mutation test on pretip_* columns
    max_wk = int(usage.loc[usage["season"] == 2025, "week"].max())
    u_mut = usage.copy()
    u_mut.loc[(u_mut["season"] == 2025) & (u_mut["week"] == max_wk), ["targets", "carries"]] = 999.0
    tv_mut, _ = build_team_redistribution(u_mut)
    pre_cols_tv = ["pretip_vac_tgt_prevg", "pretip_vac_car_prevg", "pretip_wr1_out_prevg", "pretip_rb1_out_prevg"]
    a = tv[(tv["season"] == 2025) & (tv["week"] == max_wk)].sort_values(["game_id", "team"])[pre_cols_tv].reset_index(drop=True)
    b = tv_mut[(tv_mut["season"] == 2025) & (tv_mut["week"] == max_wk)].sort_values(["game_id", "team"])[pre_cols_tv].reset_index(drop=True)
    mut_diff = float(np.nanmax(np.abs(a.values - b.values)))
    assert mut_diff < 1e-12, f"NFL PRETIP CAUSALITY FAILED: {mut_diff}"

    inj_team, dc_df = build_2025_inj_and_timestamped_dc(nfl, p_prior)

    keys = nfl[["game_id", "pid", "team", "nfl_season", "week", "date"]].drop_duplicates(["game_id", "pid"]).copy()
    out = keys.merge(tv.drop(columns=["season", "week"], errors="ignore"), on=["game_id", "team"], how="left")
    out = out.merge(inj_team, on=["game_id", "team"], how="left")
    out = out.merge(dc_df, on=["game_id", "pid"], how="left")
    for c in [
        "pretip_vac_tgt_prevg", "pretip_vac_car_prevg", "pretip_wr1_out_prevg", "pretip_rb1_out_prevg",
        "pretip_dc_is_rb2", "pretip_dc_promo_to_1",
        "oracle_inj_vac_tgt", "oracle_inj_vac_car",
        "oracle_vac_tgt", "oracle_vac_car", "oracle_wr1_out", "oracle_rb1_out",
    ]:
        out[c] = out[c].fillna(0.0)
    out["pretip_dc_pos_rank"] = out["pretip_dc_pos_rank"].fillna(3.0)

    out_path = os.path.join(OUT_DIR, "nfl_shocks.parquet")
    out.to_parquet(out_path, index=False)
    print(f"NFL shocks v2 built: {out.shape}, causality_mut_diff={mut_diff}")
    s25 = out[out["nfl_season"] == 2025]
    print("2025 dc_is_rb2:", int(s25["pretip_dc_is_rb2"].sum()),
          "| dc_promo_to_1:", int(s25["pretip_dc_promo_to_1"].sum()),
          "| oracle_inj_vac_tgt>0:", int((s25["oracle_inj_vac_tgt"] > 0).sum()),
          "| oracle_rb1_out & dc_rb2:", int(((s25["oracle_rb1_out"] > 0.5) & (s25["pretip_dc_is_rb2"] > 0.5)).sum()))

if __name__ == "__main__":
    main()
