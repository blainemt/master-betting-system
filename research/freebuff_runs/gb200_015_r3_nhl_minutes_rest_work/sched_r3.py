#!/usr/bin/env python3
"""GB200-015 R3: schedule + STRICT PREGAME features, extended for refill pass 3.

NEW vs R2 (all pregame-knowable from the published schedule):
  next_b2b (plays tomorrow), days_to_next, next_g4/next_g6 (upcoming congestion),
  homestand length, roadtrip_end, three4_pos/four6_pos, league slate_size,
  weekend, ET start hour, pregame blowout-model probability p_blowout.
Rolling features use shift(1) inside team (no post-game leakage).
"""
import json, os
import numpy as np
import pandas as pd
import common_r3 as C


def _cnt(x, w):
    ds = list(x)
    return [sum(1 for j in range(i + 1) if 0 <= (d - ds[j]).days <= w) for i, d in enumerate(ds)]


def _cnt_future(x, w):
    ds = list(x)
    return [sum(1 for j in range(i + 1, len(ds)) if 0 < (ds[j] - d).days <= w)
            for i, d in enumerate(ds)]


def _roadtrip(is_home_vals):
    out, cnt = [], 0
    for v in is_home_vals:
        cnt = 0 if v else cnt + 1
        out.append(cnt)
    return out


def _homestand(is_home_vals):
    out, cnt = [], 0
    for v in is_home_vals:
        cnt = cnt + 1 if v else 0
        out.append(cnt)
    return out


def b2b_or(a, b):
    try:
        return (a == 1) or (b == 1)
    except Exception:
        return False


TZ_OFF = {}
for t in ["BOS", "BUF", "CAR", "CBJ", "DET", "FLA", "MTL", "NJD", "NYI", "NYR",
          "OTT", "PHI", "PIT", "TBL", "TOR", "WSH"]:
    TZ_OFF[t] = 0
for t in ["CHI", "DAL", "MIN", "NSH", "STL", "WPG"]:
    TZ_OFF[t] = 1
for t in ["COL", "EDM", "CGY", "UTA"]:
    TZ_OFF[t] = 2
for t in ["ANA", "LAK", "SJS", "SEA", "VGK", "VAN"]:
    TZ_OFF[t] = 3


def load_schedule_full(season_path=C.SCHED27, regular_only=True, season_tag=None,
                       blowout_map=None):
    s = pd.read_parquet(season_path)
    if regular_only:
        s = s[s.game_type == "R"].copy()
    s["date"] = pd.to_datetime(s.game_date).dt.strftime("%Y-%m-%d")
    s["away"] = s.away_team_abbr.map(C.canon_team)
    s["home"] = s.home_team_abbr.map(C.canon_team)
    s["pair"] = [tuple(sorted([a, h])) for a, h in zip(s.away, s.home)]
    s["gkey"] = s.date + "_" + s.pair.map(lambda p: "-".join(p))
    s = s.sort_values(["date", "game_id"]).reset_index(drop=True)
    slate = s.groupby("date").size().to_dict()
    s["slate_size"] = s.date.map(slate).astype(float)
    s["weekend"] = pd.to_datetime(s.date).dt.dayofweek.isin([5, 6]).astype(int)
    if "game_time" in s.columns:
        gt = pd.to_datetime(s.game_time, utc=True, errors="coerce")
        s["start_et_hour"] = gt.dt.tz_convert("America/New_York").dt.hour
    else:
        s["start_et_hour"] = np.nan

    rows = []
    for g in s.itertuples():
        for tm, opp, is_home in ((g.away, g.home, False), (g.home, g.away, True)):
            rows.append((g.date, tm, opp, g.game_id, g.home_score, g.away_score, is_home,
                         g.gkey, g.game_state))
    tg = pd.DataFrame(rows, columns=["date", "team", "opp", "game_id", "home_score",
                                     "away_score", "is_home", "gkey", "game_state"])
    tg = tg.drop_duplicates(["date", "team"]).sort_values(["team", "date"]).reset_index(drop=True)
    tg["d"] = pd.to_datetime(tg.date)
    gb = tg.groupby("team", group_keys=False)
    tg["rest"] = gb["d"].diff().dt.days
    tg["b2b"] = (tg.rest == 1).astype(int)
    tg["g4"] = gb["d"].transform(lambda x: _cnt(x, 3))
    tg["three4"] = (tg.g4 >= 3).astype(int)
    tg["three4_pos"] = np.where(tg.g4 >= 3, np.minimum(tg.g4, 3).astype(str), "no")
    tg["g6"] = gb["d"].transform(lambda x: _cnt(x, 5))
    tg["four6"] = (tg.g6 >= 4).astype(int)
    tg["four6_pos"] = np.where(tg.four6 == 1, np.minimum(tg.g6, 4).astype(str), "no")
    tg["g7"] = gb["d"].transform(lambda x: _cnt(x, 6))
    tg["g14"] = gb["d"].transform(lambda x: _cnt(x, 13))
    tg["roadtrip"] = gb.apply(
        lambda x: pd.Series(_roadtrip(x.is_home.tolist()), index=x.index),
        include_groups=False).reindex(tg.index).fillna(0).astype(int)
    tg["homestand"] = gb.apply(
        lambda x: pd.Series(_homestand(x.is_home.tolist()), index=x.index),
        include_groups=False).reindex(tg.index).fillna(0).astype(int)

    tg = tg.sort_values(["team", "date"]).reset_index(drop=True)
    gb = tg.groupby("team", group_keys=False)
    tg["next_d"] = gb["d"].shift(-1)
    tg["days_to_next"] = (tg["next_d"] - tg.d).dt.days
    tg["next_b2b"] = (tg.days_to_next == 1).astype(float)
    tg.loc[tg.next_d.isna(), "next_b2b"] = np.nan
    tg["next_g4"] = gb["d"].transform(lambda x: _cnt_future(x, 3))
    tg["next_g6"] = gb["d"].transform(lambda x: _cnt_future(x, 5))
    tg["roadtrip_end"] = np.where((tg.is_home == False) & (gb["is_home"].shift(-1) == True), 1, 0)
    tg["roadtrip_end"] = tg.roadtrip_end.astype(int)

    tg["team_margin"] = np.where(tg.is_home, tg.home_score - tg.away_score,
                                 tg.away_score - tg.home_score)
    tg["game_margin"] = (tg.home_score - tg.away_score).abs()
    tg["gf"] = np.where(tg.is_home, tg.home_score, tg.away_score)
    tg["ga"] = np.where(tg.is_home, tg.away_score, tg.home_score)
    tg["win"] = np.where(pd.isna(tg.team_margin), np.nan, (tg.team_margin > 0).astype(float))
    tg["blowout_game"] = np.where(pd.isna(tg.game_margin), np.nan,
                                  (tg.game_margin >= 3).astype(float))
    tg["close_game_res"] = np.where(pd.isna(tg.game_margin), np.nan,
                                    (tg.game_margin <= 1).astype(float))

    tg = tg.sort_values(["team", "date"]).reset_index(drop=True)
    tg["gno"] = tg.groupby("team").cumcount() + 1
    gb = tg.groupby("team", group_keys=False)
    for src, dst, w in [("win", "pre_win10", 10), ("team_margin", "pre_gd10", 10),
                        ("gf", "pre_gf10", 10), ("ga", "pre_ga10", 10),
                        ("win", "pre_win5", 5), ("team_margin", "pre_gd5", 5),
                        ("blowout_game", "pre_blowout10", 10),
                        ("close_game_res", "pre_close10", 10)]:
        tg[dst] = gb[src].transform(
            lambda x, w=w: x.shift(1).rolling(w, min_periods=3).mean())
    tg["pre_win_st"] = gb["win"].transform(
        lambda x: x.shift(1).expanding(min_periods=2).mean())
    tg["pre_gd_st"] = gb["team_margin"].transform(
        lambda x: x.shift(1).expanding(min_periods=2).mean())
    tg["pre_last_win"] = gb["win"].transform(lambda x: x.shift(1))
    tg["tz_off"] = tg.team.map(TZ_OFF)

    key_cols = ["date", "team"]
    opp_fields = ["rest", "b2b", "three4", "four6", "g7", "g14",
                  "next_b2b", "next_g4", "next_g6", "homestand", "roadtrip_end",
                  "pre_win10", "pre_gd10", "pre_win_st", "pre_gd_st",
                  "pre_gf10", "pre_ga10", "pre_blowout10", "pre_close10"]
    opp_map = tg.set_index(key_cols)[opp_fields].to_dict("index")
    for f in opp_fields:
        tg[f"opp_{f}"] = [opp_map.get((d, o), {}).get(f, np.nan)
                          for d, o in zip(tg.date, tg.opp)]
    tg["rest_diff"] = tg.rest - tg.opp_rest
    tg["gd_gap"] = tg.pre_gd10 - tg.opp_pre_gd10
    tg["win_gap"] = tg.pre_win10 - tg.opp_pre_win10
    tg["gd_st_gap"] = tg.pre_gd_st - tg.opp_pre_gd_st
    tg["win_st_gap"] = tg.pre_win_st - tg.opp_pre_win_st
    tg["off_vs_oppga"] = tg.pre_gf10 - tg.opp_pre_ga10

    slate_map = dict(zip(zip(s.date, s.home), s.slate_size))
    slate_map.update(dict(zip(zip(s.date, s.away), s.slate_size)))
    dow_map = dict(zip(zip(s.date, s.home), s.weekend))
    dow_map.update(dict(zip(zip(s.date, s.away), s.weekend)))
    hour_map = dict(zip(zip(s.date, s.home), s.start_et_hour))
    hour_map.update(dict(zip(zip(s.date, s.away), s.start_et_hour)))
    tg["slate_size"] = [slate_map.get((d, t), np.nan) for d, t in zip(tg.date, tg.team)]
    tg["weekend"] = [dow_map.get((d, t), np.nan) for d, t in zip(tg.date, tg.team)]
    tg["start_et_hour"] = [hour_map.get((d, t), np.nan) for d, t in zip(tg.date, tg.team)]

    tg_map = tg.set_index(["date", "team"]).to_dict("index")

    if season_tag is None:
        season_tag = os.path.basename(os.path.dirname(season_path)).replace("season=", "")
    if blowout_map is not None:
        tg["p_blowout"] = [blowout_map.get(f"{season_tag}|{gk}", np.nan) for gk in tg.gkey]
    else:
        tg["p_blowout"] = np.nan

    gm = {}
    for gk, z in tg.groupby("gkey", sort=False):
        hs = z[z.is_home == True]
        as_ = z[z.is_home == False]
        if len(hs) == 0 or len(as_) == 0:
            continue
        home, away = hs.iloc[0], as_.iloc[0]
        tz_shift = TZ_OFF.get(away.team, np.nan) - TZ_OFF.get(home.team, np.nan) \
            if away.team in TZ_OFF and home.team in TZ_OFF else np.nan
        nb = [x for x in [home.next_b2b, away.next_b2b] if pd.notna(x)]
        pbl = [x for x in [home.p_blowout, away.p_blowout] if pd.notna(x)]
        rec = {
            "date": home.date, "home": home.team, "away": away.team,
            "rest_home": home.rest, "rest_away": away.rest,
            "home_margin": home.team_margin, "away_margin": away.team_margin,
            "game_margin": home.game_margin,
            "any_b2b": int(b2b_or(home.b2b, away.b2b)),
            "both_b2b": int(home.b2b == 1 and away.b2b == 1),
            "any_three4": int(home.three4 == 1 or away.three4 == 1),
            "any_four6": int(home.four6 == 1 or away.four6 == 1),
            "any_g7_3": int(home.g7 >= 3 or away.g7 >= 3),
            "any_next_b2b": int(any(x == 1 for x in nb)) if nb else np.nan,
            "min_rest": np.nanmin([home.rest, away.rest]),
            "max_rest": np.nanmax([home.rest, away.rest]),
            "rest_sum": home.rest + away.rest,
            "home_win10": home.pre_win10, "away_win10": away.pre_win10,
            "home_gd10": home.pre_gd10, "away_gd10": away.pre_gd10,
            "home_win5": home.pre_win5, "away_win5": away.pre_win5,
            "home_gd5": home.pre_gd5, "away_gd5": away.pre_gd5,
            "home_win_st": home.pre_win_st, "away_win_st": away.pre_win_st,
            "home_gd_st": home.pre_gd_st, "away_gd_st": away.pre_gd_st,
            "home_gf10": home.pre_gf10, "home_ga10": home.pre_ga10,
            "away_gf10": away.pre_gf10, "away_ga10": away.pre_ga10,
            "home_blowout10": home.pre_blowout10, "away_blowout10": away.pre_blowout10,
            "home_close10": home.pre_close10, "away_close10": away.pre_close10,
            "win_gap": home.pre_win10 - away.pre_win10,
            "gd_gap": home.pre_gd10 - away.pre_gd10,
            "win_st_gap": home.pre_win_st - away.pre_win_st,
            "gd_st_gap": home.pre_gd_st - away.pre_gd_st,
            "abs_win_gap": abs(home.pre_win10 - away.pre_win10)
            if pd.notna(home.pre_win10) and pd.notna(away.pre_win10) else np.nan,
            "abs_gd_gap": abs(home.pre_gd10 - away.pre_gd10)
            if pd.notna(home.pre_gd10) and pd.notna(away.pre_gd10) else np.nan,
            "exp_total": (home.pre_gf10 + home.pre_ga10 +
                          away.pre_gf10 + away.pre_ga10)
            if all(pd.notna(x) for x in [home.pre_gf10, home.pre_ga10,
                                         away.pre_gf10, away.pre_ga10]) else np.nan,
            "gno_home": home.gno, "gno_away": away.gno,
            "tz_shift": tz_shift,
            "game_blowout10": np.nanmax([home.pre_blowout10, away.pre_blowout10])
            if pd.notna(home.pre_blowout10) and pd.notna(away.pre_blowout10) else np.nan,
            "slate_size": home.slate_size if pd.notna(home.slate_size) else away.slate_size,
            "weekend": home.weekend if pd.notna(home.weekend) else away.weekend,
            "start_et_hour": home.start_et_hour if pd.notna(home.start_et_hour)
            else away.start_et_hour,
            "p_blowout": pbl[0] if pbl else np.nan,
        }
        gm[gk] = rec
    return tg, tg_map, gm


def load_blowout_map(path=None):
    if path is None:
        path = f"{C.WORK}/blowout_model.json"
    if not os.path.exists(path):
        return None
    j = json.load(open(path))
    return j.get("p_by_season_gkey", {})
