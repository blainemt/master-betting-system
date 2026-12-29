#!/usr/bin/env python3
"""FBQ-286 step 1: build leg-level physical environment panel.

Reads only verified derived parquet files in this folder (no SQLite, no DB).
Writes only under research/freebuff_runs/fbq286_work/.
All environment features are built from pregame game dates, venues/team
locations and pregame market/total data. No outcomes are used in features.
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
WORK = HERE / "fbq286_work"
WORK.mkdir(parents=True, exist_ok=True)

TZ = {
    "NBA": {
        "ATL": -5, "BKN": -5, "BOS": -5, "CHA": -5, "CLE": -5, "DET": -5,
        "IND": -5, "MIA": -5, "NY": -5, "ORL": -5, "PHI": -5, "TOR": -5,
        "WSH": -5, "CHI": -6, "DAL": -6, "HOU": -6, "MEM": -6, "MIL": -6,
        "MIN": -6, "NO": -6, "OKC": -6, "SA": -6, "DEN": -7, "UTAH": -7,
        "PHX": -7, "GS": -8, "LAC": -8, "LAL": -8, "POR": -8, "SAC": -8,
    },
    "NHL": {
        "ANA": -8, "BOS": -5, "BUF": -5, "CAR": -5, "CBJ": -5, "DET": -5,
        "FLA": -5, "MTL": -5, "NJD": -5, "NYI": -5, "NYR": -5, "OTT": -5,
        "PHI": -5, "PIT": -5, "TBL": -5, "TOR": -5, "WSH": -5, "CHI": -6,
        "DAL": -6, "MIN": -6, "NSH": -6, "STL": -6, "WPG": -6, "ARI": -7,
        "COL": -7, "UTA": -7, "CGY": -7, "EDM": -7, "SEA": -8, "SJS": -8,
        "VAN": -8, "VGK": -8, "LAK": -8,
    },
    "NFL": {
        "ATL": -5, "BAL": -5, "BUF": -5, "CAR": -5, "CIN": -5, "CLE": -5,
        "DET": -5, "IND": -5, "JAX": -5, "MIA": -5, "NE": -5, "NYG": -5,
        "NYJ": -5, "PHI": -5, "PIT": -5, "TB": -5, "TEN": -5, "WAS": -5,
        "CHI": -6, "DAL": -6, "GB": -6, "HOU": -6, "KC": -6, "MIN": -6,
        "NO": -6, "ARI": -7, "DEN": -7, "LV": -7, "LAC": -8, "LAR": -8,
        "SEA": -8, "SF": -8,
    },
}
ALTITUDE = {"NBA": {"DEN", "UTAH"}, "NHL": {"COL", "UTA"}, "NFL": {"DEN"}}


def norm_player(s):
    s = str(s).lower().strip()
    return " ".join(s.split())


def schedule_features(df, sport, date_col, team_col, opp_col, home_col, spread_col=None,
                      ml_col=None, extra_dates=None):
    """df: unique team-game rows (gid,date,team,opp,home[,spread/ml]). Causal schedule."""
    d = df.copy()
    d["date"] = pd.to_datetime(d[date_col] if date_col in d.columns else d["date"], errors="coerce")
    if extra_dates is not None and len(extra_dates):
        d = pd.concat([d, extra_dates], ignore_index=True).drop_duplicates(["gid", "team"])
    d["team"] = d[team_col].astype(str) if team_col in d.columns else d["team"].astype(str)
    d["opp"] = d[opp_col].astype(str) if opp_col in d.columns else d["opp"].astype(str)
    d["home"] = pd.to_numeric(d[home_col] if home_col in d.columns else d["home"], errors="coerce")
    # team rest + games in 4 days from full schedule dates (gid-level)
    d = d.drop_duplicates(["gid", "team"]).copy()
    # opponent rest at same gid: map (gid,team)->rest_between computed below
    d = d.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    prev = d.groupby("team")["date"].shift(1)
    d["rest_between"] = (d["date"] - prev).dt.days
    # games_in_4d: count games in [date-3,date] inclusive (including current)
    g4 = np.ones(len(d), dtype=float)
    for team, idx in d.groupby("team").groups.items():
        idx = list(idx)
        ds = d.loc[idx, "date"].values.astype("datetime64[ns]")
        for k, cur in enumerate(ds):
            lo = cur - np.timedelta64(3, "D")
            # ds is sorted; count dates in [lo, cur] among first k+1 games
            left = int(np.searchsorted(ds[:k + 1], lo, side="left"))
            g4[idx[k]] = float((k + 1) - left)
    d["games_in_4d"] = g4
    d["is_b2b"] = (d["rest_between"] <= 1).astype(int)
    d.loc[d["rest_between"].isna(), "is_b2b"] = 0
    # opponent rest via merge on (gid,opp)
    opp_rest = d[["gid", "team", "rest_between"]].rename(columns={"team": "opp", "rest_between": "opp_rest_between"})
    d = d.merge(opp_rest, on=["gid", "opp"], how="left")
    d["rest_diff"] = d["rest_between"] - d["opp_rest_between"]
    d["games_in_4d_ge3"] = (d["games_in_4d"] >= 3).astype(int)
    d["is_road_b2b"] = ((d["is_b2b"] == 1) & (d["home"] == 0)).astype(int)
    # altitude venue: home team in altitude set
    home_team = np.where(d["home"] == 1, d["team"], d["opp"])
    d["altitude_venue"] = pd.Series(home_team, index=d.index).isin(ALTITUDE[sport]).astype(int)
    d["altitude_visitor"] = ((d["altitude_venue"] == 1) & (d["home"] == 0)).astype(int)
    # timezone eastward travel: venue tz - team home tz when away
    tzm = TZ[sport]
    team_tz = d["team"].map(tzm)
    opp_tz = d["opp"].map(tzm)
    east = np.where(d["home"] == 0, opp_tz - team_tz, 0.0)
    d["tz_east_shift"] = pd.Series(east, index=d.index)
    d["tz_east_ge2"] = (d["tz_east_shift"] >= 2).astype(int)
    d["team_tz"] = team_tz
    # favorite script from spread (negative = favored)
    if spread_col and spread_col in d.columns:
        sp = pd.to_numeric(d[spread_col], errors="coerce")
        if sport == "NBA":
            # spread_col is spread_proxy_home = expected home margin (positive = home favored)
            team_spread = np.where(d["home"] == 1, -sp, sp)
            team_spread = pd.Series(team_spread, index=d.index)
        else:
            team_spread = sp
        d["team_spread"] = team_spread
        d["team_win_p"] = np.nan
        d["script_source"] = "spread"
    elif ml_col and ml_col in d.columns:
        pm = pd.to_numeric(d[ml_col], errors="coerce")
        pw = np.where(d["home"] == 1, pm, 1.0 - pm)
        d["team_win_p"] = pw
        d["team_spread"] = np.nan
        d["script_source"] = "moneyline"
    else:
        d["team_spread"] = np.nan
        d["team_win_p"] = np.nan
        d["script_source"] = "unavailable"
    if (d.get("script_source") == "spread").any():
        sp = d["team_spread"]
        d["heavy_favorite"] = (sp <= -8.5).astype(float)
        d["heavy_underdog"] = (sp >= 8.5).astype(float)
        d["neutral_script"] = (sp.abs() < 4.5).astype(float)
        d.loc[sp.isna(), ["heavy_favorite", "heavy_underdog", "neutral_script"]] = np.nan
    elif (d.get("script_source") == "moneyline").any():
        pw = d["team_win_p"]
        d["heavy_favorite"] = (pw >= 0.65).astype(float)
        d["heavy_underdog"] = (pw <= 0.35).astype(float)
        d["neutral_script"] = ((pw >= 0.45) & (pw <= 0.55)).astype(float)
        d.loc[pw.isna(), ["heavy_favorite", "heavy_underdog", "neutral_script"]] = np.nan
    else:
        d["heavy_favorite"] = np.nan
        d["heavy_underdog"] = np.nan
        d["neutral_script"] = np.nan
    keep = ["gid", "team", "date", "opp", "home", "rest_between", "is_b2b",
            "games_in_4d", "games_in_4d_ge3", "is_road_b2b", "altitude_venue",
            "altitude_visitor", "tz_east_shift", "tz_east_ge2", "rest_diff",
            "team_spread", "team_win_p", "heavy_favorite", "heavy_underdog", "neutral_script"]
    d["gid"] = d["gid"].astype(str)
    return d[keep].copy()


def main():
    fbq = pd.read_parquet(HERE / "fs_parlay_legs.parquet")
    fbq = fbq[fbq.sport.isin(["NBA", "NHL", "NFL"])].copy()
    fbq["date"] = pd.to_datetime(fbq["date"], errors="coerce")
    fbq = fbq[fbq["date"].notna()]
    md = fbq["date"].dt.strftime("%m-%d")
    fbq = fbq[~md.isin(["11-28", "11-29"])].copy()
    fbq["gid"] = fbq["gid"].astype(str)
    fbq["env_gid"] = fbq["gid"]
    fbq["player_key_n"] = fbq["player_key"].map(norm_player)
    fbq["is_forward"] = 0

    # ---------------- NBA source / schedule / team map ----------------
    nba = pd.read_parquet(HERE / "fs_nba_base.parquet",
                          columns=["gid", "date_et", "season", "player", "team", "opp",
                                   "home", "spread_proxy_home"])
    nba["gid"] = nba["gid"].astype(str)
    nba["date"] = pd.to_datetime(nba["date_et"], errors="coerce")
    nba_g = nba[["gid", "date", "team", "opp", "home", "spread_proxy_home"]].drop_duplicates(["gid", "team"])
    nba_sched = schedule_features(nba_g, "NBA", "date", "team", "opp", "home",
                                  spread_col="spread_proxy_home")
    nba_map = nba[["gid", "player", "team"]].drop_duplicates()
    nba_map["player_key_n"] = nba_map["player"].map(norm_player)
    nba_map = nba_map[["gid", "player_key_n", "team"]].drop_duplicates(["gid", "player_key_n"])

    # ---------------- NHL source / schedule / player->team map ----------------
    nhl = pd.read_parquet(HERE / "fs_nhl_dataset.parquet",
                          columns=["gid", "pid", "date", "team", "opp", "home", "season",
                                   "close_p_ml"])
    nhl["gid"] = nhl["gid"].astype(str)
    nhl["date"] = pd.to_datetime(nhl["date"], errors="coerce")
    nhl_s = nhl.drop_duplicates(["gid", "team"])[["gid", "date", "team", "opp", "home", "close_p_ml"]]
    nhl_sched = schedule_features(nhl_s, "NHL", "date", "team", "opp", "home", ml_col="close_p_ml")
    nhl_c = pd.read_parquet(HERE / "fs_nhl_contracts_features.parquet",
                            columns=["gid", "pid", "player"])
    nhl_c["gid"] = nhl_c["gid"].astype(str)
    nhl_c = nhl_c[["gid", "player", "pid"]].drop_duplicates()
    nhl_pid = nhl[["gid", "pid", "team"]].drop_duplicates(["gid", "pid"])
    nhl_c = nhl_c.merge(nhl_pid, on=["gid", "pid"], how="left")
    nhl_map = nhl_c[["gid", "player", "team"]].drop_duplicates()
    nhl_map["player_key_n"] = nhl_map["player"].map(norm_player)
    nhl_map = nhl_map[["gid", "player_key_n", "team"]].drop_duplicates(["gid", "player_key_n"])

    # ---------------- NFL source / schedule / player->team map ----------------
    nfl = pd.read_parquet(HERE / "fs_nfl_dataset.parquet",
                          columns=["gid", "pid", "date", "season", "team", "opponent",
                                   "home_flag", "player_name", "team_spread", "team_rest"])
    nfl["gid"] = nfl["gid"].astype(str)
    nfl["date"] = pd.to_datetime(nfl["date"], errors="coerce")
    nfl_s = nfl.drop_duplicates(["gid", "team"])[["gid", "date", "team", "opponent", "home_flag", "team_spread"]]
    nfl_s = nfl_s.rename(columns={"opponent": "opp", "home_flag": "home"})
    nfl_sched = schedule_features(nfl_s, "NFL", "date", "team", "opp", "home",
                                  spread_col="team_spread")
    nfl_map = nfl[["gid", "player_name", "team"]].drop_duplicates()
    nfl_map["player_key_n"] = nfl_map["player_name"].map(norm_player)
    nfl_map = nfl_map[["gid", "player_key_n", "team"]].drop_duplicates(["gid", "player_key_n"])

    sched = pd.concat([
        nba_sched.assign(sport="NBA"),
        nhl_sched.assign(sport="NHL"),
        nfl_sched.assign(sport="NFL"),
    ], ignore_index=True)
    maps = pd.concat([
        nba_map.assign(sport="NBA"),
        nhl_map.assign(sport="NHL"),
        nfl_map.assign(sport="NFL"),
    ], ignore_index=True)

    envcols = ["rest_between", "is_b2b", "games_in_4d", "games_in_4d_ge3", "is_road_b2b",
               "altitude_venue", "altitude_visitor", "tz_east_shift", "tz_east_ge2", "rest_diff",
               "team_spread", "team_win_p", "heavy_favorite", "heavy_underdog", "neutral_script"]
    # attach team to historical legs
    hist = fbq[fbq.is_forward == 0].copy()
    hist = hist.merge(maps, on=["sport", "gid", "player_key_n"], how="left")
    hist = hist.merge(sched[["sport", "gid", "team"] + envcols], on=["sport", "gid", "team"], how="left")
    print("historical team match", hist.groupby("sport").apply(lambda x: x.team.notna().mean()).round(4).to_dict(), flush=True)
    print("historical env match", hist.groupby("sport").apply(lambda x: x.rest_between.notna().mean()).round(4).to_dict(), flush=True)

    # ---------------- Forward (F3 Dec 2026) ----------------
    fwd = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    fwd = fwd[fwd.sport.isin(["NBA", "NHL", "NFL"])].copy()
    fwd = fwd[fwd.season == "2026-27-Dec"].copy()
    fwd["date"] = pd.to_datetime(fwd["date"], errors="coerce")
    md = fwd["date"].dt.strftime("%m-%d")
    fwd = fwd[~md.isin(["11-28", "11-29"])].copy()
    fwd["gid"] = fwd["gid"].astype(str)
    fwd["player_key_n"] = fwd["player_key"].map(norm_player)
    cl = pd.read_parquet(HERE / "corr_legs.parquet",
                         columns=["sport", "date", "game", "player_key", "market", "side",
                                  "line", "team", "opp"])
    cl["sport"] = cl["sport"].str.upper()
    cl["date"] = pd.to_datetime(cl["date"], errors="coerce")
    cl["gid"] = cl["game"].astype(str)
    cl["player_key_n"] = cl["player_key"].map(norm_player)
    cl["side"] = cl["side"].str.upper()
    cl["market"] = cl["market"].astype(str)
    team_map_fwd = cl[["sport", "gid", "player_key_n", "market", "side", "line", "team", "opp"]].drop_duplicates()
    fwd = fwd.merge(team_map_fwd, on=["sport", "gid", "player_key_n", "market", "side", "line"],
                    how="left")
    print("forward team match", fwd.groupby("sport").apply(lambda x: x.team.notna().mean()).round(4).to_dict(), flush=True)
    # forward schedule from forward gid team codes + NHL 2026-27 dataset games
    NHL_ALIAS = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL", "VG": "VGK"}
    NBA_ALIAS = {"UTA": "UTAH", "GSW": "GS", "NYK": "NY", "NOP": "NO", "SAS": "SA", "WAS": "WSH", "PHO": "PHX"}
    NHL_CODES = set(TZ["NHL"].keys())
    NBA_CODES = set(TZ["NBA"].keys())

    def parse_token(tok, sport):
        if sport == "NBA":
            if len(tok) == 6:
                a = NBA_ALIAS.get(tok[:3], tok[:3])
                b = NBA_ALIAS.get(tok[3:], tok[3:])
                if a in NBA_CODES and b in NBA_CODES:
                    return a, b
            return None, None
        for k in (2, 3):
            a, b = tok[:k], tok[k:]
            a2, b2 = NHL_ALIAS.get(a, a), NHL_ALIAS.get(b, b)
            if a2 in NHL_CODES and b2 in NHL_CODES:
                return a2, b2
        return None, None

    clf = cl[cl.sport.isin(["NBA", "NHL"])].copy()
    clf["tok"] = clf["gid"].str[7:]
    parsed = {}
    for tok in clf["tok"].dropna().unique():
        parsed[tok] = parse_token(tok, "NBA") if len(tok) == 6 and tok in "".join(clf[clf.sport == "NBA"].gid.str[7:].dropna().unique()[:0]) else None
    # explicit per-sport parse
    tok_cache = {"NBA": {}, "NHL": {}}
    for sp in ["NBA", "NHL"]:
        for tok in clf[clf.sport == sp]["tok"].dropna().unique():
            tok_cache[sp][tok] = parse_token(tok, sp)
    clf["gid_t1"] = [tok_cache[s].get(t, (None, None))[0] for s, t in zip(clf.sport, clf.tok)]
    clf["gid_t2"] = [tok_cache[s].get(t, (None, None))[1] for s, t in zip(clf.sport, clf.tok)]
    clf["date"] = pd.to_datetime(clf["date"], errors="coerce")
    # build forward game-team table from gid tokens
    gt_rows = []
    for sp in ["NBA", "NHL"]:
        z = clf[clf.sport == sp].drop_duplicates(["gid"])
        for _, r in z.iterrows():
            if pd.isna(r.gid_t1):
                continue
            gt_rows.append({"sport": sp, "gid": r.gid, "date": r.date, "team": r.gid_t1,
                            "opp": r.gid_t2, "home": 0.0})
            gt_rows.append({"sport": sp, "gid": r.gid, "date": r.date, "team": r.gid_t2,
                            "opp": r.gid_t1, "home": 1.0})
    gt = pd.DataFrame(gt_rows)
    # NHL supplement: all 2026-27 NHL games through Dec 2026 (dates/teams for rest continuity)
    h26 = nhl[(nhl.season == "2026-27") & (nhl.date <= pd.Timestamp("2026-12-31"))][
        ["gid", "date", "team", "opp", "home"]].drop_duplicates(["gid", "team"]).copy()
    h26["sport"] = "NHL"
    h26["gid"] = h26["gid"].astype(str)
    h26["date"] = pd.to_datetime(h26["date"], errors="coerce")
    # dedupe by date+team: prefer forward-gid rows
    gt["date_s"] = gt["date"].dt.strftime("%Y-%m-%d")
    h26["date_s"] = h26["date"].dt.strftime("%Y-%m-%d")
    have = set(zip(gt.sport, gt.date_s, gt.team))
    h26 = h26[~h26.apply(lambda r: ("NHL", r.date_s, r.team) in have, axis=1)]
    gt_all = pd.concat([gt[["sport", "gid", "date", "team", "opp", "home"]],
                        h26[["sport", "gid", "date", "team", "opp", "home"]]], ignore_index=True)
    fschedule = []
    for sp in ["NBA", "NHL"]:
        zg = gt_all[gt_all.sport == sp].copy()
        fschedule.append(schedule_features(zg, sp, "date", "team", "opp", "home").assign(sport=sp))
    fsch = pd.concat(fschedule, ignore_index=True)
    # team for forward rows: NBA use corr team; NHL parse from entity (gid team codes)
    fwd["gid_t1"] = [tok_cache[s].get(t, (None, None))[0] for s, t in zip(fwd.sport, fwd.gid.str[7:])]
    fwd["gid_t2"] = [tok_cache[s].get(t, (None, None))[1] for s, t in zip(fwd.sport, fwd.gid.str[7:])]
    is_nhl = fwd.sport == "NHL"
    # entity prefix uses short gid code; map back to dataset code
    inv_alias = {v: k for k, v in NHL_ALIAS.items()}
    # match entity by raw gid code (short) then convert
    def nhl_team_from_row(t1, t2, e):
        e = str(e)
        for c in (t1, t2):
            if pd.isna(c):
                continue
            c = str(c)
            short = inv_alias.get(c, c)
            if e.startswith(short):
                return c
        return np.nan
    team_nhl2 = [nhl_team_from_row(a, b, e) for a, b, e in zip(fwd.gid_t1, fwd.gid_t2, fwd.entity)]
    fwd["team"] = np.where(is_nhl, np.array(team_nhl2, dtype=object), fwd["team"].astype(object))
    # opp and home from gid (t1 away, t2 home)
    fwd["opp"] = np.where(fwd.team == fwd.gid_t1, fwd.gid_t2, fwd.gid_t1)
    fwd["home"] = (fwd.team == fwd.gid_t2).astype(float)
    fwd = fwd.merge(fsch[["sport", "gid", "team"] + envcols], on=["sport", "gid", "team"], how="left")
    print("forward env match", fwd.groupby("sport").apply(lambda x: x.rest_between.notna().mean()).round(4).to_dict(), flush=True)
    # forward has no pregame spread: leave script indicators NaN (set to 0 at model time)
    fwd["heavy_favorite"] = np.nan
    fwd["heavy_underdog"] = np.nan
    fwd["neutral_script"] = np.nan
    fwd["team_spread"] = np.nan
    fwd["team_win_p"] = np.nan
    fwd["is_forward"] = 1
    fwd["env_gid"] = fwd["gid"]
    fwd["season"] = "2026-27-Dec"

    cols = ["sport", "season", "date", "gid", "player_key", "entity", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source", "is_forward",
            "team", "opp", "home", "rest_between", "is_b2b", "games_in_4d",
            "games_in_4d_ge3", "is_road_b2b", "altitude_venue", "altitude_visitor",
            "tz_east_shift", "tz_east_ge2", "rest_diff", "team_spread", "team_win_p",
            "heavy_favorite", "heavy_underdog", "neutral_script"]
    for c in cols:
        if c not in hist.columns:
            hist[c] = np.nan
        if c not in fwd.columns:
            fwd[c] = np.nan
    panel = pd.concat([hist[cols], fwd[cols]], ignore_index=True)
    panel["gid"] = panel["gid"].astype(str)
    panel["date_s"] = pd.to_datetime(panel["date"]).dt.strftime("%Y-%m-%d")
    panel.to_parquet(WORK / "panel.parquet", index=False)
    print("panel rows", len(panel), panel.groupby(["sport", "season"]).size().to_dict(), flush=True)
    print("saved", WORK / "panel.parquet", flush=True)


if __name__ == "__main__":
    main()
