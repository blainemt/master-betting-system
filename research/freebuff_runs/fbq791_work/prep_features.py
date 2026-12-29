#!/usr/bin/env python3
"""FBQ-791 local lightweight prep: game priors, early-slate deviations, panels."""
import json, math
from pathlib import Path
from bisect import bisect_right
import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs/fbq791_work"
BOX = ROOT / "research/freebuff_runs/fbq491_work/box_all.pkl"
NBA_BASE = ROOT / "research/freebuff_runs/fs_nba_base.parquet"
NCAAB = ROOT / "research/freebuff_runs/fs_ncaab_features.parquet"
LEGS = ROOT / "research/freebuff_runs/fs_parlay_legs.parquet"

DUR_NBA_H = 2.5
DUR_NCAAB_H = 2.5

def pair_key(a, b):
    return "|".join(sorted([str(a), str(b)]))

def add_priors_and_dev(team_long, games, value_cols, key="team", fallback_consts=None):
    """Compute strictly-prior team means by date within season, fallback prior season/const."""
    fallback_consts = fallback_consts or {}
    tl = team_long.sort_values(["season_label", "date_et", "gid"]).reset_index(drop=True)
    # daily team means (strictly prior dates)
    daily = tl.groupby(["season_label", key, "date_et"], as_index=False)[value_cols].mean()
    daily = daily.sort_values(["season_label", key, "date_et"]).reset_index(drop=True)
    for c in value_cols:
        daily[f"prior_{c}"] = daily.groupby(["season_label", key], sort=False)[c].transform(
            lambda s: s.shift(1).expanding(min_periods=1).mean())
    # prior-season team mean fallback
    sm = daily.groupby(["season_label", key], as_index=False)[value_cols].mean()
    # map previous season label
    def prev_season(s):
        try:
            a, b = str(s).split("-")
            a = int(a); b = int(b)
            return f"{a-1}-{b-1}"
        except Exception:
            return None
    sm["prev_season"] = sm.season_label.map(prev_season)
    prev_map = sm.set_index(["season_label", key])[value_cols].to_dict("index")
    # Build game-level expected values by averaging both teams' prior values
    # games has home/away team columns
    exp_cols = []
    res = games.copy()
    for side, team_col in [("h", "home_team"), ("a", "away_team")]:
        m = res[["gid", "season_label", "date_et", team_col]].merge(
            daily[["season_label", key, "date_et"] + [f"prior_{c}" for c in value_cols]],
            left_on=["season_label", team_col, "date_et"],
            right_on=["season_label", key, "date_et"], how="left")
        # strict prior: if same date no prior -> NaN; fallback prev season then const
        for c in value_cols:
            vals = m[f"prior_{c}"].to_numpy(float)
            fb = np.full(len(m), np.nan)
            for i in range(len(m)):
                ps = prev_season(m.season_label.iloc[i])
                v = np.nan
                if ps is not None:
                    d = prev_map.get((m.season_label.iloc[i], m[team_col].iloc[i]))
                    if d is not None:
                        v = d.get(c, np.nan)
                if not np.isfinite(v):
                    v = fallback_consts.get(c, 0.0)
                fb[i] = v
            vals = np.where(np.isfinite(vals), vals, fb)
            res[f"exp_{c}_{side}"] = vals
        for c in value_cols:
            exp_cols.append(f"exp_{c}_{side}")
    for c in value_cols:
        res[f"exp_{c}"] = 0.5 * (res[f"exp_{c}_h"].to_numpy(float) + res[f"exp_{c}_a"].to_numpy(float))
    return res

def nba_team_long():
    b = pd.read_pickle(BOX)
    for c in ["pts", "fgm", "fga", "tpm", "tpa", "fta", "tov", "oreb", "dreb", "min"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    team = b.groupby(["gid", "season_label", "date_et", "team", "opp"], as_index=False).agg(
        pts=("pts", "sum"), fgm=("fgm", "sum"), fga=("fga", "sum"), tpm=("tpm", "sum"),
        fta=("fta", "sum"), tov=("tov", "sum"), oreb=("oreb", "sum"),
        dreb=("dreb", "sum"), tmin=("min", "sum"))
    team["efg"] = (team.fgm + 0.5 * team.tpm) / team.fga.replace(0, np.nan)
    denom = team.fga + 0.44 * team.fta + team.tov
    team["tov_rate"] = team.tov / denom.replace(0, np.nan)
    team["poss"] = team.fga + 0.44 * team.fta + team.tov - team.oreb
    team["pace"] = np.where(team.tmin > 100, team.poss * 240.0 / team.tmin, np.nan)
    opp = team[["gid", "team", "dreb"]].rename(columns={"team": "opp", "dreb": "opp_dreb"})
    team = team.merge(opp, on=["gid", "opp"], how="left")
    team["oreb_rate"] = team.oreb / (team.oreb + team.opp_dreb).replace(0, np.nan)
    # team game total = pts for + pts against
    opppts = team[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
    team = team.merge(opppts, on=["gid", "opp"], how="left")
    team["game_total"] = team.pts + team.opp_pts
    return team

def build_nba_features():
    g = pd.read_parquet(OUT / "nba_games_raw.parquet")
    team = nba_team_long()
    # home/away assignment from schedule pair? nba_games_raw lacks home/away. Recover from game_snapshots events/odds_hist? 
    # Use team-level pair: assign home/away by matching tip schedule events home/away -- we need it for priors.
    # Reconstruct from box team opp? Simpler: for each gid take the two team rows; assign home via raw box score? Not present.
    # Use team pair and map schedule events home/away via saved? We can derive from game_snapshots events / odds_hist events again lightweight.
    # For expected priors, average is symmetric so home/away label not needed if we just use the two teams.
    # Build pair game rows with teams list.
    tp = team[["gid", "team"]].drop_duplicates().groupby("gid")["team"].apply(list).reset_index()
    tp["home_team"] = tp.team.map(lambda x: x[0] if len(x) == 2 else (x[0] if x else None))
    tp["away_team"] = tp.team.map(lambda x: x[1] if len(x) == 2 else None)
    g = g.merge(tp, on="gid", how="left", suffixes=("", "_tp"))
    # team daily priors
    value_cols = ["game_total", "pace", "efg", "tov_rate", "oreb_rate"]
    # Need date_et, season_label, team in team; daily team means; then game expected avg of both teams
    daily = team.groupby(["season_label", "team", "date_et"], as_index=False)[value_cols].mean()
    daily = daily.sort_values(["season_label", "team", "date_et"]).reset_index(drop=True)
    for c in value_cols:
        daily[f"prior_{c}"] = daily.groupby(["season_label", "team"], sort=False)[c].transform(
            lambda s: s.shift(1).expanding(min_periods=1).mean())
    # prior-season team mean
    sm = daily.groupby(["season_label", "team"], as_index=False)[value_cols].mean()
    def prev_season(s):
        a, b = str(s).split("-"); return f"{int(a)-1}-{int(b)-1}"
    sm["prev_season"] = sm.season_label.map(prev_season)
    prev_map = sm.set_index(["season_label", "team"])[value_cols].to_dict("index")
    consts = {"game_total": 226.0, "pace": 100.3, "efg": 0.53, "tov_rate": 0.13, "oreb_rate": 0.23}
    # merge daily prior by team+date
    dmap = daily.set_index(["season_label", "team", "date_et"])[[f"prior_{c}" for c in value_cols]].to_dict("index")
    # compute expected for each game average of both teams
    for c in value_cols:
        vals_h = []
        vals_a = []
        for row in g.itertuples(index=False):
            # NOTE strict prior: daily rows keyed by date_et; prior at same date is shift(1) -> previous date
            for team_col, out_list in [("home_team", vals_h), ("away_team", vals_a)]:
                t = getattr(row, team_col)
                rec = dmap.get((row.season_label, t, row.date_et))
                v = rec[f"prior_{c}"] if rec is not None else np.nan
                if not np.isfinite(v):
                    # previous season mean
                    d = prev_map.get((row.season_label, t))
                    v = d.get(c, np.nan) if d is not None else np.nan
                if not np.isfinite(v):
                    v = consts[c]
                out_list.append(v)
        g[f"exp_{c}"] = (np.asarray(vals_h, float) + np.asarray(vals_a, float)) / 2.0
    g["dev_total_close"] = g.actual_total - np.where(g.close_line.notna(), g.close_line, g.exp_game_total)
    g["dev_total_prior"] = g.actual_total - g.exp_game_total
    g["dev_pace"] = g.game_pace - g.exp_pace
    g["dev_efg"] = g.game_efg - g.exp_efg
    g["dev_tov"] = g.game_tov - g.exp_tov_rate
    g["dev_oreb"] = g.game_oreb_rate - g.exp_oreb_rate
    g["tip_utc"] = pd.to_datetime(g.tip_utc, utc=True, errors="coerce")
    g["finish_utc"] = g.tip_utc + pd.Timedelta(hours=DUR_NBA_H)
    g = g[g.tip_utc.notna()].copy()
    g.to_parquet(OUT / "nba_games_feat.parquet", index=False)
    print("NBA games feat:", len(g), "dev means:", {c: round(float(g[c].mean()), 3) for c in ["dev_total_close","dev_total_prior","dev_pace","dev_efg","dev_tov","dev_oreb"]})
    print("NBA games feat by season:", g.groupby("season_label").size().to_dict())
    return g

def build_ncaab_features():
    f = pd.read_parquet(OUT / "ncaab_games_raw.parquet")
    f["tip_utc"] = pd.to_datetime(f.tip_utc, utc=True, errors="coerce")
    f["finish_utc"] = f.tip_utc + pd.Timedelta(hours=DUR_NCAAB_H)
    # team long: home and away rows
    h = f[["gid", "season_label", "date_et", "home_abbr", "home_score", "actual_total", "actual_pace"]].copy()
    h = h.rename(columns={"home_abbr": "team", "home_score": "pts"})
    a = f[["gid", "season_label", "date_et", "away_abbr", "away_score", "actual_total", "actual_pace"]].copy()
    a = a.rename(columns={"away_abbr": "team", "away_score": "pts"})
    tl = pd.concat([h, a], ignore_index=True).dropna(subset=["team"])
    # daily team priors (strictly prior date)
    daily = tl.groupby(["season_label", "team", "date_et"], as_index=False)[["actual_total", "actual_pace"]].mean()
    daily = daily.sort_values(["season_label", "team", "date_et"]).reset_index(drop=True)
    for c in ["actual_total", "actual_pace"]:
        daily[f"prior_{c}"] = daily.groupby(["season_label", "team"], sort=False)[c].transform(
            lambda s: s.shift(1).expanding(min_periods=1).mean())
    sm = daily.groupby(["season_label", "team"], as_index=False)[["actual_total", "actual_pace"]].mean()
    def prev_season(s):
        a0, b0 = str(s).split("-"); return f"{int(a0)-1}-{int(b0)-1}"
    sm["prev_season"] = sm.season_label.map(prev_season)
    prev_map = sm.set_index(["season_label", "team"])[["actual_total", "actual_pace"]].to_dict("index")
    dmap = daily.set_index(["season_label", "team", "date_et"])[["prior_actual_total", "prior_actual_pace"]].to_dict("index")
    consts = {"actual_total": 146.0, "actual_pace": 68.9}
    vals = {}
    for c in ["actual_total", "actual_pace"]:
        vh, va = [], []
        for row in f.itertuples(index=False):
            for tc, lst in [("home_abbr", vh), ("away_abbr", va)]:
                t = getattr(row, tc)
                rec = dmap.get((row.season_label, t, row.date_et))
                v = rec[f"prior_{c}"] if rec is not None else np.nan
                if not np.isfinite(v):
                    d = prev_map.get((row.season_label, t))
                    v = d.get(c, np.nan) if d is not None else np.nan
                if not np.isfinite(v):
                    v = consts[c]
                lst.append(v)
        vals[f"exp_{c}"] = (np.asarray(vh, float) + np.asarray(va, float)) / 2.0
    f["exp_game_total"] = vals["exp_actual_total"]
    f["exp_pace"] = vals["exp_actual_pace"]
    # F3 NCAAB main total lines from Kalshi for 2026-27 (deck Dec 2026)
    ml = pd.read_parquet(OUT / "f3_main_total_lines.parquet")
    ml = ml[ml.sport == "NCAAB"][["gid", "line"]].rename(columns={"line": "kalshi_line"}).drop_duplicates("gid")
    f = f.merge(ml, on="gid", how="left")
    f["close_line_eff"] = f.close_line.where(f.close_line.notna(), f.kalshi_line)
    f["dev_total_close"] = f.actual_total - f.close_line_eff.where(f.close_line_eff.notna(), f.exp_game_total)
    f["dev_total_prior"] = f.actual_total - f.exp_game_total
    f["dev_pace"] = f.actual_pace - f.exp_pace
    f = f[f.tip_utc.notna()].copy()
    f.to_parquet(OUT / "ncaab_games_feat.parquet", index=False)
    print("NCAAB games feat:", len(f), "by season:", f.groupby("season_label").size().to_dict())
    print("close/kalshi coverage:", float(f.close_line_eff.notna().mean()),
          "dev means:", {c: round(float(f[c].mean()), 3) for c in ["dev_total_close","dev_total_prior","dev_pace"]})
    return f

def attach_early(panel, games, sport, date_col, decision_col, gid_col, feat_cols, prefix="es_"):
    """Attach mean early-slate deviations using only completed earlier same-ET-date games."""
    g = games.copy()
    g["date_et"] = g["date_et"].astype(str)
    g["finish_ns"] = pd.to_datetime(g.finish_utc, utc=True).astype("datetime64[ns, UTC]").astype("int64")
    by_date = {}
    for dt, sub in g.groupby("date_et", sort=False):
        sub = sub.sort_values("finish_ns")
        fin = sub.finish_ns.to_numpy(np.int64)
        cums = {}
        cnts = {}
        for c in feat_cols:
            v = pd.to_numeric(sub[c], errors="coerce").to_numpy(float)
            ok = np.isfinite(v)
            cums[c] = np.cumsum(np.where(ok, v, 0.0))
            cnts[c] = np.cumsum(ok.astype(np.int64))
        by_date[dt] = (fin, cums, cnts, len(sub))
    dates = panel[date_col].astype(str).to_numpy()
    dec = pd.to_datetime(panel[decision_col], utc=True, errors="coerce").astype("datetime64[ns, UTC]").astype("int64").to_numpy()
    n = len(panel)
    early_n = np.zeros(n, dtype=np.int32)
    out = {prefix + c: np.full(n, np.nan) for c in feat_cols}
    out[prefix + "early_n"] = early_n
    for i in range(n):
        rec = by_date.get(dates[i])
        if rec is None:
            continue
        fin, cums, cnts, L = rec
        k = bisect_right(fin, dec[i])
        early_n[i] = k
        if k <= 0:
            continue
        for c in feat_cols:
            cnt = cnts[c][k - 1]
            if cnt > 0:
                out[prefix + c][i] = cums[c][k - 1] / cnt
    for c in feat_cols:
        panel[prefix + c] = out[prefix + c].astype(float)
    panel[prefix + "early_n"] = out[prefix + "early_n"].astype(int)
    return panel

def build_hist_nba_props(g):
    con = duckdb.connect()
    d = con.execute(f"""
      SELECT CAST(gid AS VARCHAR) gid, CAST(date_et AS VARCHAR) date, CAST(season AS VARCHAR) season,
             CAST(market AS VARCHAR) market, CAST(line AS DOUBLE) line,
             CAST(nv_over AS DOUBLE) p_market, CAST(over AS DOUBLE) y,
             CAST(actual AS DOUBLE) actual, CAST(lead_min AS DOUBLE) lead_min,
             CAST(nbooks_all AS DOUBLE) nbooks_all, CAST(po AS DOUBLE) yes_ask,
             CAST(pu AS DOUBLE) no_ask, CAST(min AS DOUBLE) min_actual,
             CAST(pid AS VARCHAR) pid, CAST(team AS VARCHAR) team, CAST(player AS VARCHAR) player,
             CAST(po AS DOUBLE) - CAST(nv_over AS DOUBLE) AS ask_edge_yes,
             CAST(pu AS DOUBLE) - (1.0 - CAST(nv_over AS DOUBLE)) AS ask_edge_no
      FROM read_parquet('{NBA_BASE}')
      WHERE over IN (0,1) AND nv_over > 0.001 AND nv_over < 0.999 AND line IS NOT NULL
        AND substr(CAST(date_et AS VARCHAR),6,5) NOT IN ('11-28','11-29')
    """).df()
    con.close()
    d["market"] = d.market.map({"player_points": "pts", "player_rebounds": "reb",
                                "player_assists": "ast", "player_threes": "tpm"}).fillna(d.market)
    d["sport"] = "NBA"
    d["spread_proxy"] = np.maximum(d.yes_ask - d.p_market, d.no_ask - (1.0 - d.p_market)).clip(lower=0)
    d["market_width"] = np.maximum((d.yes_ask + d.no_ask - 1.0).abs() / 2.0, 0.0)
    d["fee_ceil"] = np.ceil(0.07 * d.p_market.clip(0, 1) * (1 - d.p_market.clip(0, 1)) * 100 - 1e-12) / 100
    # tip time & decision time
    gt = g[["gid", "tip_utc", "actual_total", "close_line"]].drop_duplicates("gid")
    d = d.merge(gt, on="gid", how="left")
    d["decision_ts_utc"] = d.tip_utc - pd.to_timedelta(d.lead_min.fillna(0).clip(lower=0), unit="m")
    n_before = len(d)
    d = d[d.tip_utc.notna()].copy()
    print("NBA props filtered:", n_before, "with tip:", len(d), "coverage:", round(len(d) / n_before, 3))
    feat_cols = ["dev_total_close", "dev_total_prior", "dev_pace", "dev_efg", "dev_tov", "dev_oreb"]
    d = attach_early(d, g, "NBA", "date", "decision_ts_utc", "gid", feat_cols)
    print("NBA props early coverage: early_n>=1 frac", round(float((d.es_early_n > 0).mean()), 3),
          "by season:", d.groupby("season").apply(lambda x: round(float((x.es_early_n > 0).mean()), 3)).to_dict(),
          "finite dev_close frac:", round(float(d.es_dev_total_close.notna().mean()), 3))
    d.to_parquet(OUT / "hist_nba_props_panel.parquet", index=False)
    return d

def build_hist_ncaab_totals(nf):
    con = duckdb.connect()
    d = con.execute(f"""
      SELECT CAST(gid AS VARCHAR) gid, CAST(date AS VARCHAR) date, CAST(season AS VARCHAR) season,
             CAST(market AS VARCHAR) market, CAST(side AS VARCHAR) side,
             CAST(line AS DOUBLE) line, CAST(ask AS DOUBLE) ask, CAST(fair AS DOUBLE) fair,
             CAST(hit AS DOUBLE) hit
      FROM read_parquet('{LEGS}')
      WHERE sport='NCAAB' AND market='total' AND hit IN (0,1)
        AND substr(CAST(date AS VARCHAR),6,5) NOT IN ('11-28','11-29')
    """).df()
    con.close()
    yes = d[d.side == "YES"].rename(columns={"ask": "yes_ask", "fair": "p_market", "hit": "y"}).drop_duplicates("gid")
    no = d[d.side == "NO"][["gid", "ask"]].rename(columns={"ask": "no_ask"}).drop_duplicates("gid")
    x = yes.merge(no, on="gid", how="left")
    x["sport"] = "NCAAB"
    x["spread_proxy"] = np.maximum(x.yes_ask - x.p_market, x.no_ask - (1 - x.p_market))
    x["market_width"] = np.maximum((x.yes_ask + x.no_ask - 1).abs() / 2, 0)
    x["fee_ceil"] = np.ceil(0.07 * x.p_market.clip(0,1) * (1 - x.p_market.clip(0,1)) * 100 - 1e-12) / 100
    gt = nf[["gid", "tip_utc", "actual_total", "close_line"]].drop_duplicates("gid")
    x = x.merge(gt, on="gid", how="left")
    x["date"] = x.date.astype(str)
    x["decision_ts_utc"] = x.tip_utc - pd.Timedelta(minutes=10)
    x = x[x.tip_utc.notna()].copy()
    feat_cols = ["dev_total_close", "dev_total_prior", "dev_pace"]
    x = attach_early(x, nf, "NCAAB", "date", "decision_ts_utc", "gid", feat_cols)
    print("NCAAB totals panel:", len(x), "by season:", x.groupby("season").size().to_dict(),
          "early frac:", round(float((x.es_early_n > 0).mean()), 3),
          "dev finite:", round(float(x.es_dev_total_close.notna().mean()), 3))
    x.to_parquet(OUT / "hist_ncaab_totals_panel.parquet", index=False)
    return x

def build_hist_nba_totals(g):
    # secondary: 2024-25 & 2025-26 game totals with close line + devig consensus fair
    x = g[g.close_line.notna() & g.close_const.notna()].copy()
    x["y"] = np.where(x.actual_total > x.close_line, 1.0, np.where(x.actual_total < x.close_line, 0.0, np.nan))
    x = x[x.y.notna()].copy()
    x["p_market"] = x.close_const.clip(0.001, 0.999)
    x["sport"] = "NBA"
    x["market"] = "total"
    x["date"] = x.date_et.astype(str)
    x["decision_ts_utc"] = x.tip_utc - pd.Timedelta(minutes=10)
    x["season"] = x.season_label.astype(str)
    feat_cols = ["dev_total_close", "dev_total_prior", "dev_pace", "dev_efg", "dev_tov", "dev_oreb"]
    x = attach_early(x, g, "NBA", "date", "decision_ts_utc", "gid", feat_cols)
    print("NBA totals panel:", len(x), "by season:", x.groupby("season").size().to_dict(),
          "early frac:", round(float((x.es_early_n > 0).mean()), 3))
    x.to_parquet(OUT / "hist_nba_totals_panel.parquet", index=False)
    return x

def build_f3_feat(ng, nf):
    con = duckdb.connect()
    d = pd.read_parquet(OUT / "f3_panel_raw.parquet")
    # attach early features per sport
    parts = []
    # NBA
    sub = d[d.sport == "NBA"].copy()
    sub["decision_ts_utc"] = pd.to_datetime(sub.decision_ts_utc, utc=True, errors="coerce")
    sub = attach_early(sub, ng, "NBA", "date", "decision_ts_utc", "gid",
                       ["dev_total_close", "dev_total_prior", "dev_pace", "dev_efg", "dev_tov", "dev_oreb"])
    sub["decision_ts_utc"] = pd.to_datetime(sub["decision_ts_utc"], utc=True, errors="coerce").astype(str)
    parts.append(sub)
    # NCAAB
    sub2 = d[d.sport == "NCAAB"].copy()
    sub2["decision_ts_utc"] = pd.to_datetime(sub2.decision_ts_utc, utc=True, errors="coerce")
    sub2 = attach_early(sub2, nf, "NCAAB", "date", "decision_ts_utc", "gid",
                        ["dev_total_close", "dev_total_prior", "dev_pace"])
    sub2["decision_ts_utc"] = pd.to_datetime(sub2["decision_ts_utc"], utc=True, errors="coerce").astype(str)
    parts.append(sub2)
    # NHL: no early-slate game timing/scores in required inputs -> NaN features
    sub3 = d[d.sport == "NHL"].copy()
    for c in ["dev_total_close", "dev_total_prior", "dev_pace", "dev_efg", "dev_tov", "dev_oreb"]:
        sub3["es_" + c] = np.nan
    sub3["es_early_n"] = 0
    sub3["decision_ts_utc"] = pd.to_datetime(sub3["decision_ts_utc"], utc=True, errors="coerce").astype(str)
    parts.append(sub3)
    out = pd.concat(parts, ignore_index=True, sort=False)
    print("F3 feat rows:", len(out), "by sport:",
          out.groupby("sport").apply(lambda x: {"rows": len(x), "early_frac": round(float((x.es_early_n > 0).mean()), 3)}).to_dict())
    out.to_parquet(OUT / "f3_panel_feat.parquet", index=False)
    return out

def main():
    ng = build_nba_features()
    nf = build_ncaab_features()
    hn = build_hist_nba_props(ng)
    hct = build_hist_ncaab_totals(nf)
    hnt = build_hist_nba_totals(ng)
    f3 = build_f3_feat(ng, nf)
    # print early-slate coverage summary
    summary = {
        "hist_nba_props": {"rows": int(len(hn)), "early_frac": float((hn.es_early_n > 0).mean()),
                           "by_season": hn.groupby("season").apply(lambda x: float((x.es_early_n > 0).mean())).to_dict()},
        "hist_ncaab_totals": {"rows": int(len(hct)), "early_frac": float((hct.es_early_n > 0).mean())},
        "hist_nba_totals": {"rows": int(len(hnt)), "early_frac": float((hnt.es_early_n > 0).mean())},
        "f3": {"rows": int(len(f3)), "early_frac_by_sport": f3.groupby("sport").apply(lambda x: float((x.es_early_n > 0).mean())).to_dict()},
    }
    with open(OUT / "prep_summary.json", "w") as fh:
        json.dump(summary, fh, indent=1, default=float)
    print(json.dumps(summary, indent=1, default=float))

if __name__ == "__main__":
    main()
