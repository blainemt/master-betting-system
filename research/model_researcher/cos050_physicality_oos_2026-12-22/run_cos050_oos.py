#!/usr/bin/env python3
"""
CoS-050 Out-of-Sample Evaluation of NBA Physicality Features (MR-64)
- Hypothesis 1: Non-linear LightGBM alt-line tails (KXNBAREB, KXNBAPTS, KXNBABLK)
  comparing B0 (baseline) vs T1 (2-feature: nba_phys_oreb_x_opp_weak_dreb + nba_weight_delta_pos)
  vs T2 (full 26-feature physicality block) across 3 expanding multi-season OOS folds
  (2024-25, 2025-26, 2026-27) + actual Dec 3-22 real Kalshi asks.
- Hypothesis 2: NBA Rim-Protector Absence Shock (nba_opp_blk_rate_prior + nba_p_rim_share_prior
  x strictly pre-tip opp starting C OUT from data/raw/nba_v2/injuries/) with full causality audit.

Strict pregame causality only (shift(1), zero same-game leakage, automated mutation assertions).
Deterministic seed=20261222, clustered bootstrap B=2000 (both game-clustered and date-clustered).
"""

import glob
import json
import math
import os
import re
import sys
import warnings
from collections import defaultdict

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

BASE = "/workspace/master-betting"
OUT_DIR = f"{BASE}/research/model_researcher/cos050_physicality_oos_2026-12-22"
SEED = 20261222
B_BOOT = 2000

sys.path.insert(0, f"{BASE}/research/matchup_features/physicality")
from build_nba_physicality import (  # noqa: E402
    build_features as build_phys_features,
    load_athlete_bios,
    load_espn_zones,
)

# Canonical team abbreviation map (matching player_features.pkl)
TEAM_NORM = {
    "GS": "GS", "GSW": "GS",
    "NY": "NY", "NYK": "NY",
    "NO": "NO", "NOP": "NO",
    "SA": "SA", "SAS": "SA",
    "UTAH": "UTAH", "UTA": "UTAH",
    "WSH": "WSH", "WAS": "WSH",
    "PHX": "PHX", "PHO": "PHX",
    "BKN": "BKN", "BRK": "BKN",
    "CHA": "CHA", "CHO": "CHA",
}


def norm_team(t: str) -> str:
    s = str(t or "").strip().upper()
    return TEAM_NORM.get(s, s)


def norm_name(s: str) -> str:
    s = str(s or "").lower().strip()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def kalshi_fee_ceil(ask: np.ndarray) -> np.ndarray:
    return np.ceil(7.0 * ask * (1.0 - ask) - 1e-12) / 100.0


def kalshi_fee_cont(ask: np.ndarray) -> np.ndarray:
    return 0.07 * ask * (1.0 - ask)


def brier_vec(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return (p - y) ** 2


def ll_vec(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def clustered_boot_ci(
    vals: np.ndarray,
    clusters: np.ndarray,
    weights: np.ndarray | None = None,
    n_boot: int = B_BOOT,
    seed: int = SEED,
) -> dict:
    """Clustered bootstrap mean and 95% CI (percentile)."""
    vals = np.asarray(vals, dtype=np.float64)
    clusters = np.asarray(clusters)
    n = len(vals)
    if n == 0:
        return {"mean": None, "ci_lo": None, "ci_hi": None, "n": 0, "n_clusters": 0}
    if weights is None:
        weights = np.ones(n, dtype=np.float64)
    else:
        weights = np.asarray(weights, dtype=np.float64)

    uniq, inv = np.unique(clusters, return_inverse=True)
    n_c = len(uniq)
    c_sum = np.bincount(inv, weights=vals * weights, minlength=n_c)
    c_w = np.bincount(inv, weights=weights, minlength=n_c)
    point = float(c_sum.sum() / max(c_w.sum(), 1e-12))
    if n_c < 2:
        return {"mean": point, "ci_lo": point, "ci_hi": point, "n": int(n), "n_clusters": int(n_c)}

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_c, size=(n_boot, n_c))
    boot_num = c_sum[idx].sum(axis=1)
    boot_den = np.maximum(c_w[idx].sum(axis=1), 1e-12)
    boots = boot_num / boot_den
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return {
        "mean": round(point, 6),
        "ci_lo": round(float(lo), 6),
        "ci_hi": round(float(hi), 6),
        "n": int(n),
        "n_clusters": int(n_c),
    }


def eval_diff_metrics(
    y: np.ndarray,
    p_base: np.ndarray,
    p_treat: np.ndarray,
    gids: np.ndarray,
    dates: np.ndarray,
    seed_offset: int = 0,
) -> dict:
    b0 = brier_vec(y, p_base)
    bt = brier_vec(y, p_treat)
    l0 = ll_vec(y, p_base)
    lt = ll_vec(y, p_treat)
    db = bt - b0
    dl = lt - l0
    return {
        "n": int(len(y)),
        "n_games": int(len(np.unique(gids))),
        "n_dates": int(len(np.unique(dates))),
        "hit_rate": round(float(np.mean(y)), 5) if len(y) else None,
        "brier_base": round(float(np.mean(b0)), 6) if len(y) else None,
        "brier_treat": round(float(np.mean(bt)), 6) if len(y) else None,
        "ll_base": round(float(np.mean(l0)), 6) if len(y) else None,
        "ll_treat": round(float(np.mean(lt)), 6) if len(y) else None,
        "dBrier_game_ci": clustered_boot_ci(db, gids, seed=SEED + seed_offset + 1),
        "dBrier_date_ci": clustered_boot_ci(db, dates, seed=SEED + seed_offset + 2),
        "dLL_game_ci": clustered_boot_ci(dl, gids, seed=SEED + seed_offset + 3),
        "dLL_date_ci": clustered_boot_ci(dl, dates, seed=SEED + seed_offset + 4),
    }


def parse_made_att(val: str) -> tuple[float, float]:
    s = str(val or "0-0")
    if "-" in s:
        a, b = s.split("-", 1)
        try:
            return float(a), float(b)
        except Exception:
            return 0.0, 0.0
    return 0.0, 0.0


def parse_min(val) -> float:
    if val is None:
        return 0.0
    s = str(val).strip()
    if not s or s in ("--", "DNP", "N/A"):
        return 0.0
    if ":" in s:
        p = s.split(":")
        try:
            return float(p[0]) + float(p[1]) / 60.0
        except Exception:
            return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0


def load_2026_boxscores(bios: dict) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Parse 2026-27 finalized NBA boxscores from data/raw/nba_v2/box/*.json."""
    box_files = sorted(glob.glob(f"{BASE}/data/raw/nba_v2/box/*.json"))
    p_rows = []
    t_rows = []
    game_meta = {}
    name_to_pid = {}

    for fp in box_files:
        try:
            with open(fp) as fh:
                b = json.load(fh)
        except Exception:
            continue
        comp = (b.get("header") or {}).get("competitions", [{}])[0]
        status_name = (comp.get("status") or {}).get("type", {}).get("name", "")
        if status_name != "STATUS_FINAL":
            continue
        gid = str(b.get("id", os.path.basename(fp).replace(".json", "")))
        gdate = str(b.get("date", ""))[:10]
        tip_utc = pd.to_datetime(comp.get("date"), utc=True, errors="coerce")

        # Home/away from header competitors
        home_team = None
        away_team = None
        for c in comp.get("competitors", []):
            ab = norm_team((c.get("team") or {}).get("abbreviation", ""))
            if c.get("homeAway") == "home":
                home_team = ab
            elif c.get("homeAway") == "away":
                away_team = ab

        players_blocks = b.get("players") or []
        if len(players_blocks) != 2:
            continue
        teams_in_game = [norm_team((pb.get("team") or {}).get("abbreviation", "")) for pb in players_blocks]
        if not home_team:
            home_team = teams_in_game[1]
            away_team = teams_in_game[0]

        game_meta[gid] = {
            "date": gdate,
            "tip_utc": tip_utc,
            "home_team": home_team,
            "away_team": away_team,
        }

        team_aggs = {}
        for pb in players_blocks:
            tm = norm_team((pb.get("team") or {}).get("abbreviation", ""))
            opp = teams_in_game[1] if tm == teams_in_game[0] else teams_in_game[0]
            is_home = 1 if tm == home_team else 0
            stats_list = pb.get("statistics") or []
            if not stats_list:
                continue
            st0 = stats_list[0]
            names = st0.get("names") or st0.get("labels") or []
            idx = {n.upper(): i for i, n in enumerate(names)}
            agg = defaultdict(float)

            for ath in st0.get("athletes") or []:
                a = ath.get("athlete") or {}
                pid = str(a.get("id", ""))
                if not pid:
                    continue
                dname = a.get("displayName") or a.get("shortName") or ""
                if dname:
                    name_to_pid[(norm_name(dname), tm)] = pid
                    name_to_pid[(norm_name(dname), "*")] = pid
                pos_ab = (a.get("position") or {}).get("abbreviation", "")
                if not pos_ab and pid in bios:
                    pos_ab = bios[pid][2]
                posg = "G" if pos_ab in ("PG", "SG", "G") else ("C" if pos_ab == "C" else "F")
                ht = bios[pid][0] if pid in bios else np.nan
                wt = bios[pid][1] if pid in bios else np.nan

                dnp = 1 if ath.get("didNotPlay") else 0
                starter = 1 if ath.get("starter") else 0
                vals = ath.get("stats") or []

                def get_f(col):
                    i = idx.get(col)
                    if i is None or i >= len(vals):
                        return 0.0
                    try:
                        return float(vals[i])
                    except Exception:
                        return 0.0

                mins = parse_min(vals[idx["MIN"]]) if "MIN" in idx and idx["MIN"] < len(vals) else 0.0
                if mins <= 0:
                    dnp = 1
                fgm, fga = parse_made_att(vals[idx["FG"]]) if "FG" in idx and idx["FG"] < len(vals) else (0.0, 0.0)
                tpm, tpa = parse_made_att(vals[idx["3PT"]]) if "3PT" in idx and idx["3PT"] < len(vals) else (0.0, 0.0)
                ftm, fta = parse_made_att(vals[idx["FT"]]) if "FT" in idx and idx["FT"] < len(vals) else (0.0, 0.0)
                pts = get_f("PTS")
                reb = get_f("REB")
                ast = get_f("AST")
                tov = get_f("TO")
                stl = get_f("STL")
                blk = get_f("BLK")
                oreb = get_f("OREB")
                dreb = get_f("DREB")
                pf_val = get_f("PF")

                p_rows.append({
                    "gid": gid, "pid": pid, "player_name": dname, "date": gdate,
                    "season": 2026, "team": tm, "opp": opp, "home": is_home,
                    "pos": pos_ab, "posg": posg, "height": ht, "weight": wt,
                    "starter": starter, "dnp": dnp, "min": mins,
                    "pts": pts, "reb": reb, "ast": ast, "tov": tov, "stl": stl,
                    "blk": blk, "oreb": oreb, "dreb": dreb, "pf": pf_val,
                    "fgm": fgm, "fga": fga, "tpm": tpm, "tpa": tpa, "ftm": ftm, "fta": fta,
                })
                agg["pts"] += pts; agg["reb"] += reb; agg["oreb"] += oreb; agg["dreb"] += dreb
                agg["blk"] += blk; agg["pf"] += pf_val; agg["fga"] += fga; agg["tpa"] += tpa; agg["fta"] += fta

            team_aggs[tm] = {"gid": gid, "date": gdate, "season": 2026, "team": tm, "opp": opp, **agg}

        for tm, row in team_aggs.items():
            t_rows.append(row)

    pf26 = pd.DataFrame(p_rows)
    tg26 = pd.DataFrame(t_rows)
    return pf26, tg26, {"game_meta": game_meta, "name_to_pid": name_to_pid}


def build_baseline_features(pf_all: pd.DataFrame, tg_all: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Build strictly prior-only (shift(1)) player & opponent baseline features across all 4 seasons."""
    pf = pf_all.copy()
    pf["date"] = pd.to_datetime(pf["date"])
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf = pf.sort_values(["pid", "season", "date", "gid"]).reset_index(drop=True)

    g = pf.groupby(["pid", "season"], sort=False)
    pf["p_n_prior"] = g.cumcount()
    pf["p_min_r5"] = g["min"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(0.0)
    pf["p_min_r15"] = g["min"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(0.0)
    pf["p_min_szn"] = g["min"].transform(lambda s: s.shift(1).expanding(min_periods=1).mean()).fillna(0.0)
    pf["p_starter_r5"] = g["starter"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(0.0)

    # Rest days (strictly prior game date)
    prev_dt = g["date"].shift(1)
    pf["rest_days"] = (pf["date"] - prev_dt).dt.days.clip(lower=1, upper=10).fillna(3.0)
    pf["b2b"] = (pf["rest_days"] == 1).astype(float)

    for stat in ["pts", "reb", "blk", "oreb", "dreb", "fga", "tpa", "fta", "ast"]:
        pf[f"p_{stat}_r5"] = g[stat].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(0.0)
        pf[f"p_{stat}_r15"] = g[stat].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(0.0)
        pf[f"p_{stat}_szn"] = g[stat].transform(lambda s: s.shift(1).expanding(min_periods=1).mean()).fillna(0.0)

    for stat in ["pts", "reb", "blk"]:
        pf[f"p_{stat}_sd15"] = g[stat].transform(lambda s: s.shift(1).rolling(15, min_periods=2).std()).fillna(1.0)
        pf[f"p_{stat}36_r15"] = 36.0 * pf[f"p_{stat}_r15"] / np.maximum(pf["p_min_r15"], 6.0)

    pos_map = {"G": 0.0, "F": 1.0, "C": 2.0}
    pf["posg_code"] = pf["posg"].map(pos_map).fillna(1.0)

    # Team & opponent prior-only rolling averages (strictly shift(1))
    tg = tg_all.copy()
    tg["date"] = pd.to_datetime(tg["date"])
    tg["gid"] = tg["gid"].astype(str)
    # Opponent allowed stats per game: join opp's stats in same game
    opp_game = tg[["gid", "team", "pts", "reb", "blk", "fga"]].rename(
        columns={"team": "opp_tm", "pts": "pts_allow", "reb": "reb_allow", "blk": "blk_allow", "fga": "fga_allow"}
    )
    tg = tg.merge(opp_game, left_on=["gid", "opp"], right_on=["gid", "opp_tm"], how="left").drop(columns=["opp_tm"])
    tg = tg.sort_values(["team", "season", "date", "gid"]).reset_index(drop=True)
    gt = tg.groupby(["team", "season"], sort=False)

    tg["t_pts_r15"] = gt["pts"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(114.0)
    tg["t_reb_r15"] = gt["reb"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(44.0)
    tg["t_fga_r15"] = gt["fga"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(89.0)
    tg["t_pts_allow_r15"] = gt["pts_allow"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(114.0)
    tg["t_reb_allow_r15"] = gt["reb_allow"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(44.0)
    tg["t_blk_allow_r15"] = gt["blk_allow"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(5.0)
    tg["t_fga_allow_r15"] = gt["fga_allow"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(89.0)

    own_t = tg[["gid", "team", "t_pts_r15", "t_reb_r15", "t_fga_r15"]]
    opp_t = tg[["gid", "team", "t_pts_allow_r15", "t_reb_allow_r15", "t_blk_allow_r15", "t_fga_allow_r15"]].rename(
        columns={
            "team": "opp",
            "t_pts_allow_r15": "opp_pts_allow_r15",
            "t_reb_allow_r15": "opp_reb_allow_r15",
            "t_blk_allow_r15": "opp_blk_allow_r15",
            "t_fga_allow_r15": "opp_fga_allow_r15",
        }
    )
    pf = pf.merge(own_t, on=["gid", "team"], how="left")
    pf = pf.merge(opp_t, on=["gid", "opp"], how="left")

    base_cols = [
        "home", "posg_code", "rest_days", "b2b",
        "p_n_prior", "p_min_r5", "p_min_r15", "p_min_szn", "p_starter_r5",
        "p_pts_r5", "p_pts_r15", "p_pts_szn", "p_pts_sd15", "p_pts36_r15",
        "p_reb_r5", "p_reb_r15", "p_reb_szn", "p_reb_sd15", "p_reb36_r15",
        "p_oreb_r15", "p_dreb_r15",
        "p_blk_r5", "p_blk_r15", "p_blk_szn", "p_blk_sd15", "p_blk36_r15",
        "p_fga_r15", "p_tpa_r15", "p_fta_r15", "p_ast_r15",
        "t_pts_r15", "t_reb_r15", "t_fga_r15",
        "opp_pts_allow_r15", "opp_reb_allow_r15", "opp_blk_allow_r15", "opp_fga_allow_r15",
    ]
    for c in base_cols:
        pf[c] = pf[c].fillna(0.0)
    return pf, base_cols



def build_leak_free_phys_features(pf_in, tg_in, T_zones, P_zones, bios):
    """Wrapper over build_nba_physicality.build_features that fixes the subtle current-game
    pf_act(min>0) existence leak in opp_pos_wt_prior -> nba_weight_delta_pos."""
    phys_df, phys_cols = build_phys_features(pf_in, tg_in, T_zones, P_zones, bios)

    # Recompute opp_pos_wt_prior on full (gid, team, posg) grid so current-game min==0 never changes it
    pf = pf_in.copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"])
    POS_WT = {"G": 200.0, "F": 225.0, "C": 250.0}
    if bios:
        miss_wt = pf["weight"].isna()
        if miss_wt.any():
            pf.loc[miss_wt, "weight"] = pf.loc[miss_wt, "pid"].map(lambda x: bios.get(x, (np.nan, np.nan, ""))[1])
    pf["posg"] = pf["posg"].fillna("F").astype(str).str[0].replace({"": "F"})
    pf.loc[~pf["posg"].isin(["G", "F", "C"]), "posg"] = "F"
    pf["weight_f"] = pf["weight"].fillna(pf["posg"].map(POS_WT))
    pf["min_safe"] = pf["min"].fillna(0).clip(lower=0)
    pf["wt_min"] = pf["weight_f"] * pf["min_safe"]

    # Full team-game x posg grid (independent of current-game min > 0)
    tg_u = tg_in[["gid", "team", "date", "season"]].drop_duplicates().copy()
    tg_u["gid"] = tg_u["gid"].astype(str)
    tg_u["date"] = pd.to_datetime(tg_u["date"])
    grid = pd.concat([tg_u.assign(posg=pg) for pg in ["G", "F", "C"]], ignore_index=True)

    act = pf[pf["min_safe"] > 0].groupby(["gid", "team", "posg"], as_index=False).agg(wt_m=("wt_min", "sum"), m=("min_safe", "sum"))
    act["g_pos_wt"] = act["wt_m"] / act["m"].clip(lower=1)
    grid = grid.merge(act[["gid", "team", "posg", "g_pos_wt"]], on=["gid", "team", "posg"], how="left")
    grid = grid.sort_values(["team", "posg", "season", "date", "gid"]).reset_index(drop=True)
    grid["opp_pos_wt_prior"] = grid.groupby(["team", "posg", "season"], sort=False)["g_pos_wt"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=1).mean()
    )

    m_wt = pf[["gid", "pid", "opp", "posg", "weight_f"]].merge(
        grid[["gid", "team", "posg", "opp_pos_wt_prior"]].rename(columns={"team": "opp"}),
        on=["gid", "opp", "posg"],
        how="left",
    )
    m_wt["opp_pos_wt_prior"] = m_wt["opp_pos_wt_prior"].fillna(m_wt["posg"].map(POS_WT))
    m_wt["nba_weight_delta_pos_clean"] = m_wt["weight_f"] - m_wt["opp_pos_wt_prior"]

    phys_df = phys_df.merge(m_wt[["gid", "pid", "nba_weight_delta_pos_clean"]], on=["gid", "pid"], how="left")
    phys_df["nba_weight_delta_pos"] = phys_df["nba_weight_delta_pos_clean"]
    phys_df = phys_df.drop(columns=["nba_weight_delta_pos_clean"])
    return phys_df, phys_cols


def run_causality_mutation_check(pf_raw, tg_raw, T_zones, P_zones, bios, full_df, base_cols, phys_cols):
    """Mutate all target boxscore stats on the max date of seasons 2025 & 2026; verify zero feature change."""
    res = {}
    for szn in [2025, 2026]:
        sub = pf_raw[pf_raw["season"] == szn]
        max_dt = pd.to_datetime(sub["date"]).max()
        pf_m = pf_raw.copy()
        tg_m = tg_raw.copy()
        m_p = pd.to_datetime(pf_m["date"]) == max_dt
        m_t = pd.to_datetime(tg_m["date"]) == max_dt
        for col in ["min", "pts", "reb", "blk", "oreb", "dreb", "pf", "fga", "fta", "tpa", "ast", "starter"]:
            if col in pf_m.columns:
                pf_m.loc[m_p, col] = 999.0
            if col in tg_m.columns:
                tg_m.loc[m_t, col] = 999.0
        pf_b_m, _ = build_baseline_features(pf_m, tg_m)
        ph_m, _ = build_leak_free_phys_features(pf_m, tg_m, T_zones, P_zones, bios)
        m_df = pf_b_m.merge(ph_m[["gid", "pid"] + phys_cols], on=["gid", "pid"], how="left")

        a = full_df[full_df["date"] == max_dt].sort_values(["gid", "pid"])
        b = m_df[m_df["date"] == max_dt].sort_values(["gid", "pid"])
        b_diff = float(np.nanmax(np.abs(a[base_cols].values - b[base_cols].values)))
        p_diff = float(np.nanmax(np.abs(a[phys_cols].values - b[phys_cols].values)))
        assert b_diff < 1e-12, f"Baseline causality leak on {max_dt}: {b_diff}"
        assert p_diff < 1e-12, f"Physicality causality leak on {max_dt}: {p_diff}"
        res[f"season_{szn}_max_date"] = {
            "date": str(max_dt)[:10],
            "baseline_max_diff": b_diff,
            "physicality_max_diff": p_diff,
        }
    return res


def expand_alt_lines(df: pd.DataFrame, stat: str, thresholds: list[int]) -> pd.DataFrame:
    """Stack (player_game, threshold) rows with z_thresh strictly from prior rolling stats."""
    parts = []
    r15_col = f"p_{stat}_r15"
    sd15_col = f"p_{stat}_sd15"
    for k in thresholds:
        sub = df.copy()
        sub["threshold"] = float(k)
        sub["z_thresh"] = (float(k) - sub[r15_col]) / np.maximum(sub[sd15_col], 0.5)
        sub["ratio_thresh"] = float(k) / np.maximum(sub[r15_col], 0.5)
        sub["y"] = (sub[stat] >= k).astype(int)
        parts.append(sub)
    return pd.concat(parts, ignore_index=True)


def fit_predict_lgb(train_df: pd.DataFrame, test_df: pd.DataFrame, feat_cols: list[str]) -> np.ndarray:
    model = lgb.LGBMClassifier(
        objective="binary",
        n_estimators=250,
        learning_rate=0.04,
        num_leaves=31,
        min_child_samples=60,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_alpha=0.5,
        reg_lambda=2.0,
        random_state=SEED,
        n_jobs=4,
        verbose=-1,
    )
    model.fit(train_df[feat_cols], train_df["y"])
    return model.predict_proba(test_df[feat_cols])[:, 1]


def load_real_kalshi_asks(name_to_pid: dict, pf26_names: dict) -> pd.DataFrame:
    """Load deduped, strictly pre-tip graded Dec 3-22 NBA KXNBAPTS & KXNBAREB legs."""
    res_map = {}
    with open(f"{BASE}/research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = r.get("ticker")
            if t and r.get("result") in ("yes", "no"):
                res_map[t] = r["result"]

    rows = []
    corrupt = 0
    with open(f"{BASE}/research/forward_tracker/log.jsonl") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                corrupt += 1
                continue
            if r.get("sport") != "nba":
                continue
            m = r.get("market")
            if m not in ("player_points", "player_rebounds"):
                continue
            t = r.get("ticker", "")
            if not (t.startswith("KXNBAPTS") or t.startswith("KXNBAREB")):
                continue
            if t not in res_map:
                continue
            ask = r.get("ask")
            if ask is None or not (0.01 <= float(ask) <= 0.99):
                continue
            rows.append({
                "market": m,
                "series": "KXNBAPTS" if m == "player_points" else "KXNBAREB",
                "stat": "pts" if m == "player_points" else "reb",
                "ticker": t,
                "side": r.get("side"),
                "threshold": int(round(float(r.get("threshold")))),
                "player": r.get("player"),
                "team": norm_team(r.get("team")),
                "gid": str(r.get("game_id", "")),
                "tip": r.get("tip"),
                "logged_at": r.get("logged_at"),
                "ask": float(ask),
                "model_p": float(r["model_p"]) if r.get("model_p") is not None else np.nan,
                "cal_p": float(r["cal_p"]) if r.get("cal_p") is not None else np.nan,
                "result": res_map[t],
            })

    ft = pd.DataFrame(rows)
    ft["tip_dt"] = pd.to_datetime(ft["tip"], utc=True, errors="coerce")
    ft["log_dt"] = pd.to_datetime(ft["logged_at"], utc=True, errors="coerce")
    ft = ft[ft["log_dt"] < ft["tip_dt"]].sort_values("log_dt").drop_duplicates(["ticker", "side"], keep="last").copy()
    ft["date_str"] = ft["tip"].str[:10]
    ft["y"] = (((ft["side"] == "yes") & (ft["result"] == "yes")) | ((ft["side"] == "no") & (ft["result"] == "no"))).astype(int)

    # Map (player, team) -> pid
    pids = []
    for _, r in ft.iterrows():
        nn = norm_name(r["player"])
        pid = name_to_pid.get((nn, r["team"])) or name_to_pid.get((nn, "*")) or pf26_names.get(nn)
        pids.append(pid)
    ft["pid"] = pids
    return ft


def eval_kalshi_real_asks(df_k: pd.DataFrame, p_col: str, seed_offset: int = 0) -> dict:
    """Evaluate calibration and post-fee real-ask ROI for a probability column on real Kalshi legs."""
    y = df_k["y"].values.astype(float)
    ask = df_k["ask"].values.astype(float)
    p = np.clip(df_k[p_col].values.astype(float), 1e-6, 1.0 - 1e-6)
    gids = df_k["gid"].values
    dates = df_k["date_str"].values
    fee_c = kalshi_fee_ceil(ask)
    fee_cont = kalshi_fee_cont(ask)
    net_ceil = y - ask - fee_c
    net_cont = y - ask - fee_cont
    edge_ceil = p - ask - fee_c

    out = {
        "n": int(len(df_k)),
        "n_games": int(df_k["gid"].nunique()),
        "n_dates": int(df_k["date_str"].nunique()),
        "brier": round(float(np.mean(brier_vec(y, p))), 6),
        "ll": round(float(np.mean(ll_vec(y, p))), 6),
        "ask_brier": round(float(np.mean(brier_vec(y, ask))), 6),
        "ask_ll": round(float(np.mean(ll_vec(y, ask))), 6),
        "dBrier_vs_ask_game_ci": clustered_boot_ci(brier_vec(y, p) - brier_vec(y, ask), gids, seed=SEED + seed_offset + 10),
        "dBrier_vs_ask_date_ci": clustered_boot_ci(brier_vec(y, p) - brier_vec(y, ask), dates, seed=SEED + seed_offset + 11),
    }

    for tag, thresh in [("edge_gt_0", 0.0), ("edge_ge_02", 0.02)]:
        m = edge_ceil > thresh
        if m.sum() == 0:
            out[tag] = {"n": 0}
        else:
            out[tag] = {
                "n": int(m.sum()),
                "n_games": int(len(np.unique(gids[m]))),
                "n_dates": int(len(np.unique(dates[m]))),
                "hit_rate": round(float(y[m].mean()), 5),
                "mean_ask": round(float(ask[m].mean()), 5),
                "mean_p": round(float(p[m].mean()), 5),
                "roi_ceil_game_ci": clustered_boot_ci(net_ceil[m], gids[m], weights=ask[m], seed=SEED + seed_offset + 20),
                "roi_ceil_date_ci": clustered_boot_ci(net_ceil[m], dates[m], weights=ask[m], seed=SEED + seed_offset + 21),
                "roi_cont_game_ci": clustered_boot_ci(net_cont[m], gids[m], weights=ask[m], seed=SEED + seed_offset + 22),
            }

    # Calibration by ask band
    bands = [
        ("<0.70", 0.0, 0.70),
        ("0.70-0.80", 0.70, 0.80),
        ("0.80-0.85", 0.80, 0.85),
        ("0.85-0.90", 0.85, 0.90),
        ("0.90-0.95", 0.90, 0.95),
        ("0.95+", 0.95, 1.01),
    ]
    cal_bands = []
    for label, lo, hi in bands:
        m = (ask >= lo) & (ask < hi)
        if m.sum() == 0:
            continue
        cal_bands.append({
            "band": label,
            "n": int(m.sum()),
            "mean_ask": round(float(ask[m].mean()), 4),
            "mean_p": round(float(p[m].mean()), 4),
            "hit_rate": round(float(y[m].mean()), 4),
            "brier": round(float(np.mean(brier_vec(y[m], p[m]))), 5),
            "ask_brier": round(float(np.mean(brier_vec(y[m], ask[m]))), 5),
        })
    out["cal_by_ask_band"] = cal_bands
    return out


def audit_and_build_rim_shock(pf26: pd.DataFrame, game_meta: dict) -> tuple[dict, pd.DataFrame]:
    """
    Causality audit of data/raw/nba_v2/injuries/ + strictly pre-tip opponent starting C OUT.
    Zero same-game leakage:
      1. Team's prior starting C is determined strictly from prior 10 games (shift(1)).
      2. OUT status is taken ONLY from latest injury snapshot with snapshot_utc < game_tip_utc.
    """
    inj_files = sorted(glob.glob(f"{BASE}/data/raw/nba_v2/injuries/*.json"))
    valid_snaps = []
    corrupt_files = []
    for fp in inj_files:
        bn = os.path.basename(fp)
        try:
            with open(fp) as fh:
                d = json.load(fh)
            ts = pd.to_datetime(d.get("timestamp"), utc=True, errors="coerce")
            if pd.isna(ts):
                corrupt_files.append((bn, "missing_timestamp"))
                continue
            # Build set of (norm_name, team) and athlete_ids marked OUT
            out_names = set()
            for tm_blk in d.get("injuries") or []:
                for item in tm_blk.get("injuries") or []:
                    st = str(item.get("status", "")).strip().lower()
                    tp = str((item.get("type") or {}).get("name", "")).upper()
                    if st == "out" or "OUT" in tp:
                        ath = item.get("athlete") or {}
                        dn = ath.get("displayName") or f"{ath.get('firstName','')} {ath.get('lastName','')}".strip()
                        if dn:
                            out_names.add(norm_name(dn))
            valid_snaps.append((ts, bn, out_names))
        except Exception as e:
            corrupt_files.append((bn, str(e)[:120]))

    valid_snaps.sort(key=lambda x: x[0])

    # Cross-check forward_logger injuries.jsonl
    fl_files = sorted(glob.glob(f"{BASE}/research/nba_specialist/forward_logger/logs/*/injuries.jsonl"))
    fl_pre_rows = 0
    fl_post_rows = 0
    for fp in fl_files:
        with open(fp) as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("post_tip_capture"):
                    fl_post_rows += 1
                else:
                    fl_pre_rows += 1

    # Identify each team's strictly prior starting Center before each game in 2026-27
    # Sort team games chronologically
    p26 = pf26.copy()
    p26["date_dt"] = pd.to_datetime(p26["date"])
    team_games = p26[["gid", "team", "date", "date_dt"]].drop_duplicates().sort_values(["team", "date_dt", "gid"])

    prior_c_by_team_gid = {}
    for tm, tg_df in team_games.groupby("team"):
        sub_p = p26[p26["team"] == tm]
        gids_ordered = tg_df["gid"].tolist()
        for idx_g, gid in enumerate(gids_ordered):
            if idx_g == 0:
                prior_c_by_team_gid[(tm, gid)] = None
                continue
            prev_gids = set(gids_ordered[max(0, idx_g - 10):idx_g])
            hist = sub_p[sub_p["gid"].isin(prev_gids)]
            # Prefer listed Centers (posg == 'C') who started; fallback to heaviest starter with posg in ('C','F')
            c_hist = hist[hist["posg"] == "C"]
            if len(c_hist) > 0 and c_hist["starter"].sum() > 0:
                agg = c_hist.groupby(["pid", "player_name"], as_index=False).agg(
                    starts=("starter", "sum"), mins=("min", "sum")
                ).sort_values(["starts", "mins"], ascending=False)
                top = agg.iloc[0]
                prior_c_by_team_gid[(tm, gid)] = (str(top["pid"]), str(top["player_name"]), int(top["starts"]), float(top["mins"]))
            else:
                fc_hist = hist[(hist["posg"].isin(["C", "F"])) & (hist["starter"] == 1)]
                if len(fc_hist) > 0:
                    agg = fc_hist.groupby(["pid", "player_name"], as_index=False).agg(
                        starts=("starter", "sum"), mins=("min", "sum"), wt=("weight", "max")
                    ).sort_values(["wt", "starts", "mins"], ascending=False)
                    top = agg.iloc[0]
                    prior_c_by_team_gid[(tm, gid)] = (str(top["pid"]), str(top["player_name"]), int(top["starts"]), float(top["mins"]))
                else:
                    prior_c_by_team_gid[(tm, gid)] = None

    # Match each game (Nov 25 .. Dec 22) to strictly pre-tip injury snapshot
    shock_rows = []
    lead_mins = []
    n_nov25_games = 0
    n_with_snap = 0
    n_c_out_team_games = 0
    actual_dnp_when_listed_out = []

    # Actual DNP lookup for verification ONLY (never used as feature!)
    act_min_map = {(str(r.gid), str(r.pid)): float(r.min) for r in p26[["gid", "pid", "min"]].itertuples(index=False)}

    for gid, meta in sorted(game_meta.items(), key=lambda x: (x[1]["date"], x[0])):
        if meta["date"] < "2026-11-25":
            continue
        n_nov25_games += 1
        tip = meta["tip_utc"]
        if pd.isna(tip):
            continue
        cands = [s for s in valid_snaps if s[0] < tip and (tip - s[0]).total_seconds() <= 36 * 3600]
        if not cands:
            continue
        n_with_snap += 1
        best_ts, best_fn, out_names = cands[-1]
        lead_m = (tip - best_ts).total_seconds() / 60.0
        lead_mins.append(lead_m)

        for tm in [meta["home_team"], meta["away_team"]]:
            pc = prior_c_by_team_gid.get((tm, gid))
            c_out = 0
            c_pid, c_name = None, None
            if pc is not None:
                c_pid, c_name, _, _ = pc
                if norm_name(c_name) in out_names:
                    c_out = 1
                    n_c_out_team_games += 1
                    act_m = act_min_map.get((gid, c_pid), 0.0)
                    actual_dnp_when_listed_out.append(1 if act_m <= 0 else 0)
            shock_rows.append({
                "gid": gid,
                "opp": tm,
                "opp_start_c_out": c_out,
                "opp_start_c_name": c_name or "",
                "inj_snap_file": best_fn,
                "inj_lead_min": round(lead_m, 1),
            })

    audit = {
        "total_json_files": len(inj_files),
        "valid_snapshots": len(valid_snaps),
        "corrupt_files": corrupt_files,
        "snapshot_range_utc": [str(valid_snaps[0][0]), str(valid_snaps[-1][0])] if valid_snaps else [],
        "historical_2023_2025_pretip_injuries_available": False,
        "forward_logger_injury_files": len(fl_files),
        "forward_logger_pre_tip_rows": fl_pre_rows,
        "forward_logger_post_tip_rows": fl_post_rows,
        "nov25_dec22_box_games": n_nov25_games,
        "nov25_dec22_games_with_strict_pretip_snap": n_with_snap,
        "lead_time_min_quantiles_p0_p25_p50_p75_p100": (
            [round(float(x), 1) for x in np.quantile(lead_mins, [0, 0.25, 0.5, 0.75, 1.0])] if lead_mins else []
        ),
        "team_games_evaluated": len(shock_rows),
        "opp_start_c_out_team_games": n_c_out_team_games,
        "opp_start_c_out_rate": round(n_c_out_team_games / max(len(shock_rows), 1), 4),
        "sanity_check_actual_dnp_rate_when_listed_out": (
            round(float(np.mean(actual_dnp_when_listed_out)), 4) if actual_dnp_when_listed_out else None
        ),
    }
    return audit, pd.DataFrame(shock_rows)


def main():
    print("1. Loading 2023-2025 player_features.pkl / team_games.pkl and 2026-27 boxscores...")
    bios = load_athlete_bios()
    T_zones, P_zones = load_espn_zones()

    pf_hist = pd.read_pickle(f"{BASE}/data/nba_factors/player_features.pkl")
    tg_hist = pd.read_pickle(f"{BASE}/data/nba_factors/team_games.pkl")
    pf_hist = pf_hist[pf_hist["season"].isin([2023, 2024, 2025])].copy()
    tg_hist = tg_hist[tg_hist["season"].isin([2023, 2024, 2025])].copy()

    raw_p_cols = [
        "gid", "pid", "date", "season", "team", "opp", "home", "pos", "posg",
        "height", "weight", "starter", "dnp", "min", "pts", "reb", "ast",
        "tov", "stl", "blk", "oreb", "dreb", "pf", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
    ]
    pf_hist = pf_hist[raw_p_cols].copy()
    pf_hist["team"] = pf_hist["team"].map(norm_team)
    pf_hist["opp"] = pf_hist["opp"].map(norm_team)
    pf_hist["player_name"] = ""

    if "reb" not in tg_hist.columns:
        tg_hist["reb"] = tg_hist["oreb"].fillna(0) + tg_hist["dreb"].fillna(0)
    raw_t_cols = ["gid", "date", "season", "team", "opp", "pts", "reb", "oreb", "dreb", "blk", "pf", "fga", "tpa", "fta"]
    tg_hist = tg_hist[raw_t_cols].copy()
    tg_hist["team"] = tg_hist["team"].map(norm_team)
    tg_hist["opp"] = tg_hist["opp"].map(norm_team)

    pf26, tg26, meta26 = load_2026_boxscores(bios)
    print(f"   Historical 2023-25: pf={pf_hist.shape}, tg={tg_hist.shape}")
    print(f"   Live 2026-27 box:   pf26={pf26.shape}, tg26={tg26.shape}, games={len(meta26['game_meta'])}")

    pf_raw = pd.concat([pf_hist, pf26[pf_hist.columns]], ignore_index=True)
    tg_raw = pd.concat([tg_hist, tg26[tg_hist.columns]], ignore_index=True)
    pf_raw["gid"] = pf_raw["gid"].astype(str)
    pf_raw["pid"] = pf_raw["pid"].astype(str)
    tg_raw["gid"] = tg_raw["gid"].astype(str)

    print("2. Building strictly prior-only baseline + physicality features across all 4 seasons...")
    pf_base, base_cols = build_baseline_features(pf_raw, tg_raw)
    phys_df, phys_cols = build_leak_free_phys_features(pf_raw, tg_raw, T_zones, P_zones, bios)
    full_df = pf_base.merge(phys_df[["gid", "pid"] + phys_cols], on=["gid", "pid"], how="left")
    full_df["date_str"] = pd.to_datetime(full_df["date"]).dt.strftime("%Y-%m-%d")

    print("3. Running automated causality mutation checks on 2025-26 and 2026-27 max dates...")
    causality_check = run_causality_mutation_check(pf_raw, tg_raw, T_zones, P_zones, bios, full_df, base_cols, phys_cols)
    print("   Causality check PASSED:", causality_check)

    # Strictly prior-only rotation eligibility filter for walk-forward evaluation (NO same-game min > 0!)
    wf_df = full_df[(full_df["p_n_prior"] >= 3) & (full_df["p_min_r5"] >= 12.0)].copy()

    # Load Dec 3-22 real Kalshi asks
    pf26_names = {norm_name(r.player_name): str(r.pid) for r in pf26[["pid", "player_name"]].drop_duplicates().itertuples(index=False)}
    ft_kalshi = load_real_kalshi_asks(meta26["name_to_pid"], pf26_names)
    print(f"4. Loaded real Kalshi asks (Dec 3-22, pre-tip deduped, graded): n={len(ft_kalshi)}")

    # =========================================================================
    # HYPOTHESIS 1: Non-linear GBDT alt-line tails (KXNBAREB, KXNBAPTS, KXNBABLK)
    # =========================================================================
    print("5. Running Hypothesis 1 (3-fold expanding multi-season walk-forward + Dec 3-22 real asks)...")
    t1_feats = ["nba_phys_oreb_x_opp_weak_dreb", "nba_weight_delta_pos"]
    t2_feats = phys_cols

    markets_cfg = {
        "KXNBAREB": {"stat": "reb", "thresholds": [4, 6, 8, 10, 12, 14]},
        "KXNBAPTS": {"stat": "pts", "thresholds": [10, 15, 20, 25, 30, 35]},
        "KXNBABLK": {"stat": "blk", "thresholds": [1, 2, 3, 4]},
    }
    folds_cfg = [
        {"fold": 1, "name": "2024-25", "train_seasons": [2023], "eval_season": 2024},
        {"fold": 2, "name": "2025-26", "train_seasons": [2023, 2024], "eval_season": 2025},
        {"fold": 3, "name": "2026-27", "train_seasons": [2023, 2024, 2025], "eval_season": 2026},
    ]

    h1_results = {}
    fold3_preds_by_stat = {}

    for m_idx, (series, cfg) in enumerate(markets_cfg.items()):
        stat = cfg["stat"]
        thresholds = cfg["thresholds"]
        print(f"   --- {series} (stat={stat}, thresholds={thresholds}) ---")

        feat_b0 = base_cols + ["threshold", "z_thresh", "ratio_thresh"]
        feat_t1 = feat_b0 + t1_feats
        feat_t2 = feat_b0 + t2_feats

        fold_dfs = []
        fold_summaries = []

        for fcfg in folds_cfg:
            tr_raw = wf_df[wf_df["season"].isin(fcfg["train_seasons"])]
            ev_raw = wf_df[wf_df["season"] == fcfg["eval_season"]]
            tr_exp = expand_alt_lines(tr_raw, stat, thresholds)
            ev_exp = expand_alt_lines(ev_raw, stat, thresholds)

            p_b0 = fit_predict_lgb(tr_exp, ev_exp, feat_b0)
            p_t1 = fit_predict_lgb(tr_exp, ev_exp, feat_t1)
            p_t2 = fit_predict_lgb(tr_exp, ev_exp, feat_t2)

            ev_out = ev_exp[["gid", "pid", "date_str", "season", "opp", "threshold", "y",
                             "nba_opp_blk_rate_prior", "nba_p_rim_share_prior"]].copy()
            ev_out["p_b0"] = p_b0
            ev_out["p_t1"] = p_t1
            ev_out["p_t2"] = p_t2
            fold_dfs.append(ev_out)

            # Tail mask: p_b0 <= 0.25 or p_b0 >= 0.75 (alt-line tail zone)
            tail_m = (p_b0 <= 0.25) | (p_b0 >= 0.75)
            f_sum = {
                "fold": fcfg["fold"],
                "eval_season": fcfg["name"],
                "all_T1_vs_B0": eval_diff_metrics(ev_out["y"].values, p_b0, p_t1, ev_out["gid"].values, ev_out["date_str"].values, seed_offset=m_idx * 100 + fcfg["fold"] * 10),
                "all_T2_vs_B0": eval_diff_metrics(ev_out["y"].values, p_b0, p_t2, ev_out["gid"].values, ev_out["date_str"].values, seed_offset=m_idx * 100 + fcfg["fold"] * 10 + 5),
                "tails_T1_vs_B0": eval_diff_metrics(ev_out["y"].values[tail_m], p_b0[tail_m], p_t1[tail_m], ev_out["gid"].values[tail_m], ev_out["date_str"].values[tail_m], seed_offset=m_idx * 100 + fcfg["fold"] * 10 + 50),
                "tails_T2_vs_B0": eval_diff_metrics(ev_out["y"].values[tail_m], p_b0[tail_m], p_t2[tail_m], ev_out["gid"].values[tail_m], ev_out["date_str"].values[tail_m], seed_offset=m_idx * 100 + fcfg["fold"] * 10 + 55),
            }
            fold_summaries.append(f_sum)

            # For Fold 3 (2026-27), also predict on ALL 2026-27 rows (even p_min_r5 < 12) for Kalshi real-ask join
            if fcfg["eval_season"] == 2026:
                full26 = full_df[full_df["season"] == 2026].copy()
                # Use full Kalshi threshold range if REB/PTS
                k_thresh = sorted(set(thresholds) | set(ft_kalshi[ft_kalshi["series"] == series]["threshold"].unique().tolist())) if series in ("KXNBAREB", "KXNBAPTS") else thresholds
                ev26_all = expand_alt_lines(full26, stat, k_thresh)
                ev26_all["p_b0"] = fit_predict_lgb(tr_exp, ev26_all, feat_b0)
                ev26_all["p_t1"] = fit_predict_lgb(tr_exp, ev26_all, feat_t1)
                ev26_all["p_t2"] = fit_predict_lgb(tr_exp, ev26_all, feat_t2)
                fold3_preds_by_stat[series] = ev26_all[[
                    "gid", "pid", "date_str", "opp", "threshold", "y", "p_b0", "p_t1", "p_t2",
                    "nba_opp_blk_rate_prior", "nba_p_rim_share_prior", "p_n_prior", "p_min_r5"
                ]].copy()

        pooled = pd.concat(fold_dfs, ignore_index=True)
        tail_pool = (pooled["p_b0"] <= 0.25) | (pooled["p_b0"] >= 0.75)
        res_m = {
            "pooled_all_T1_vs_B0": eval_diff_metrics(pooled["y"].values, pooled["p_b0"].values, pooled["p_t1"].values, pooled["gid"].values, pooled["date_str"].values, seed_offset=m_idx * 1000 + 1),
            "pooled_all_T2_vs_B0": eval_diff_metrics(pooled["y"].values, pooled["p_b0"].values, pooled["p_t2"].values, pooled["gid"].values, pooled["date_str"].values, seed_offset=m_idx * 1000 + 2),
            "pooled_tails_T1_vs_B0": eval_diff_metrics(pooled["y"].values[tail_pool], pooled["p_b0"].values[tail_pool], pooled["p_t1"].values[tail_pool], pooled["gid"].values[tail_pool], pooled["date_str"].values[tail_pool], seed_offset=m_idx * 1000 + 3),
            "pooled_tails_T2_vs_B0": eval_diff_metrics(pooled["y"].values[tail_pool], pooled["p_b0"].values[tail_pool], pooled["p_t2"].values[tail_pool], pooled["gid"].values[tail_pool], pooled["date_str"].values[tail_pool], seed_offset=m_idx * 1000 + 4),
            "folds": fold_summaries,
        }

        # Real Kalshi Ask check (Dec 3-22)
        if series in ("KXNBAREB", "KXNBAPTS"):
            fk = ft_kalshi[ft_kalshi["series"] == series].copy()
            pr = fold3_preds_by_stat[series][["gid", "pid", "threshold", "p_b0", "p_t1", "p_t2", "opp", "nba_opp_blk_rate_prior", "nba_p_rim_share_prior"]]
            joined = fk.merge(pr, on=["gid", "pid", "threshold"], how="inner")
            # Orient probabilities to side (yes -> p, no -> 1 - p)
            for col in ["p_b0", "p_t1", "p_t2"]:
                joined[f"s_{col}"] = np.where(joined["side"] == "yes", joined[col], 1.0 - joined[col])
            res_m["kalshi_real_asks"] = {
                "raw_ft_legs": int(len(fk)),
                "joined_legs": int(len(joined)),
                "join_rate": round(len(joined) / max(len(fk), 1), 4),
                "T1_vs_B0": eval_diff_metrics(joined["y"].values, joined["s_p_b0"].values, joined["s_p_t1"].values, joined["gid"].values, joined["date_str"].values, seed_offset=m_idx * 1000 + 200),
                "T2_vs_B0": eval_diff_metrics(joined["y"].values, joined["s_p_b0"].values, joined["s_p_t2"].values, joined["gid"].values, joined["date_str"].values, seed_offset=m_idx * 1000 + 210),
                "B0_vs_ask": eval_kalshi_real_asks(joined, "s_p_b0", seed_offset=m_idx * 1000 + 300),
                "T1_vs_ask": eval_kalshi_real_asks(joined, "s_p_t1", seed_offset=m_idx * 1000 + 350),
                "T2_vs_ask": eval_kalshi_real_asks(joined, "s_p_t2", seed_offset=m_idx * 1000 + 400),
                "served_cal_p_vs_ask": eval_kalshi_real_asks(joined.dropna(subset=["cal_p"]), "cal_p", seed_offset=m_idx * 1000 + 450),
            }
            # Keep joined for H2 check
            fold3_preds_by_stat[f"{series}_kalshi"] = joined
        else:
            res_m["kalshi_real_asks"] = {
                "available": False,
                "note": "0 KXNBABLK rows in research/forward_tracker/log.jsonl (3 rows in data/real_kalshi_combos.jsonl); evaluated on historical 3-fold multi-season walk-forward alt-line tails (1+, 2+, 3+, 4+).",
            }

        h1_results[series] = res_m

    # =========================================================================
    # HYPOTHESIS 2: NBA Rim-Protector Absence Shock (strictly pre-tip Nov 25..Dec 22)
    # =========================================================================
    print("6. Running Hypothesis 2 (Injury causality audit + strictly pre-tip Rim-Protector Absence Shock)...")
    inj_audit, shock_df = audit_and_build_rim_shock(pf26, meta26["game_meta"])
    print("   Injury audit:", json.dumps(inj_audit))

    h2_results = {"causality_audit": inj_audit, "markets": {}}

    for m_idx, series in enumerate(["KXNBAPTS", "KXNBAREB"]):
        ev26 = fold3_preds_by_stat[series].copy()
        # Filter strictly to prior-only rotation players & Nov 25..Dec 22 games with valid pre-tip injury snapshot
        ev26 = ev26[(ev26["p_n_prior"] >= 3) & (ev26["p_min_r5"] >= 12.0)].merge(shock_df, on=["gid", "opp"], how="inner")
        ev26["resid_b0"] = ev26["y"] - ev26["p_b0"]
        ev26["blk_z"] = (ev26["nba_opp_blk_rate_prior"] - 0.095) / 0.018
        ev26["rim_z"] = (ev26["nba_p_rim_share_prior"] - 0.33) / 0.15
        ev26["rim_shock_int"] = ev26["opp_start_c_out"] * ev26["nba_opp_blk_rate_prior"] * ev26["nba_p_rim_share_prior"]
        ev26["rim_shock_blk_z"] = ev26["opp_start_c_out"] * ev26["blk_z"]
        ev26["rim_shock_rim_z"] = ev26["opp_start_c_out"] * ev26["rim_z"]

        # Direct zero-fit OOS residual check (all alt-lines and tails)
        c_out_m = ev26["opp_start_c_out"] == 1
        c_in_m = ev26["opp_start_c_out"] == 0
        # High rim-share player facing high-block opponent when starting C is OUT
        high_rim_m = c_out_m & (ev26["nba_p_rim_share_prior"] >= ev26["nba_p_rim_share_prior"].median()) & (ev26["nba_opp_blk_rate_prior"] >= ev26["nba_opp_blk_rate_prior"].median())

        # Expanding-date walk-forward residual logistic regression (strictly prior dates -> next date)
        ev26 = ev26.sort_values(["date_str", "gid"]).reset_index(drop=True)
        uniq_dates = sorted(ev26["date_str"].unique().tolist())
        wf_rows = []
        shock_feats = ["opp_start_c_out", "rim_shock_int", "rim_shock_blk_z", "rim_shock_rim_z"]
        for d_i in range(5, len(uniq_dates)):
            cur_d = uniq_dates[d_i]
            tr = ev26[ev26["date_str"] < cur_d]
            te = ev26[ev26["date_str"] == cur_d].copy()
            if tr["opp_start_c_out"].sum() < 10 or len(te) == 0:
                continue
            logit_b0_tr = np.log(np.clip(tr["p_b0"].values, 1e-5, 1 - 1e-5) / (1 - np.clip(tr["p_b0"].values, 1e-5, 1 - 1e-5)))
            logit_b0_te = np.log(np.clip(te["p_b0"].values, 1e-5, 1 - 1e-5) / (1 - np.clip(te["p_b0"].values, 1e-5, 1 - 1e-5)))
            X_tr = np.column_stack([logit_b0_tr, tr[shock_feats].values])
            X_te = np.column_stack([logit_b0_te, te[shock_feats].values])
            lr = LogisticRegression(C=0.5, max_iter=500, random_state=SEED)
            lr.fit(X_tr, tr["y"].values)
            te["p_h2"] = lr.predict_proba(X_te)[:, 1]
            # Control: logistic recalibration of logit_b0 alone (so we isolate shock lift from base recalibration!)
            lr0 = LogisticRegression(C=10.0, max_iter=500, random_state=SEED)
            lr0.fit(logit_b0_tr.reshape(-1, 1), tr["y"].values)
            te["p_b0_recal"] = lr0.predict_proba(logit_b0_te.reshape(-1, 1))[:, 1]
            wf_rows.append(te)

        wf_h2 = pd.concat(wf_rows, ignore_index=True) if wf_rows else pd.DataFrame()
        wf_eval = {}
        if len(wf_h2):
            tail_m = (wf_h2["p_b0"] <= 0.25) | (wf_h2["p_b0"] >= 0.75)
            wf_eval = {
                "all_H2_vs_B0recal": eval_diff_metrics(wf_h2["y"].values, wf_h2["p_b0_recal"].values, wf_h2["p_h2"].values, wf_h2["gid"].values, wf_h2["date_str"].values, seed_offset=5000 + m_idx * 100),
                "tails_H2_vs_B0recal": eval_diff_metrics(wf_h2["y"].values[tail_m], wf_h2["p_b0_recal"].values[tail_m], wf_h2["p_h2"].values[tail_m], wf_h2["gid"].values[tail_m], wf_h2["date_str"].values[tail_m], seed_offset=5000 + m_idx * 100 + 20),
                "c_out_only_H2_vs_B0recal": eval_diff_metrics(
                    wf_h2.loc[wf_h2["opp_start_c_out"] == 1, "y"].values,
                    wf_h2.loc[wf_h2["opp_start_c_out"] == 1, "p_b0_recal"].values,
                    wf_h2.loc[wf_h2["opp_start_c_out"] == 1, "p_h2"].values,
                    wf_h2.loc[wf_h2["opp_start_c_out"] == 1, "gid"].values,
                    wf_h2.loc[wf_h2["opp_start_c_out"] == 1, "date_str"].values,
                    seed_offset=5000 + m_idx * 100 + 40,
                ),
            }

        # Real Kalshi asks stratified by opp_start_c_out (Dec 3-22)
        fk_j = fold3_preds_by_stat[f"{series}_kalshi"].merge(shock_df, on=["gid", "opp"], how="inner")
        fk_yes = fk_j[fk_j["side"] == "yes"]
        fk_no = fk_j[fk_j["side"] == "no"]
        kalshi_strat = {}
        for side_lbl, sub_fk in [("yes_legs", fk_yes), ("no_legs", fk_no)]:
            m1 = sub_fk["opp_start_c_out"] == 1
            m0 = sub_fk["opp_start_c_out"] == 0
            net = sub_fk["y"].values - sub_fk["ask"].values - kalshi_fee_ceil(sub_fk["ask"].values)
            kalshi_strat[side_lbl] = {
                "c_out": {
                    "n": int(m1.sum()),
                    "n_games": int(sub_fk.loc[m1, "gid"].nunique()),
                    "hit_rate": round(float(sub_fk.loc[m1, "y"].mean()), 4) if m1.sum() else None,
                    "mean_ask": round(float(sub_fk.loc[m1, "ask"].mean()), 4) if m1.sum() else None,
                    "roi_ceil_game_ci": clustered_boot_ci(net[m1], sub_fk.loc[m1, "gid"].values, weights=sub_fk.loc[m1, "ask"].values, seed=SEED + 6000 + m_idx * 50) if m1.sum() else {"n": 0},
                },
                "c_in": {
                    "n": int(m0.sum()),
                    "n_games": int(sub_fk.loc[m0, "gid"].nunique()),
                    "hit_rate": round(float(sub_fk.loc[m0, "y"].mean()), 4) if m0.sum() else None,
                    "mean_ask": round(float(sub_fk.loc[m0, "ask"].mean()), 4) if m0.sum() else None,
                    "roi_ceil_game_ci": clustered_boot_ci(net[m0], sub_fk.loc[m0, "gid"].values, weights=sub_fk.loc[m0, "ask"].values, seed=SEED + 6010 + m_idx * 50) if m0.sum() else {"n": 0},
                },
            }

        h2_results["markets"][series] = {
            "n_rows": int(len(ev26)),
            "n_games": int(ev26["gid"].nunique()),
            "n_dates": int(ev26["date_str"].nunique()),
            "zero_fit_residual_Y_minus_pB0": {
                "c_out_game_ci": clustered_boot_ci(ev26.loc[c_out_m, "resid_b0"].values, ev26.loc[c_out_m, "gid"].values, seed=SEED + 4000 + m_idx * 30),
                "c_out_date_ci": clustered_boot_ci(ev26.loc[c_out_m, "resid_b0"].values, ev26.loc[c_out_m, "date_str"].values, seed=SEED + 4001 + m_idx * 30),
                "c_in_game_ci": clustered_boot_ci(ev26.loc[c_in_m, "resid_b0"].values, ev26.loc[c_in_m, "gid"].values, seed=SEED + 4002 + m_idx * 30),
                "high_rim_x_high_blk_c_out_game_ci": clustered_boot_ci(ev26.loc[high_rim_m, "resid_b0"].values, ev26.loc[high_rim_m, "gid"].values, seed=SEED + 4003 + m_idx * 30),
            },
            "expanding_date_wf": wf_eval,
            "kalshi_real_asks_stratified": kalshi_strat,
        }

    out = {
        "meta": {
            "seed": SEED,
            "n_boot": B_BOOT,
            "seasons": [2023, 2024, 2025, 2026],
            "total_player_game_rows": int(len(full_df)),
            "wf_eligible_player_game_rows": int(len(wf_df)),
            "causality_mutation_check": causality_check,
        },
        "hypothesis_1": h1_results,
        "hypothesis_2": h2_results,
    }
    out_path = f"{OUT_DIR}/results.json"
    with open(out_path, "w") as fh:
        json.dump(out, fh, indent=2)
    print(f"7. Wrote {out_path} successfully.")


if __name__ == "__main__":
    main()
