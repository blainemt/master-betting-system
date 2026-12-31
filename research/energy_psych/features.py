"""Leak-free pregame Energy/Load & Psychology feature builder for all 6 sports.

Every feature is strictly pregame (computed solely from games strictly prior to
the target game_date). Holdout window (2026-12-28 .. 2027-02-25) is never used
for parameter estimation or feature selection.
"""
from __future__ import annotations

import glob
import json
import os
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .geo_ref import (
    COLLEGE_ALTITUDE_TEAMS,
    SPORT_VENUES,
    load_rivalries,
    travel_metrics,
)

ROOT = Path(__file__).resolve().parents[2]
LAKE = ROOT / "data" / "lake"
RAW = ROOT / "data" / "raw"

HOLDOUT_START = "2026-12-28"
HOLDOUT_END = "2027-02-25"


def _norm_name(s: str) -> str:
    if not isinstance(s, str):
        return ""
    s = s.lower().strip()
    for ch in (".", "'", "-", ","):
        s = s.replace(ch, "")
    parts = s.split()
    if parts and parts[-1] in ("jr", "sr", "ii", "iii", "iv"):
        parts = parts[:-1]
    return " ".join(parts)


def _parse_toi_min(val) -> float:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return np.nan
    s = str(val).strip()
    if ":" in s:
        try:
            m, sec = s.split(":", 1)
            return float(m) + float(sec) / 60.0
        except ValueError:
            return np.nan
    try:
        return float(s)
    except ValueError:
        return np.nan


def _rolling_time_sum(dates_ns: np.ndarray, vals: np.ndarray, days: int) -> np.ndarray:
    """Strictly prior rolling sum over (t - days, t) for sorted dates of one player."""
    n = len(dates_ns)
    out = np.zeros(n, dtype=np.float64)
    win_ns = np.int64(days) * 86400
    left = 0
    running = 0.0
    for i in range(n):
        cutoff = dates_ns[i] - win_ns
        while left < i and dates_ns[left] < cutoff:
            if not np.isnan(vals[left]):
                running -= vals[left]
            left += 1
        out[i] = running
        if not np.isnan(vals[i]):
            running += vals[i]
    return out


def _rolling_time_count(dates_ns: np.ndarray, days: int) -> np.ndarray:
    """Strictly prior game count in [t - days, t)."""
    n = len(dates_ns)
    out = np.zeros(n, dtype=np.int32)
    win_ns = np.int64(days) * 86400
    left = 0
    for i in range(n):
        cutoff = dates_ns[i] - win_ns
        while left < i and dates_ns[left] < cutoff:
            left += 1
        out[i] = i - left
    return out


def _compute_player_energy_psych_core(
    df: pd.DataFrame,
    sport: str,
    player_col: str,
    team_col: str,
    opp_col: str,
    date_col: str,
    load_col: str,
    stat_col: str,
    eff_col: Optional[str] = None,
    foul_col: Optional[str] = None,
    foul_thresh: float = 5.0,
    ejected_col: Optional[str] = None,
    starter_col: Optional[str] = None,
    margin_col: Optional[str] = None,
    home_col: str = "is_home",
    ot_col: Optional[str] = None,
    rivalries: Optional[set] = None,
    milestone_step: float = 500.0,
) -> pd.DataFrame:
    """Vectorized / per-player strictly pregame energy + psychology features."""
    df = df.sort_values([player_col, date_col]).reset_index(drop=True)
    dt_ns = pd.to_datetime(df[date_col]).astype("datetime64[s]").astype("int64").to_numpy()
    load_arr = pd.to_numeric(df[load_col], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
    stat_arr = pd.to_numeric(df[stat_col], errors="coerce").to_numpy(dtype=np.float64)
    eff_arr = (
        pd.to_numeric(df[eff_col], errors="coerce").to_numpy(dtype=np.float64)
        if eff_col and eff_col in df.columns
        else None
    )
    teams = df[team_col].astype(str).str.upper().to_numpy()
    opps = df[opp_col].astype(str).str.upper().to_numpy()
    is_home = df[home_col].astype(int).to_numpy()
    venue_teams = np.where(is_home == 1, teams, opps)

    n = len(df)
    load_3d = np.zeros(n, dtype=np.float64)
    load_7d = np.zeros(n, dtype=np.float64)
    load_14d = np.zeros(n, dtype=np.float64)
    load_28d = np.zeros(n, dtype=np.float64)
    games_4d = np.zeros(n, dtype=np.int32)
    games_6d = np.zeros(n, dtype=np.int32)
    rest_days = np.full(n, np.nan, dtype=np.float64)
    travel_miles = np.zeros(n, dtype=np.float64)
    tz_delta = np.zeros(n, dtype=np.float64)
    eastward = np.zeros(n, dtype=np.int8)
    alt_ft = np.zeros(n, dtype=np.float64)
    is_alt_away = np.zeros(n, dtype=np.int8)
    revenge = np.zeros(n, dtype=np.int8)
    milestone_prox = np.zeros(n, dtype=np.float64)
    prior_games = np.zeros(n, dtype=np.int32)

    # Split indices by player
    pids = df[player_col].to_numpy()
    boundaries = np.flatnonzero(np.concatenate(([True], pids[1:] != pids[:-1], [True])))

    # Cache venue lookups
    vmap = SPORT_VENUES.get(sport.upper(), {})
    travel_cache: Dict[Tuple[str, str], Tuple[float, int, int, int]] = {}

    def get_travel(pv: str, cv: str) -> Tuple[float, int, int, int]:
        key = (pv, cv)
        res = travel_cache.get(key)
        if res is None:
            res = travel_metrics(sport, pv, cv)
            travel_cache[key] = res
        return res

    for b_idx in range(len(boundaries) - 1):
        s, e = boundaries[b_idx], boundaries[b_idx + 1]
        d_sub = dt_ns[s:e]
        l_sub = load_arr[s:e]
        st_sub = stat_arr[s:e]
        t_sub = teams[s:e]
        o_sub = opps[s:e]
        v_sub = venue_teams[s:e]
        h_sub = is_home[s:e]

        load_3d[s:e] = _rolling_time_sum(d_sub, l_sub, 3)
        load_7d[s:e] = _rolling_time_sum(d_sub, l_sub, 7)
        load_14d[s:e] = _rolling_time_sum(d_sub, l_sub, 14)
        load_28d[s:e] = _rolling_time_sum(d_sub, l_sub, 28)
        games_4d[s:e] = _rolling_time_count(d_sub, 4)
        games_6d[s:e] = _rolling_time_count(d_sub, 6)
        prior_games[s:e] = np.arange(e - s, dtype=np.int32)

        seen_teams = set()
        cum_stat = 0.0
        for j in range(e - s):
            idx = s + j
            cv = v_sub[j]
            if j > 0:
                rd = (d_sub[j] - d_sub[j - 1]) / 86400.0
                rest_days[idx] = min(rd, 30.0)
                if rd <= 14.0:
                    tm, tz, ew, af = get_travel(v_sub[j - 1], cv)
                else:
                    _, _, _, af = get_travel(cv, cv)
                    tm, tz, ew = 0.0, 0, 0
            else:
                _, _, _, af = get_travel(cv, cv)
                tm, tz, ew = 0.0, 0, 0
            travel_miles[idx] = tm
            tz_delta[idx] = tz
            eastward[idx] = ew
            alt_ft[idx] = af
            if af >= 4000 and h_sub[j] == 0:
                # Visiting altitude from non-altitude home team
                home_alt = vmap.get(t_sub[j], (0, 0, 0, 500))[3]
                if home_alt < 3500:
                    is_alt_away[idx] = 1
            if o_sub[j] in seen_teams and o_sub[j] != t_sub[j]:
                revenge[idx] = 1
            seen_teams.add(t_sub[j])
            if milestone_step > 0 and cum_stat > 0:
                rem = milestone_step - (cum_stat % milestone_step)
                milestone_prox[idx] = 1.0 if rem <= 0.06 * milestone_step else 0.0
            if not np.isnan(st_sub[j]):
                cum_stat += st_sub[j]

    # Acute:Chronic Workload Ratio (7d vs weekly average of 28d; 3d vs 3d-avg of 14d)
    chronic_7 = (load_28d / 4.0)
    acwr_7_28 = np.divide(load_7d, chronic_7, out=np.ones_like(load_7d), where=chronic_7 > 1.0)
    acwr_7_28 = np.clip(acwr_7_28, 0.2, 2.5)
    chronic_3 = (load_14d * (3.0 / 14.0))
    acwr_3_14 = np.divide(load_3d, chronic_3, out=np.ones_like(load_3d), where=chronic_3 > 1.0)
    acwr_3_14 = np.clip(acwr_3_14, 0.2, 2.5)

    out = pd.DataFrame(
        {
            "prior_games": prior_games,
            "rest_days": rest_days,
            "is_b2b": (rest_days == 1.0).astype(np.int8),
            "is_3in4": ((games_4d >= 2) & (rest_days <= 2.0)).astype(np.int8),
            "is_4in6": (games_6d >= 3).astype(np.int8),
            "load_3d": load_3d,
            "load_7d": load_7d,
            "load_14d": load_14d,
            "acwr_7_28": acwr_7_28,
            "acwr_3_14": acwr_3_14,
            "travel_miles": travel_miles,
            "tz_delta": tz_delta,
            "eastward_travel": eastward,
            "altitude_ft": alt_ft,
            "is_altitude_away": is_alt_away,
            "is_revenge_game": revenge,
            "milestone_prox": milestone_prox,
        },
        index=df.index,
    )

    # Strictly shifted per-player rolling stats (pregame only!)
    g = df.groupby(player_col, sort=False)
    prev_load = g[load_col].shift(1)
    l3_load = g[load_col].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    l15_load = g[load_col].transform(lambda s: s.shift(1).rolling(15, min_periods=3).mean())
    out["prev_load"] = prev_load
    out["l3_load"] = l3_load
    out["l15_load"] = l15_load
    out["rotation_trust_delta"] = (l3_load - l15_load).fillna(0.0)

    # Hot-hand vs regression-to-mean decomposition (strictly shifted!)
    l3_stat = g[stat_col].transform(lambda s: s.shift(1).rolling(3, min_periods=2).mean())
    exp_stat = g[stat_col].transform(lambda s: s.shift(1).expanding(min_periods=5).mean())
    exp_std = g[stat_col].transform(lambda s: s.shift(1).expanding(min_periods=5).std()).clip(lower=1.0)
    raw_z = ((l3_stat - exp_stat) / (exp_std / np.sqrt(3.0))).clip(-4.0, 4.0).fillna(0.0)
    out["stat_streak_z"] = raw_z
    # Empirical-Bayes shrunk hot-hand estimate (shrinks noisy 3-game streak by reliability ~0.25)
    out["hot_hand_eb"] = 0.25 * raw_z

    if eff_arr is not None:
        l3_eff = g[eff_col].transform(lambda s: s.shift(1).rolling(3, min_periods=2).mean())
        exp_eff = g[eff_col].transform(lambda s: s.shift(1).expanding(min_periods=5).mean())
        eff_std = g[eff_col].transform(lambda s: s.shift(1).expanding(min_periods=5).std()).clip(lower=0.05)
        out["shooting_luck_z"] = ((l3_eff - exp_eff) / (eff_std / np.sqrt(3.0))).clip(-4.0, 4.0).fillna(0.0)
    else:
        out["shooting_luck_z"] = 0.0

    # Prior-game baseline median & mean for walk-forward main-line ~50/50 proxy
    out["prior_stat_mean"] = exp_stat
    out["prior_stat_median"] = g[stat_col].transform(lambda s: s.shift(1).rolling(15, min_periods=5).median())

    if foul_col and foul_col in df.columns:
        out["prev_foul_trouble"] = (g[foul_col].shift(1).fillna(0) >= foul_thresh).astype(np.int8)
    else:
        out["prev_foul_trouble"] = np.int8(0)

    if ejected_col and ejected_col in df.columns:
        out["prev_ejected"] = g[ejected_col].shift(1).fillna(0).astype(bool).astype(np.int8)
    else:
        out["prev_ejected"] = np.int8(0)

    if starter_col and starter_col in df.columns:
        prev_st = g[starter_col].shift(1).fillna(0).astype(int)
        prev5_st = g[starter_col].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(0.0)
        out["starter_rate_l5"] = prev5_st
        out["recent_role_promotion"] = (prev_st - prev5_st).fillna(0.0)
    else:
        out["starter_rate_l5"] = 0.0
        out["recent_role_promotion"] = 0.0

    if margin_col and margin_col in df.columns:
        pm = g[margin_col].shift(1).fillna(0.0)
        out["prev_game_margin"] = pm
        out["prev_game_blowout"] = (pm.abs() >= 18.0).astype(np.int8)
    else:
        out["prev_game_margin"] = 0.0
        out["prev_game_blowout"] = np.int8(0)

    if ot_col and ot_col in df.columns:
        out["prev_game_ot"] = g[ot_col].shift(1).fillna(0).astype(int).astype(np.int8)
    else:
        out["prev_game_ot"] = np.int8(0)

    if rivalries:
        r_flags = [
            1 if (min(a, b), max(a, b)) in rivalries else 0
            for a, b in zip(teams, opps)
        ]
        out["is_rivalry"] = np.array(r_flags, dtype=np.int8)
    else:
        out["is_rivalry"] = np.int8(0)

    return pd.concat([df, out], axis=1)


# ---------------------------------------------------------------------------
# 1. NBA
# ---------------------------------------------------------------------------
def build_nba_features(seasons: Tuple[int, ...] = (2022, 2023, 2024, 2025, 2026, 2027)) -> pd.DataFrame:
    """Build strictly pregame NBA player-game energy & psychology feature table."""
    pb_parts = []
    for s in seasons:
        p = LAKE / f"sport=nba/table=player_box/season={s}/part.parquet"
        if p.exists():
            cols = [
                "game_id", "season", "season_type", "game_date", "athlete_id",
                "athlete_display_name", "team_abbreviation", "opponent_team_abbreviation",
                "home_away", "minutes", "points", "rebounds", "assists",
                "three_point_field_goals_made", "field_goals_made", "field_goals_attempted",
                "free_throws_attempted", "turnovers", "steals", "blocks", "fouls",
                "plus_minus", "starter", "ejected", "did_not_play",
                "team_score", "opponent_team_score", "team_winner", "is_holdout",
            ]
            d = pd.read_parquet(p, columns=[c for c in cols if c in pd.read_parquet(p, columns=["game_id"]).columns or True])
            pb_parts.append(d)
    if not pb_parts:
        return pd.DataFrame()
    df = pd.concat(pb_parts, ignore_index=True)
    df["game_date"] = pd.to_datetime(df["game_date"]).dt.strftime("%Y-%m-%d")
    df["minutes"] = pd.to_numeric(df["minutes"], errors="coerce").fillna(0.0)
    # Keep played games (minutes > 0) for load/efficiency curves
    df = df[df["minutes"] > 0].copy()
    df["is_home"] = (df["home_away"].astype(str).str.lower() == "home").astype(np.int8)
    df["team_margin"] = (
        pd.to_numeric(df["team_score"], errors="coerce")
        - pd.to_numeric(df["opponent_team_score"], errors="coerce")
    ).fillna(0.0)
    # Usage / possessions workload proxy: FGA + 0.44*FTA + TOV
    fga = pd.to_numeric(df["field_goals_attempted"], errors="coerce").fillna(0.0)
    fta = pd.to_numeric(df["free_throws_attempted"], errors="coerce").fillna(0.0)
    tov = pd.to_numeric(df["turnovers"], errors="coerce").fillna(0.0)
    fgm = pd.to_numeric(df["field_goals_made"], errors="coerce").fillna(0.0)
    fg3m = pd.to_numeric(df["three_point_field_goals_made"], errors="coerce").fillna(0.0)
    df["usage_load"] = fga + 0.44 * fta + tov
    df["efg_pct"] = np.where(fga > 0, (fgm + 0.5 * fg3m) / fga, np.nan)
    df["hustle_proxy"] = (
        pd.to_numeric(df["rebounds"], errors="coerce").fillna(0.0)
        + pd.to_numeric(df["steals"], errors="coerce").fillna(0.0)
        + pd.to_numeric(df["blocks"], errors="coerce").fillna(0.0)
    ) / df["minutes"].clip(lower=1.0)
    df["pra"] = (
        pd.to_numeric(df["points"], errors="coerce").fillna(0.0)
        + pd.to_numeric(df["rebounds"], errors="coerce").fillna(0.0)
        + pd.to_numeric(df["assists"], errors="coerce").fillna(0.0)
    )

    # Join schedule (national TV, OT, neutral site)
    sched_parts = []
    for s in seasons:
        sp = LAKE / f"sport=nba/table=schedule/season={s}/part.parquet"
        if sp.exists():
            sc = pd.read_parquet(
                sp,
                columns=["game_id", "broadcast_name", "broadcast_market", "neutral_site", "status_period"],
            )
            sched_parts.append(sc)
    if sched_parts:
        sched = pd.concat(sched_parts, ignore_index=True).drop_duplicates("game_id")
        sched["is_national_tv"] = (
            sched["broadcast_market"].astype(str).str.lower().str.contains("national", na=False)
            | sched["broadcast_name"].astype(str).str.upper().str.contains("ESPN|TNT|ABC|NBA TV|NBC|PEACOCK", na=False)
        ).astype(np.int8)
        sched["is_ot"] = (pd.to_numeric(sched["status_period"], errors="coerce").fillna(4) > 4).astype(np.int8)
        df = df.merge(sched[["game_id", "is_national_tv", "is_ot"]], on="game_id", how="left")
        df["is_national_tv"] = df["is_national_tv"].fillna(0).astype(np.int8)
        df["is_ot"] = df["is_ot"].fillna(0).astype(np.int8)
    else:
        df["is_national_tv"] = np.int8(0)
        df["is_ot"] = (df["minutes"] >= 43.0).astype(np.int8)

    # Join player age from player_shot_locations (season-level, known pregame)
    age_parts = []
    for s in seasons:
        ap = LAKE / f"sport=nba/table=player_shot_locations/season={s}/part.parquet"
        if ap.exists():
            a = pd.read_parquet(ap, columns=["player_name", "age"])
            a["season"] = s
            a["player_norm"] = a["player_name"].map(_norm_name)
            age_parts.append(a[["season", "player_norm", "age"]])
    df["player_norm"] = df["athlete_display_name"].map(_norm_name)
    if age_parts:
        ages = pd.concat(age_parts, ignore_index=True).drop_duplicates(["season", "player_norm"])
        df = df.merge(ages, on=["season", "player_norm"], how="left")
    if "age" not in df.columns:
        df["age"] = np.nan

    # Join team pace & late-season tanking proxy from gold_nba_team_features
    gold_p = LAKE / "layer=gold/sport=nba/table=team_features/part.parquet"
    if gold_p.exists():
        gt = pd.read_parquet(
            gold_p,
            columns=["game_id", "team_abbr", "l5_pace", "l10_pace", "games_played_prior", "l10_margin"],
        ).drop_duplicates(["game_id", "team_abbr"])
        df = df.merge(
            gt.rename(columns={"team_abbr": "team_abbreviation"}),
            on=["game_id", "team_abbreviation"],
            how="left",
        )
        df["is_tanking_proxy"] = (
            (df["games_played_prior"].fillna(0) >= 45) & (df["l10_margin"].fillna(0) <= -6.5)
        ).astype(np.int8)
    else:
        df["l5_pace"] = np.nan
        df["is_tanking_proxy"] = np.int8(0)

    # Optional NBA tracking cache (speed/distance from stats.nba.com when cached)
    track_cache = ROOT / "research/energy_psych/cache/nba_tracking_speed_distance.json"
    if track_cache.exists():
        try:
            td = json.loads(track_cache.read_text())
            tmap = {_norm_name(k): v for k, v in td.items()}
            df["track_dist_miles_pg"] = df["player_norm"].map(lambda x: tmap.get(x, {}).get("dist_miles", np.nan))
            df["track_avg_speed_mph"] = df["player_norm"].map(lambda x: tmap.get(x, {}).get("avg_speed", np.nan))
        except Exception:
            df["track_dist_miles_pg"] = np.nan
            df["track_avg_speed_mph"] = np.nan
    else:
        df["track_dist_miles_pg"] = np.nan
        df["track_avg_speed_mph"] = np.nan

    # Optional Q4 vs Q1 in-game decay proxy from pbp_team.pkl (strictly shifted per team!)
    pbp_p = ROOT / "data/nba_factors/pbp_team.pkl"
    if pbp_p.exists():
        try:
            pbp = pickle.load(open(pbp_p, "rb"))
            if isinstance(pbp, pd.DataFrame) and {"gid", "team", "garbage_secs", "margin_q3"}.issubset(pbp.columns):
                pbp = pbp.copy()
                pbp["game_id"] = pbp["gid"].astype(str)
                pbp["team_abbreviation"] = pbp["team"].astype(str).str.upper()
                pbp = pbp.drop_duplicates(["game_id", "team_abbreviation"])
                df["game_id_str"] = df["game_id"].astype(str)
                df = df.merge(
                    pbp[["game_id", "team_abbreviation", "garbage_secs", "margin_q3"]].rename(
                        columns={"game_id": "game_id_str"}
                    ),
                    on=["game_id_str", "team_abbreviation"],
                    how="left",
                )
        except Exception:
            pass

    rivalries = load_rivalries("nba")
    df = _compute_player_energy_psych_core(
        df=df,
        sport="NBA",
        player_col="athlete_id",
        team_col="team_abbreviation",
        opp_col="opponent_team_abbreviation",
        date_col="game_date",
        load_col="minutes",
        stat_col="points",
        eff_col="efg_pct",
        foul_col="fouls",
        foul_thresh=5.0,
        ejected_col="ejected",
        starter_col="starter",
        margin_col="team_margin",
        home_col="is_home",
        ot_col="is_ot",
        rivalries=rivalries,
        milestone_step=500.0,
    )

    # Strictly shifted NBA-specific load extras
    g = df.groupby("athlete_id", sort=False)
    df["prev_usage_load"] = g["usage_load"].shift(1).fillna(0.0)
    df["l5_usage_load"] = g["usage_load"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(0.0)
    df["prev_hustle_proxy"] = g["hustle_proxy"].shift(1).fillna(0.0)
    df["prev_game_pace"] = g["l5_pace"].shift(1)
    if "garbage_secs" in df.columns:
        df["prev_garbage_secs"] = g["garbage_secs"].shift(1).fillna(0.0)
    # Contract-year age-window proxy (prime UFA window 25-29; clearly labeled proxy)
    df["age_prime_proxy"] = ((df["age"] >= 25) & (df["age"] <= 29)).astype(np.int8)
    df["age_veteran_32p"] = (df["age"] >= 32).astype(np.int8)
    df["sport"] = "NBA"
    return df


# ---------------------------------------------------------------------------
# 2. NHL
# ---------------------------------------------------------------------------
def build_nhl_features(seasons: Tuple[int, ...] = (2022, 2023, 2024, 2025, 2026, 2027)) -> pd.DataFrame:
    """Build strictly pregame NHL player-game energy & psychology features."""
    pb_parts = []
    for s in seasons:
        p = LAKE / f"sport=nhl/table=player_box/season={s}/part.parquet"
        if p.exists():
            d = pd.read_parquet(p)
            pb_parts.append(d)
    if not pb_parts:
        return pd.DataFrame()
    df = pd.concat(pb_parts, ignore_index=True)
    df["game_date"] = pd.to_datetime(df["game_date"]).dt.strftime("%Y-%m-%d")
    df["toi_min"] = df["toi"].map(_parse_toi_min).fillna(0.0)
    df = df[df["toi_min"] > 0].copy()
    df["is_home"] = (df["home_away"].astype(str).str.lower() == "home").astype(np.int8)
    df["player_norm"] = df["player_name"].map(_norm_name)

    # Join schedule for opponent and margin
    sc_parts = []
    for s in seasons:
        sp = LAKE / f"sport=nhl/table=schedule/season={s}/part.parquet"
        if sp.exists():
            sc_parts.append(
                pd.read_parquet(
                    sp,
                    columns=["game_id", "home_team_abbr", "away_team_abbr", "home_score", "away_score"],
                )
            )
    if sc_parts:
        sched = pd.concat(sc_parts, ignore_index=True).drop_duplicates("game_id")
        df = df.merge(sched, on="game_id", how="left")
        df["opp_abbr"] = np.where(df["is_home"] == 1, df["away_team_abbr"], df["home_team_abbr"])
        df["team_margin"] = np.where(
            df["is_home"] == 1,
            pd.to_numeric(df["home_score"], errors="coerce") - pd.to_numeric(df["away_score"], errors="coerce"),
            pd.to_numeric(df["away_score"], errors="coerce") - pd.to_numeric(df["home_score"], errors="coerce"),
        )
    else:
        df["opp_abbr"] = ""
        df["team_margin"] = 0.0

    # Skaters vs goalies
    df["shots_on_goal"] = pd.to_numeric(df["shots_on_goal"], errors="coerce").fillna(0.0)
    df["points"] = pd.to_numeric(df["points"], errors="coerce").fillna(0.0)
    df["goals"] = pd.to_numeric(df["goals"], errors="coerce").fillna(0.0)
    df["shifts"] = pd.to_numeric(df["shifts"], errors="coerce").fillna(0.0)
    df["hits"] = pd.to_numeric(df["hits"], errors="coerce").fillna(0.0)
    df["blocked_shots"] = pd.to_numeric(df["blocked_shots"], errors="coerce").fillna(0.0)
    df["pim"] = pd.to_numeric(df["pim"], errors="coerce").fillna(0.0)
    df["sh_pct"] = np.where(df["shots_on_goal"] > 0, df["goals"] / df["shots_on_goal"], np.nan)

    # Skaters only for shot/point load-response
    skaters = df[df["position"].astype(str).str.upper() != "G"].copy()
    rivalries = load_rivalries("nhl")
    skaters = _compute_player_energy_psych_core(
        df=skaters,
        sport="NHL",
        player_col="player_id",
        team_col="team_abbrev",
        opp_col="opp_abbr",
        date_col="game_date",
        load_col="toi_min",
        stat_col="shots_on_goal",
        eff_col="sh_pct",
        foul_col="pim",
        foul_thresh=6.0,
        margin_col="team_margin",
        home_col="is_home",
        rivalries=rivalries,
        milestone_step=100.0,
    )
    g = skaters.groupby("player_id", sort=False)
    skaters["prev_shifts"] = g["shifts"].shift(1).fillna(0.0)
    skaters["prev_physical_load"] = (g["hits"].shift(1).fillna(0.0) + g["blocked_shots"].shift(1).fillna(0.0))
    skaters["prev_pp_goals"] = g["power_play_goals"].shift(1).fillna(0.0)
    skaters["sport"] = "NHL"
    return skaters


# ---------------------------------------------------------------------------
# 3. NFL
# ---------------------------------------------------------------------------
def build_nfl_features(seasons: Tuple[int, ...] = (2020, 2021, 2022, 2023, 2024, 2025, 2026)) -> pd.DataFrame:
    """Build strictly pregame NFL player-game energy & psychology features (snap counts + weather + TNF)."""
    g_parts = []
    for s in seasons:
        gp = LAKE / f"sport=nfl/table=games/season={s}/part.parquet"
        if gp.exists():
            g_parts.append(
                pd.read_parquet(
                    gp,
                    columns=[
                        "game_id", "season", "week", "gameday", "weekday", "gametime",
                        "away_team", "home_team", "away_score", "home_score",
                        "away_rest", "home_rest", "overtime", "div_game",
                        "roof", "temp", "wind", "spread_line", "total_line", "is_holdout",
                    ],
                )
            )
    if not g_parts:
        return pd.DataFrame()
    games = pd.concat(g_parts, ignore_index=True).drop_duplicates("game_id")
    games["game_date"] = pd.to_datetime(games["gameday"]).dt.strftime("%Y-%m-%d")
    games["is_tnf"] = (games["weekday"].astype(str).str.lower() == "thursday").astype(np.int8)
    games["is_primetime"] = (
        games["weekday"].astype(str).str.lower().isin(["thursday", "monday"])
        | (games["gametime"].astype(str) >= "20:00")
    ).astype(np.int8)
    games["is_dome"] = games["roof"].astype(str).str.lower().isin(["dome", "closed"]).astype(np.int8)
    games["temp_num"] = pd.to_numeric(games["temp"], errors="coerce").fillna(68.0)
    games["wind_num"] = pd.to_numeric(games["wind"], errors="coerce").fillna(5.0)
    games["is_harsh_weather"] = (
        (games["is_dome"] == 0) & ((games["temp_num"] <= 35.0) | (games["wind_num"] >= 15.0))
    ).astype(np.int8)

    # Load player_stats_epa (1999..2024) + player_box (2025..2026)
    p_parts = []
    for s in seasons:
        ep = LAKE / f"sport=nfl/table=player_stats_epa/season={s}/part.parquet"
        if ep.exists():
            d = pd.read_parquet(
                ep,
                columns=[
                    "player_id", "player_display_name", "position", "recent_team",
                    "opponent_team", "season", "week", "carries", "rushing_yards",
                    "targets", "receptions", "receiving_yards", "attempts", "passing_yards",
                ],
            )
            d = d.rename(columns={"player_display_name": "player_name", "recent_team": "team", "opponent_team": "opp"})
            p_parts.append(d)
    # Also load 2025-2026 from player_box if epa not present
    for s in (2025, 2026):
        if s in seasons and not (LAKE / f"sport=nfl/table=player_stats_epa/season={s}/part.parquet").exists():
            bp = LAKE / f"sport=nfl/table=player_box/season={s}/part.parquet"
            if bp.exists():
                b = pd.read_parquet(bp)
                if "nflverse_game_id" in b.columns:
                    # Aggregate per player-game
                    b["rushing_yards"] = pd.to_numeric(b.get("rushingYards"), errors="coerce").fillna(0.0)
                    b["carries"] = pd.to_numeric(b.get("rushingAttempts"), errors="coerce").fillna(0.0)
                    b["receiving_yards"] = pd.to_numeric(b.get("receivingYards"), errors="coerce").fillna(0.0)
                    b["receptions"] = pd.to_numeric(b.get("receptions"), errors="coerce").fillna(0.0)
                    b["targets"] = pd.to_numeric(b.get("receivingTargets"), errors="coerce").fillna(0.0)
                    b["passing_yards"] = pd.to_numeric(b.get("passingYards"), errors="coerce").fillna(0.0)
                    agg = (
                        b.groupby(["athlete_id", "athlete_name", "season", "week", "nflverse_game_id"], as_index=False)
                        .agg(
                            carries=("carries", "sum"),
                            rushing_yards=("rushing_yards", "sum"),
                            targets=("targets", "sum"),
                            receptions=("receptions", "sum"),
                            receiving_yards=("receiving_yards", "sum"),
                            passing_yards=("passing_yards", "sum"),
                        )
                        .rename(columns={"athlete_id": "player_id", "athlete_name": "player_name", "nflverse_game_id": "game_id"})
                    )
                    p_parts.append(agg)

    if not p_parts:
        return pd.DataFrame()
    df = pd.concat(p_parts, ignore_index=True)
    df["player_norm"] = df["player_name"].map(_norm_name)

    # Join snap counts from data/raw/nfl_v2/snap_counts_*.csv
    sc_list = []
    for s in seasons:
        scp = RAW / f"nfl_v2/snap_counts_{s}.csv"
        if scp.exists():
            sc = pd.read_csv(scp, usecols=["game_id", "season", "week", "player", "team", "opponent", "offense_snaps", "offense_pct"])
            sc["player_norm"] = sc["player"].map(_norm_name)
            sc_list.append(sc)
    if sc_list:
        snaps = pd.concat(sc_list, ignore_index=True).drop_duplicates(["season", "week", "player_norm"])
        df = df.merge(
            snaps[["season", "week", "player_norm", "game_id", "team", "opponent", "offense_snaps", "offense_pct"]],
            on=["season", "week", "player_norm"],
            how="left",
            suffixes=("", "_snap"),
        )
        if "game_id_snap" in df.columns:
            df["game_id"] = df["game_id"].fillna(df["game_id_snap"])
        if "team_snap" in df.columns:
            df["team"] = df["team"].fillna(df["team_snap"])
        if "opp" in df.columns:
            df["opp"] = df["opp"].fillna(df["opponent"])
        else:
            df["opp"] = df["opponent"]

    # Map game_id via (season, week, team) for rows missing game_id
    home_lk = games[["season", "week", "home_team", "game_id"]].rename(columns={"home_team": "team"})
    away_lk = games[["season", "week", "away_team", "game_id"]].rename(columns={"away_team": "team"})
    lk = pd.concat([home_lk, away_lk], ignore_index=True).drop_duplicates(["season", "week", "team"])
    if "game_id" not in df.columns:
        df["game_id"] = np.nan
    df = df.merge(lk, on=["season", "week", "team"], how="left", suffixes=("", "_lk"))
    df["game_id"] = df["game_id"].fillna(df["game_id_lk"])
    df = df.dropna(subset=["game_id"]).merge(games, on=["game_id", "season", "week"], how="inner")

    df["is_home"] = (df["team"] == df["home_team"]).astype(np.int8)
    df["opp"] = np.where(df["is_home"] == 1, df["away_team"], df["home_team"])
    df["team_margin"] = np.where(
        df["is_home"] == 1,
        df["home_score"] - df["away_score"],
        df["away_score"] - df["home_score"],
    )
    df["scrimmage_yds"] = df["rushing_yards"].fillna(0.0) + df["receiving_yards"].fillna(0.0)
    df["touches"] = df["carries"].fillna(0.0) + df["targets"].fillna(0.0)
    df["snap_load"] = pd.to_numeric(df.get("offense_snaps"), errors="coerce").fillna(df["touches"] * 2.5)
    df["yds_per_touch"] = np.where(df["touches"] > 0, df["scrimmage_yds"] / df["touches"], np.nan)
    df = df[df["touches"] > 0].copy()

    rivalries = load_rivalries("nfl")
    df = _compute_player_energy_psych_core(
        df=df,
        sport="NFL",
        player_col="player_norm",
        team_col="team",
        opp_col="opp",
        date_col="game_date",
        load_col="snap_load",
        stat_col="scrimmage_yds",
        eff_col="yds_per_touch",
        margin_col="team_margin",
        home_col="is_home",
        ot_col="overtime",
        rivalries=rivalries,
        milestone_step=1000.0,
    )
    df["is_short_week"] = ((df["is_tnf"] == 1) | (df["rest_days"] <= 5)).astype(np.int8)
    df["sport"] = "NFL"
    return df


# ---------------------------------------------------------------------------
# 4. NCAAB
# ---------------------------------------------------------------------------
def build_ncaab_features(seasons: Tuple[int, ...] = (2024, 2025, 2026, 2027)) -> pd.DataFrame:
    """Build strictly pregame NCAAB player-game energy & psychology features (minutes, tempo, tournament stretches)."""
    pb_parts = []
    for s in seasons:
        p = LAKE / f"sport=ncaab/table=player_box/season={s}/part.parquet"
        if p.exists():
            d = pd.read_parquet(
                p,
                columns=[
                    "game_id", "season", "game_date", "athlete_id", "athlete_display_name",
                    "team_abbreviation", "opponent_team_abbreviation", "home_away",
                    "minutes", "points", "rebounds", "assists", "field_goals_made",
                    "field_goals_attempted", "three_point_field_goals_made", "fouls",
                    "starter", "ejected", "team_score", "opponent_team_score", "is_holdout",
                ],
            )
            pb_parts.append(d)
    if not pb_parts:
        return pd.DataFrame()
    df = pd.concat(pb_parts, ignore_index=True)
    df["game_date"] = pd.to_datetime(df["game_date"]).dt.strftime("%Y-%m-%d")
    df["minutes"] = pd.to_numeric(df["minutes"], errors="coerce").fillna(0.0)
    df = df[df["minutes"] >= 10.0].copy()  # rotation players
    df["is_home"] = (df["home_away"].astype(str).str.lower() == "home").astype(np.int8)
    df["team_margin"] = (
        pd.to_numeric(df["team_score"], errors="coerce")
        - pd.to_numeric(df["opponent_team_score"], errors="coerce")
    ).fillna(0.0)
    fga = pd.to_numeric(df["field_goals_attempted"], errors="coerce").fillna(0.0)
    fgm = pd.to_numeric(df["field_goals_made"], errors="coerce").fillna(0.0)
    fg3m = pd.to_numeric(df["three_point_field_goals_made"], errors="coerce").fillna(0.0)
    df["efg_pct"] = np.where(fga > 0, (fgm + 0.5 * fg3m) / fga, np.nan)
    df["player_norm"] = df["athlete_display_name"].map(_norm_name)

    # Join schedule (neutral_site for tournament stretches, broadcast)
    sc_parts = []
    for s in seasons:
        sp = LAKE / f"sport=ncaab/table=schedule/season={s}/part.parquet"
        if sp.exists():
            sc_parts.append(pd.read_parquet(sp, columns=["game_id", "neutral_site", "broadcast_name", "status_period"]))
    if sc_parts:
        sched = pd.concat(sc_parts, ignore_index=True).drop_duplicates("game_id")
        sched["is_neutral"] = sched["neutral_site"].fillna(False).astype(int).astype(np.int8)
        sched["is_ot"] = (pd.to_numeric(sched["status_period"], errors="coerce").fillna(2) > 2).astype(np.int8)
        df = df.merge(sched[["game_id", "is_neutral", "is_ot"]], on="game_id", how="left")
    else:
        df["is_neutral"] = np.int8(0)
        df["is_ot"] = np.int8(0)

    # Join gold_ncaab_team_features for tempo
    gp = LAKE / "layer=gold/sport=ncaab/table=team_features/part.parquet"
    if gp.exists():
        gt = pd.read_parquet(gp, columns=["game_id", "team_abbr", "l5_tempo", "l10_tempo"]).drop_duplicates(["game_id", "team_abbr"])
        df = df.merge(gt.rename(columns={"team_abbr": "team_abbreviation"}), on=["game_id", "team_abbreviation"], how="left")

    df = _compute_player_energy_psych_core(
        df=df,
        sport="NCAAB",
        player_col="athlete_id",
        team_col="team_abbreviation",
        opp_col="opponent_team_abbreviation",
        date_col="game_date",
        load_col="minutes",
        stat_col="points",
        eff_col="efg_pct",
        foul_col="fouls",
        foul_thresh=4.0,
        ejected_col="ejected",
        starter_col="starter",
        margin_col="team_margin",
        home_col="is_home",
        ot_col="is_ot",
        milestone_step=500.0,
    )
    df["is_tournament_stretch"] = ((df["is_neutral"] == 1) & (df["rest_days"] <= 2.0)).astype(np.int8)
    df["sport"] = "NCAAB"
    return df


# ---------------------------------------------------------------------------
# 5. MLB (retrosheet starting pitcher + team schedule energy/psych)
# ---------------------------------------------------------------------------
def build_mlb_features(seasons: Tuple[int, ...] = (2021, 2022, 2023, 2024, 2025)) -> pd.DataFrame:
    """Build strictly pregame MLB starting-pitcher & team schedule energy/psych features from retrosheet_gamelog."""
    parts = []
    for s in seasons:
        p = LAKE / f"sport=mlb/table=retrosheet_gamelog/season={s}/part.parquet"
        if p.exists():
            d = pd.read_parquet(p)
            cols = list(d.columns)
            # Retrosheet columns: date, game_number, visiting_team, home_team, visiting_score, home_score, length_outs, day_night(c12),
            # visiting_sp_id(c101), visiting_sp_name(c102), home_sp_id(c103), home_sp_name(c104)
            # Inspect exact names safely
            sp_vis = "c101" if "c101" in cols else None
            sp_hom = "c103" if "c103" in cols else None
            dn_col = "c12" if "c12" in cols else None
            for side in ("home", "away"):
                sub = pd.DataFrame({
                    "game_date": pd.to_datetime(d["date"].astype(str), format="%Y%m%d", errors="coerce").dt.strftime("%Y-%m-%d"),
                    "season": s,
                    "game_id": d["date"].astype(str) + "_" + d["home_team"].astype(str) + "_" + d["game_number"].astype(str),
                    "team": d["home_team"] if side == "home" else d["visiting_team"],
                    "opp": d["visiting_team"] if side == "home" else d["home_team"],
                    "is_home": 1 if side == "home" else 0,
                    "runs_for": pd.to_numeric(d["home_score"] if side == "home" else d["visiting_score"], errors="coerce"),
                    "runs_against": pd.to_numeric(d["visiting_score"] if side == "home" else d["home_score"], errors="coerce"),
                    "length_outs": pd.to_numeric(d["length_outs"], errors="coerce").fillna(54.0),
                    "is_doubleheader": (pd.to_numeric(d["game_number"], errors="coerce").fillna(0) > 0).astype(np.int8),
                    "is_day_game": (d[dn_col].astype(str).str.upper() == "D").astype(np.int8) if dn_col else np.int8(0),
                    "sp_id": d[sp_hom].astype(str) if (side == "home" and sp_hom) else (d[sp_vis].astype(str) if sp_vis else "UNK"),
                })
                parts.append(sub)
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts, ignore_index=True).dropna(subset=["game_date"])
    df["team_margin"] = df["runs_for"] - df["runs_against"]
    df["is_extra_innings"] = (df["length_outs"] > 54).astype(np.int8)
    df["innings_load"] = df["length_outs"] / 6.0  # approx team innings

    # Team-level schedule fatigue (day-after-night, extra innings, travel, doubleheaders)
    df = _compute_player_energy_psych_core(
        df=df,
        sport="MLB",
        player_col="team",
        team_col="team",
        opp_col="opp",
        date_col="game_date",
        load_col="innings_load",
        stat_col="runs_for",
        margin_col="team_margin",
        home_col="is_home",
        ot_col="is_extra_innings",
        milestone_step=0.0,
    )
    g_team = df.groupby("team", sort=False)
    prev_day = g_team["is_day_game"].shift(1).fillna(1)
    df["is_day_after_night"] = ((df["is_day_game"] == 1) & (prev_day == 0) & (df["rest_days"] == 1.0)).astype(np.int8)

    # Starting pitcher rest days (strictly prior start!)
    df = df.sort_values(["sp_id", "game_date"]).reset_index(drop=True)
    sp_dates = pd.to_datetime(df["game_date"])
    df["sp_rest_days"] = df.groupby("sp_id")["game_date"].transform(
        lambda s: pd.to_datetime(s).diff().dt.days
    ).clip(upper=15.0)
    df["sp_short_rest"] = (df["sp_rest_days"] <= 4.0).astype(np.int8)
    df["is_holdout"] = (df["game_date"] >= HOLDOUT_START) & (df["game_date"] <= HOLDOUT_END)
    df["sport"] = "MLB"
    return df


# ---------------------------------------------------------------------------
# 6. NCAAF
# ---------------------------------------------------------------------------
def build_ncaaf_features(seasons: Tuple[int, ...] = (2021, 2022, 2023, 2024, 2025, 2026)) -> pd.DataFrame:
    """Build strictly pregame NCAAF team & 2026 player energy/psych features."""
    gt_p = LAKE / "layer=gold/sport=ncaaf/table=team_features/part.parquet"
    if not gt_p.exists():
        return pd.DataFrame()
    df = pd.read_parquet(gt_p)
    df = df[df["season"].isin(seasons)].copy()
    if "rest_days" in df.columns:
        df = df.rename(columns={"rest_days": "gold_rest_days"})
    df["game_date"] = pd.to_datetime(df["game_date"]).dt.strftime("%Y-%m-%d")
    df["is_home"] = df["is_home"].fillna(0).astype(int).astype(np.int8)
    df["pts"] = pd.to_numeric(df["pts"], errors="coerce")
    df["opp_pts"] = pd.to_numeric(df["opp_pts"], errors="coerce")
    df["team_margin"] = df["pts"] - df["opp_pts"]
    df["game_load"] = 1.0  # 1 game per week load proxy
    rivalries = load_rivalries("cfb")
    df = _compute_player_energy_psych_core(
        df=df,
        sport="NCAAF",
        player_col="team_abbr",
        team_col="team_abbr",
        opp_col="opp_team_abbr",
        date_col="game_date",
        load_col="game_load",
        stat_col="pts",
        margin_col="team_margin",
        home_col="is_home",
        rivalries=rivalries,
        milestone_step=0.0,
    )
    df["is_short_week"] = (df["rest_days"] <= 6.0).astype(np.int8)
    df["is_bowl_or_neutral"] = df["neutral_site"].fillna(False).astype(int).astype(np.int8)
    df["sport"] = "NCAAF"
    return df
