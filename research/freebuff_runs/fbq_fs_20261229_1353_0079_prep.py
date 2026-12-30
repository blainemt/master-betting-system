#!/usr/bin/env python3
"""FBQ-FS-20261229-1353-0079 prep: build compact panels for NHL empty-net / goalie-pull timing study.

READ-ONLY derived inputs only. No SQLite/database opens, no network, no bets, no live code edits.
Writes only under research/freebuff_runs/fbq_fs_20261229_1353_0079_work/inputs/.
All data filtered to date <= 2026-12-26 (ET slate dates).
"""
from __future__ import annotations

import glob
import json
import os
import re
import time
import unicodedata
from pathlib import Path
from collections import defaultdict

import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
FB = ROOT / "research/freebuff_runs"
WORK = FB / "fbq_fs_20261229_1353_0079_work"
INP = WORK / "inputs"
INP.mkdir(parents=True, exist_ok=True)
T0 = time.time()
CUTOFF = "2026-12-26"


def log(msg):
    print(f"[prep {time.time() - T0:6.1f}s] {msg}", flush=True)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z]", "", s.lower())


# --------------------------------------------------------------------------- 0. box scores / schedule
log("reading nhl_box box scores")
box_schedule = []
box_players = []
box_files = sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json")))
for f in box_files:
    d = json.load(open(f))
    st = d.get("startTimeUTC")
    if not st:
        continue
    et_date = pd.Timestamp(st).tz_convert("America/New_York").strftime("%Y-%m-%d")
    if et_date > CUTOFF:
        continue
    gid = str(d["id"])
    home = d["homeTeam"]["abbrev"]
    away = d["awayTeam"]["abbrev"]
    box_schedule.append({
        "gid": gid, "date_et": et_date, "start_utc": st, "gameDate_et": str(d.get("gameDate")),
        "home": home, "away": away,
        "home_score": int(d["homeTeam"]["score"]), "away_score": int(d["awayTeam"]["score"]),
        "total": int(d["homeTeam"]["score"]) + int(d["awayTeam"]["score"]),
    })
    n_pl = 0
    for side, team in [("awayTeam", away), ("homeTeam", home)]:
        pgs = d["playerByGameStats"][side]
        for grp in ("forwards", "defense"):
            for p in pgs.get(grp, []):
                n_pl += 1
                box_players.append({
                    "gid": gid, "date_et": et_date, "team": team, "pid": str(p.get("playerId")),
                    "sweater": str(p.get("sweaterNumber")), "name": p.get("name", {}).get("default", ""),
                    "points": p.get("points"), "goals": p.get("goals"), "assists": p.get("assists"),
                })
box_schedule = pd.DataFrame(box_schedule).drop_duplicates("gid")
box_players = pd.DataFrame(box_players)
box_complete = box_players.groupby("gid").size()
complete_gids = set(box_complete[box_complete >= 30].index)
box_players = box_players[box_players.gid.isin(complete_gids)].copy()
box_schedule["box_complete"] = box_schedule.gid.isin(complete_gids)
log(f"box schedule {box_schedule.shape} [{box_schedule.date_et.min()}..{box_schedule.date_et.max()}] complete_gids={len(complete_gids)} box_players={box_players.shape}")

# ET date check: gameDate vs America/New_York(startTimeUTC)
et_mismatch_box = int((box_schedule.gameDate_et != box_schedule.date_et).sum())
log(f"box ET date vs gameDate mismatches: {et_mismatch_box} of {len(box_schedule)}")

# --------------------------------------------------------------------------- 1. PBP team games + coach timeline
log("reading PBP team games and coach timeline")
pbp = pd.read_parquet(FB / "fbq_fs_20261228_0809_0007_v4_work/bundle/pbp_team_games.parquet")
pbp["date"] = pbp["date"].astype(str)
pbp = pbp[pbp["date"] <= CUTOFF].drop_duplicates(["gid", "team"]).copy()
for c in ["pulled_p3", "pull_down2", "trail_p3", "trail2_p3", "en_for", "en_against", "close_t3",
          "first_pull_rem_s", "first_pull_margin", "n_pulls"]:
    if c in pbp.columns:
        pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
pbp["first_pull_rem_s"] = pbp["first_pull_rem_s"].clip(lower=0, upper=1200)

coach_doc = json.load(open(FB / "fbq_ac1228_4_work/inputs/coach_timeline.json"))
COACH = defaultdict(list)
for e in coach_doc["entries"]:
    COACH[e["team"]].append((e["start"], e["end"], e["coach"]))
for t in COACH:
    COACH[t].sort()


def coach_for(team, date):
    for s, e, c in COACH.get(str(team), []):
        if s <= date <= e:
            return c
    return None


# validate PBP date against box ET date where overlapping
pbp_chk = pbp.merge(box_schedule[["gid", "date_et"]], on="gid", how="left")
pbp_date_mismatch = int((pbp_chk.date_et.notna() & (pbp_chk.date != pbp_chk.date_et)).sum())
log(f"pbp team-games {pbp.shape} dates {pbp.date.min()}..{pbp.date.max()} games={pbp.gid.nunique()} "
    f"coach_na={pbp.coach.isna().sum()} date_mismatch_vs_box={pbp_date_mismatch} "
    f"pull_rate={pbp.pulled_p3.mean():.3f} mean_first_pull_rem_pulled={pbp.loc[pbp.pulled_p3==1,'first_pull_rem_s'].mean():.1f}")

pbp.to_parquet(INP / "pbp_team_games.parquet", index=False)

# --------------------------------------------------------------------------- 2. nhl_feat / nhl_outcomes
log("reading ext007 nhl_feat + nhl_outcomes")
FEAT_COLS = [
    "date_et", "gid", "pid", "season", "team", "opp", "home",
    "pull_secs", "opp_pull_secs", "en_gf", "en_ga", "comeback", "close_tot", "close_p_ml",
    "opp_close_tot", "opp_close_p_ml",
    "rest", "b2b", "three_in_four", "backup", "goalie_b2b", "pdo10", "sh10",
    "ppg_for", "ppg_against", "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10",
    "opp_en_gf", "opp_en_ga",
    "point_rate60_prior", "point_rate60_prior3", "toi_prior", "toi_prior3",
    "pp_share_prior", "pp_share_prior3", "pp_unit_share_prior", "shifts_prior",
    "pos_D", "n_prior", "player_rest", "goal_rate60_prior", "assist_rate60_prior",
    "sog_rate60_prior", "custom_empty_net_pull_boost",
]
import pyarrow.parquet as pq
avail = set(pq.ParquetFile(FB / "ext007_work/nhl_feat.parquet").schema_arrow.names)
feat_cols = [c for c in FEAT_COLS if c in avail]
mf = pq.read_table(FB / "ext007_work/nhl_feat.parquet", columns=feat_cols).to_pandas()
mf["date_et"] = mf["date_et"].astype(str)
mf["gid"] = mf["gid"].astype(str)
mf["pid"] = mf["pid"].astype(str)
mf = mf[mf["date_et"] <= CUTOFF].copy()
outcomes = pd.read_parquet(FB / "ext007_work/nhl_outcomes.parquet")
outcomes["gid"] = outcomes["gid"].astype(str)
outcomes["pid"] = outcomes["pid"].astype(str)
outcomes["date_et"] = outcomes["date_et"].astype(str)
outcomes = outcomes[outcomes["date_et"] <= CUTOFF].copy()
log(f"nhl_feat {mf.shape} dates {mf.date_et.min()}..{mf.date_et.max()} games={mf.gid.nunique()}; "
    f"outcomes {outcomes.shape} dates {outcomes.date_et.min()}..{outcomes.date_et.max()} games={outcomes.gid.nunique()}")

# team-game actual goals from outcomes
og = outcomes.groupby(["gid", "team"], as_index=False)["y_goals"].sum().rename(columns={"y_goals": "actual_gf"})
tg = mf.drop_duplicates(["gid", "team"]).copy()
# keep one feature row per team-game (all repeated across player rows)
TEAM_FEATS = [c for c in feat_cols if c not in ("pid", "point_rate60_prior", "point_rate60_prior3", "toi_prior",
              "toi_prior3", "pp_share_prior", "pp_share_prior3", "pp_unit_share_prior", "shifts_prior",
              "pos_D", "n_prior", "player_rest", "goal_rate60_prior", "assist_rate60_prior",
              "sog_rate60_prior", "custom_empty_net_pull_boost")]
tg = tg[["date_et", "gid", "season", "team", "opp", "home"] + [c for c in TEAM_FEATS if c not in ("date_et", "gid", "season", "team", "opp", "home")]].copy()
tg = tg.merge(og, on=["gid", "team"], how="left")
# attach opponent's actual gf -> ga
opp_g = og.rename(columns={"team": "opp", "actual_gf": "actual_ga"})
tg = tg.merge(opp_g, on=["gid", "opp"], how="left")
log(f"team-games from nhl_feat {tg.shape} missing_gf={tg.actual_gf.isna().sum()}")

# actual total consistency vs box for overlapping games
tg_home = tg[tg.home == 1][["gid", "date_et", "team", "opp", "actual_gf", "actual_ga"]].rename(
    columns={"team": "home", "opp": "away", "actual_gf": "home_goals", "actual_ga": "away_goals"})
tg_home["tot_outcomes"] = tg_home["home_goals"] + tg_home["away_goals"]
chk = tg_home.merge(box_schedule[["gid", "home", "away", "total"]], on="gid", how="inner")
tot_mismatch = int((chk.tot_outcomes != chk.total).sum())
log(f"outcomes total vs box total overlap={len(chk)} mismatches={tot_mismatch}")

# --------------------------------------------------------------------------- 3. append box games after nhl_feat coverage
missing_box_gids = sorted(set(box_schedule.gid) - set(tg.gid))
log(f"box games missing from nhl_feat: {len(missing_box_gids)} dates={box_schedule[box_schedule.gid.isin(missing_box_gids)].date_et.unique().tolist()}")
history_cols = [c for c in tg.columns if c not in ("gid", "date_et", "season", "team", "opp", "home", "actual_gf", "actual_ga")]
extra_rows = []
for gid in missing_box_gids:
    b = box_schedule[box_schedule.gid == gid].iloc[0]
    if pd.isna(b.get('home_score', np.nan)) or pd.isna(b.get('away_score', np.nan)):
        continue
    for team, opp, is_home, gf, ga in [
        (b.home, b.away, 1, b.home_score, b.away_score),
        (b.away, b.home, 0, b.away_score, b.home_score),
    ]:
        hist = tg[(tg.team == team) & (tg.date_et < b.date_et)].sort_values("date_et")
        row = {"date_et": b.date_et, "gid": gid, "season": "2026-27", "team": team, "opp": opp, "home": is_home,
               "actual_gf": gf, "actual_ga": ga}
        if len(hist):
            last = hist.iloc[-1]
            for c in history_cols:
                row[c] = last[c]
        else:
            for c in history_cols:
                row[c] = np.nan
        # close lines not present in nhl_feat for appended games -> NaN
        extra_rows.append(row)
if extra_rows:
    extra_df = pd.DataFrame(extra_rows).reindex(columns=tg.columns)
    tg = pd.concat([tg, extra_df], ignore_index=True)
log(f"team-games after append {tg.shape}")

# --------------------------------------------------------------------------- 4. causal coach/team priors from PBP
log("building strictly-prior coach/team priors from PBP")


def build_cum(group_col, df):
    d = df.copy()
    d[group_col] = d[group_col].astype(object)
    d["is_pull"] = (d["pulled_p3"] == 1).astype(float)
    d["rem"] = np.where(d["is_pull"] == 1, d["first_pull_rem_s"].fillna(300.0), 0.0)
    d["is_down2"] = (d["pull_down2"] == 1).astype(float)
    d["en_for_f"] = d["en_for"].fillna(0.0)
    d["en_ga_f"] = d["en_against"].fillna(0.0)
    d["n"] = 1.0
    agg = d.groupby([group_col, "date"], as_index=False).agg(
        n=("n", "sum"), pulls=("is_pull", "sum"), rem_sum=("rem", "sum"),
        n_rem=("is_pull", "sum"), down2=("is_down2", "sum"),
        en_for=("en_for_f", "sum"), en_ga=("en_ga_f", "sum"),
    )
    agg = agg.sort_values([group_col, "date"]).reset_index(drop=True)
    for c in ["n", "pulls", "rem_sum", "n_rem", "down2", "en_for", "en_ga"]:
        agg[c] = agg.groupby(group_col)[c].cumsum()
    return agg


pbp_params = pbp.copy()
pbp_params["coach_k"] = [coach_for(t, d) for t, d in zip(pbp_params.team, pbp_params.date)]
coach_missing = int(pbp_params.coach_k.isna().sum())
# prefer timeline coach; fill missing with pbp coach
pbp_params["coach_k"] = pbp_params["coach_k"].fillna(pbp_params["coach"])
log(f"pbp coach timeline missing={coach_missing}")

coach_snap = build_cum("coach_k", pbp_params)
team_snap = build_cum("team", pbp_params)
league_all = pbp_params.copy()
league_all["LEAGUE"] = "ALL"
league_snap = build_cum("LEAGUE", league_all)

K_RATE, K_TIME, K_D2, K_EN = 15.0, 8.0, 12.0, 12.0


def league_prior(df):
    lr = (df.pulls + K_RATE * 0.35) / (df.n + K_RATE)
    lt = (df.rem_sum + K_TIME * 300.0) / (df.n_rem + K_TIME)
    ld2 = (df.down2 + K_D2 * 0.08) / (df.n + K_D2)
    lef = (df.en_for + K_EN * 0.20) / (df.n + K_EN)
    leg = (df.en_ga + K_EN * 0.20) / (df.n + K_EN)
    out = pd.DataFrame({"date": df.date.values,
                        "league_rate": lr.values, "league_time": lt.values, "league_down2": ld2.values,
                        "league_en_for": lef.values, "league_en_ga": leg.values})
    return out


league_lookup = league_prior(league_snap)
league_lookup["date_i"] = pd.to_datetime(league_lookup["date"]).astype("int64")


def attach_group_prior(target, key_col, snap, league_snap, prefix):
    """target has key_col (coach/team) and date_et; strictly earlier date snapshots only."""
    t = target[[key_col, "date_et"]].copy()
    t["key"] = t[key_col].astype(object)
    t["date_i"] = pd.to_datetime(t["date_et"]).astype("int64")
    t = t.drop_duplicates(["key", "date_i"]).sort_values(["date_i", "key"])
    lg = league_lookup.sort_values("date_i").copy()
    # league at strictly prior date
    t = pd.merge_asof(t, lg[["date_i", "league_rate", "league_time", "league_down2", "league_en_for", "league_en_ga"]],
                      on="date_i", direction="backward", allow_exact_matches=False)
    s = snap.copy()
    s["key"] = s[key_col].astype(object)
    s["date_i"] = pd.to_datetime(s["date"]).astype("int64")
    s = s.sort_values(["date_i", "key"])
    t = pd.merge_asof(t, s[["date_i", "key", "n", "pulls", "rem_sum", "n_rem", "down2", "en_for", "en_ga"]],
                      on="date_i", by="key", direction="backward", allow_exact_matches=False)
    for c in ["league_rate", "league_time", "league_down2", "league_en_for", "league_en_ga"]:
        t[c] = t[c].fillna({"league_rate": 0.30, "league_time": 300.0, "league_down2": 0.08,
                            "league_en_for": 0.20, "league_en_ga": 0.20}[c])
    for c in ["n", "pulls", "rem_sum", "n_rem", "down2", "en_for", "en_ga"]:
        t[c] = t[c].fillna(0.0)
    t[f"{prefix}_n_prior"] = t["n"]
    t[f"{prefix}_pull_rate"] = (t["pulls"] + K_RATE * t["league_rate"]) / (t["n"] + K_RATE)
    t[f"{prefix}_pull_time"] = (t["rem_sum"] + K_TIME * t["league_time"]) / (t["n_rem"] + K_TIME)
    t[f"{prefix}_down2_rate"] = (t["down2"] + K_D2 * t["league_down2"]) / (t["n"] + K_D2)
    t[f"{prefix}_en_for"] = (t["en_for"] + K_EN * t["league_en_for"]) / (t["n"] + K_EN)
    t[f"{prefix}_en_ga"] = (t["en_ga"] + K_EN * t["league_en_ga"]) / (t["n"] + K_EN)
    # league baselines
    t[f"{prefix}_league_rate"] = t["league_rate"]
    t[f"{prefix}_league_time"] = t["league_time"]
    # aggression composite (approx SD units): higher = more frequent + earlier pulls
    t[f"{prefix}_agg"] = ((t[f"{prefix}_pull_rate"] - t["league_rate"]) / 0.05
                          + (t[f"{prefix}_pull_time"] - t["league_time"]) / 60.0)
    keep = [key_col, "date_et"] + [c for c in t.columns if c.startswith(prefix + "_") and c != key_col]
    return t[keep].copy()


def attach_priors(df, coach_col="coach", team_col="team"):
    """Attach strict-prior coach and team priors to df with date_et."""
    d = df.copy()
    if "coach_k" not in d.columns:
        d["coach_k"] = d[coach_col] if coach_col in d.columns else [coach_for(t, x) for t, x in zip(d[team_col], d["date_et"])]
    cp = attach_group_prior(d, "coach_k", coach_snap, league_lookup, "coach")
    tp = attach_group_prior(d, "team", team_snap, league_lookup, "team")
    d = d.merge(cp, on=["coach_k", "date_et"], how="left")
    d = d.merge(tp, on=["team", "date_et"], how="left")
    return d


# coach for all master team rows
tg["coach_k"] = [coach_for(t, d) for t, d in zip(tg.team, tg.date_et)]
log(f"master team-games coach missing={tg.coach_k.isna().sum()} of {len(tg)}")
tg_prior = attach_priors(tg)

# validation: PBP own rows with strict prior
pbp_val = attach_priors(pbp_params[["gid", "team", "date", "coach_k", "pulled_p3", "first_pull_rem_s"]].rename(columns={"date": "date_et"}))
first_date_prior = pbp_val[pbp_val.date_et == pbp_val.date_et.min()]
log(f"strict-prior check: first date rows={len(first_date_prior)} coach_n_prior_zero={int((first_date_prior.coach_n_prior==0).sum())} "
    f"second_date mean coach_n_prior={pbp_val[pbp_val.date_et==sorted(pbp_val.date_et.unique())[1]].coach_n_prior.mean():.2f}")
# leakage check: same-game pull corr with pull_secs (team prior feature from nhl_feat) vs prior PBP pull time
leak = tg_prior.merge(pbp[["gid", "team", "first_pull_rem_s", "pulled_p3"]], on=["gid", "team"], how="inner")
leak["same_pull_time"] = np.where(leak.pulled_p3 == 1, leak.first_pull_rem_s, 0.0)
log(f"pull_secs corr with same-game pull_time={leak[['pull_secs','same_pull_time']].corr().iloc[0,1]:.4f} "
    f"with prior team_pull_time={leak[['pull_secs','team_pull_time']].corr().iloc[0,1]:.4f}")

tg_prior.to_parquet(INP / "team_games.parquet", index=False)

# game-level master
home = tg_prior[tg_prior.home == 1].copy()
away = tg_prior[tg_prior.home == 0].copy()
log(f"team rows home={len(home)} away={len(away)}")
# align by gid where possible; some games may lack one side
hcols = ["gid", "date_et", "season", "team", "opp", "actual_gf", "actual_ga", "pull_secs", "opp_pull_secs",
         "en_gf", "en_ga", "comeback", "close_tot", "close_p_ml", "rest", "b2b", "backup", "goalie_b2b",
         "pdo10", "sh10", "ppg_for", "ppg_against", "team_gf10", "team_ga10",
         "coach_k", "coach_n_prior", "coach_pull_rate", "coach_pull_time", "coach_down2_rate",
         "coach_en_for", "coach_en_ga", "coach_agg", "coach_league_rate", "coach_league_time",
         "team_n_prior", "team_pull_rate", "team_pull_time", "team_down2_rate", "team_en_for",
         "team_en_ga", "team_agg", "team_league_rate", "team_league_time"]
hcols = [c for c in hcols if c in home.columns]
hm = home[hcols].copy()
am = away[hcols].copy()
ren = {c: "home_" + c for c in hcols if c not in ("gid", "date_et", "season")}
hm = hm.rename(columns=ren)
ren2 = {c: "away_" + c for c in hcols if c not in ("gid", "date_et", "season")}
am = am.rename(columns=ren2)
gm = hm.merge(am, on=["gid", "date_et", "season"], how="inner")
# actual goals: home_actual_gf vs away_actual_gf; actual total
gm["actual_home_goals"] = gm.get("home_actual_gf")
gm["actual_away_goals"] = gm.get("away_actual_gf")
gm["actual_total_outcomes"] = gm["actual_home_goals"] + gm["actual_away_goals"]
box_tot = box_schedule[["gid", "total"]].rename(columns={"total": "box_total"}).copy()
gm = gm.merge(box_tot, on="gid", how="left")
gm["actual_total"] = gm["box_total"].fillna(gm["actual_total_outcomes"])
# convention: actual_total = official final score incl. shootout winner (box convention); outcomes sum excludes SO goal
gm_bad = gm[gm["actual_total"].isna()]
log(f"game master {gm.shape} dates {gm.date_et.min()}..{gm.date_et.max()} missing_total={len(gm_bad)}")
gm.to_parquet(INP / "game_master.parquet", index=False)

# --------------------------------------------------------------------------- 5. historical real-vig team totals
log("building historical real-vig team totals panel")
import pickle
ga = pickle.load(open(FB / "fbq_ac1228_4_work/inputs/games_analysis.pkl", "rb"))
ga["gid"] = ga["gid"].astype(str)
ga["date"] = ga["date"].astype(str)
ga_p = ga[["gid", "date", "total", "close_tot", "close_d_over", "close_d_under"]].copy()
ga_p = ga_p.rename(columns={"date": "date_et", "total": "actual_total_ga", "close_tot": "line",
                            "close_d_over": "over_dec", "close_d_under": "under_dec"})
ga_feat = gm.drop(columns=[c for c in ["date_et", "actual_total", "actual_total_outcomes", "actual_total_box", "box_total"] if c in gm.columns]).copy()
ga_p = ga_p.merge(ga_feat, on=["gid"], how="left")
ga_p["actual_total"] = ga_p["actual_total_ga"]
miss_ga = ga_p.actual_total.isna().sum()
log(f"games_analysis matched={ga_p.actual_total.notna().sum()} unmatched_total={miss_ga} rows={len(ga_p)}")
ga_p["source"] = "games_analysis"
ga_p["over_dec"] = pd.to_numeric(ga_p["over_dec"], errors="coerce")
ga_p["under_dec"] = pd.to_numeric(ga_p["under_dec"], errors="coerce")
ga_p["line"] = pd.to_numeric(ga_p["line"], errors="coerce")
ga_p["vig"] = 1.0 / ga_p.over_dec + 1.0 / ga_p.under_dec - 1.0
ga_p["p_over_novig"] = (1.0 / ga_p.over_dec) / (1.0 / ga_p.over_dec + 1.0 / ga_p.under_dec)
ok_ga = (ga_p.actual_total.notna() & ga_p.line.notna() & ga_p.over_dec.notna() & ga_p.under_dec.notna()
         & (ga_p.over_dec > 1.0) & (ga_p.under_dec > 1.0) & ga_p.vig.between(0.005, 0.20)
         & ga_p.p_over_novig.between(0.05, 0.95))
ga_p = ga_p[ok_ga].copy()

# consensus extension
log("building consensus_nhl totals extension")
cons = pd.read_parquet(FB / "fbq_ac1228_4_work/inputs/consensus_nhl.parquet")
cons["dt"] = pd.to_datetime(cons.commence_time, utc=True).dt.tz_convert("America/New_York").dt.date.astype(str)
ct = cons[(cons.market == "totals") & (cons.dt <= CUTOFF)].copy()
ct["sd"] = ct.outcome.str.lower()
agg = ct.groupby(["event_id", "dt", "home_team", "away_team", "sd"], as_index=False).agg(
    close_price=("close_price", "first"), close_point=("close_point", "first"), n_books=("n_books", "first"))
un = agg.set_index(["event_id", "dt", "home_team", "away_team", "sd"]).unstack("sd")
un.columns = ["_".join([str(x) for x in c]) for c in un.columns]
un = un.reset_index()
log(f"consensus totals events={len(un)} cols={un.columns.tolist()[:12]}")
NAME_TO_ABBREV = {
    'Anaheim Ducks': 'ANA', 'Arizona Coyotes': 'ARI', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF',
    'Calgary Flames': 'CGY', 'Carolina Hurricanes': 'CAR', 'Chicago Blackhawks': 'CHI', 'Colorado Avalanche': 'COL',
    'Columbus Blue Jackets': 'CBJ', 'Dallas Stars': 'DAL', 'Detroit Red Wings': 'DET', 'Edmonton Oilers': 'EDM',
    'Florida Panthers': 'FLA', 'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN', 'Montréal Canadiens': 'MTL',
    'Montreal Canadiens': 'MTL', 'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJD', 'New York Islanders': 'NYI',
    'New York Rangers': 'NYR', 'Ottawa Senators': 'OTT', 'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT',
    'San Jose Sharks': 'SJS', 'Seattle Kraken': 'SEA', 'St Louis Blues': 'STL', 'St. Louis Blues': 'STL',
    'Tampa Bay Lightning': 'TBL', 'Toronto Maple Leafs': 'TOR', 'Utah Hockey Club': 'UTA', 'Utah Mammoth': 'UTA',
    'Vancouver Canucks': 'VAN', 'Vegas Golden Knights': 'VGK', 'Washington Capitals': 'WSH', 'Winnipeg Jets': 'WPG',
}
un["home_ab"] = un["home_team"].map(NAME_TO_ABBREV)
un["away_ab"] = un["away_team"].map(NAME_TO_ABBREV)
unmapped_names = sorted(set(un.loc[un.home_ab.isna() | un.away_ab.isna(), "home_team"]).union(
    set(un.loc[un.home_ab.isna() | un.away_ab.isna(), "away_team"])))
log(f"consensus unmapped team names: {unmapped_names}")

def am_to_dec(x):
    x = pd.to_numeric(x, errors="coerce")
    return np.where(x > 0, 1.0 + x / 100.0, 1.0 + 100.0 / (-x))

un["over_dec"] = am_to_dec(un["close_price_over"])
un["under_dec"] = am_to_dec(un["close_price_under"])
raw_ok = (
    pd.to_numeric(un["close_price_over"], errors="coerce").apply(lambda x: pd.notna(x) and (x <= -100 or x >= 100))
    & pd.to_numeric(un["close_price_under"], errors="coerce").apply(lambda x: pd.notna(x) and (x <= -100 or x >= 100))
    & (un.get("close_point_over") == un.get("close_point_under"))
    & un.get("close_point_over").notna()
)
un = un[raw_ok].copy()
un["line"] = pd.to_numeric(un["close_point_over"], errors="coerce")
un["vig"] = 1.0 / un.over_dec + 1.0 / un.under_dec - 1.0
un["p_over_novig"] = (1.0 / un.over_dec) / (1.0 / un.over_dec + 1.0 / un.under_dec)
ok_un = ((un.over_dec > 1.0) & (un.under_dec > 1.0) & un.vig.between(0.005, 0.20)
         & un.p_over_novig.between(0.05, 0.95) & un.line.notna())
un = un[ok_un].copy()
# match gid from gm
gml = gm[["gid", "date_et", "home_team", "away_team", "actual_total", "actual_home_goals", "actual_away_goals"]].copy()
key_map = {}
for r in gml.itertuples():
    key_map[(r.date_et, r.home_team, r.away_team)] = r.gid
un["gid"] = [key_map.get((r.dt, r.home_ab, r.away_ab)) for r in un.itertuples()]
unmatched_un = un[un.gid.isna()]
log(f"consensus valid odds events={len(un)} matched_gid={un.gid.notna().sum()} unmatched={len(unmatched_un)}")
if len(unmatched_un):
    log("unmatched sample: " + unmatched_un[["dt", "home_ab", "away_ab", "home_team", "away_team"]].head(8).to_string().replace("\n", " | "))

# extension only after games_analysis end date
ext = un[(un.dt > "2026-10-20") & un.gid.notna()].copy()
ext = ext.merge(gml[["gid", "actual_total", "actual_home_goals", "actual_away_goals"]], on="gid", how="left")
ext = ext[ext.actual_total.notna()].copy()
ext["source"] = "consensus_nhl"
ext["date_et"] = ext["dt"]
ext_cols_gm = [c for c in gm.columns if c not in ("date_et", "actual_total", "actual_total_outcomes", "actual_total_box", "box_total", "actual_home_goals", "actual_away_goals", "home_team", "away_team")]
ext = ext.merge(gm[ext_cols_gm], on=["gid"], how="left", suffixes=("", "_gm2"))

# overlap validation games_analysis vs consensus
ovl = ga_p[["gid", "line", "p_over_novig"]].merge(
    un[["gid", "line", "p_over_novig", "dt"]].dropna(subset=["gid"]), on="gid", suffixes=("_ga", "_cons"))
log(f"overlap games_analysis vs consensus n={len(ovl)} line_corr={ovl[['line_ga','line_cons']].corr().iloc[0,1]:.4f} "
    f"p_over_corr={ovl[['p_over_novig_ga','p_over_novig_cons']].corr().iloc[0,1]:.4f} "
    f"mean_abs_line_diff={(ovl.line_ga-ovl.line_cons).abs().mean():.3f}")

# common columns
common = [c for c in ga_p.columns if c in ext.columns]
# ensure required
base_cols = ["gid", "date_et", "source", "line", "over_dec", "under_dec", "vig", "p_over_novig",
             "actual_total", "actual_home_goals", "actual_away_goals"]
feat_merge_cols = [c for c in gm.columns if c not in ("actual_total", "actual_home_goals", "actual_away_goals")]
ga_use = ga_p.copy()
# ga_p already has gm columns; fill date if needed
hist_tot = pd.concat([ga_use, ext], ignore_index=True, sort=False)
# keep needed columns
keep_h = base_cols + [c for c in gm.columns if c not in ("gid", "date_et", "actual_total", "actual_home_goals", "actual_away_goals")]
keep_h = [c for c in keep_h if c in hist_tot.columns]
hist_tot = hist_tot[keep_h].copy()
hist_tot["push"] = (hist_tot.actual_total == hist_tot.line).astype(int)
hist_tot["y_over"] = (hist_tot.actual_total > hist_tot.line).astype(float)
hist_tot["season"] = np.where(hist_tot.date_et <= "2024-09-30", "2023-24",
                      np.where(hist_tot.date_et <= "2025-09-30", "2024-25",
                      np.where(hist_tot.date_et <= "2026-09-30", "2025-26", "2026-27")))
hist_tot["split"] = np.where(hist_tot.date_et <= "2025-06-30", "fit",
                     np.where(hist_tot.date_et >= "2025-10-01", "oos", "other"))
log(f"team totals panel {hist_tot.shape} sources={hist_tot.source.value_counts().to_dict()} "
    f"dates {hist_tot.date_et.min()}..{hist_tot.date_et.max()} splits={hist_tot.split.value_counts().to_dict()} "
    f"push={hist_tot.push.sum()} seasons={hist_tot.season.value_counts().to_dict()}")
hist_tot.to_parquet(INP / "team_totals_hist.parquet", index=False)

# --------------------------------------------------------------------------- 6. historical player points props
log("building historical player_points prop panel")
fs = pd.read_parquet(FB / "fs_nhl_contracts_features.parquet")
pp = fs[fs.market == "player_points"].copy()
pp["gid"] = pp["gid"].astype(str)
pp["pid"] = pp["pid"].astype(str)
pp["date_et"] = pp["date"].astype(str)
pp["line"] = pd.to_numeric(pp["line"], errors="coerce")
pp["actual"] = pd.to_numeric(pp["actual"], errors="coerce")
pp["y_over"] = (pp["actual"] > pp["line"]).astype(float)
pp["p_over_novig"] = pd.to_numeric(pp["market_p"], errors="coerce")
pp["over_dec"] = pd.to_numeric(pp["over_decimal"], errors="coerce")
pp["under_dec"] = pd.to_numeric(pp["under_decimal"], errors="coerce")
pp["vig"] = 1.0 / pp.over_dec + 1.0 / pp.under_dec - 1.0
# team/opp/home from outcomes (+home flag from nhl_feat)
out_team = outcomes[["gid", "pid", "team", "opp"]].drop_duplicates(["gid", "pid"])
home_flag = mf[["gid", "pid", "home"]].drop_duplicates(["gid", "pid"])
out_team = out_team.merge(home_flag, on=["gid", "pid"], how="left")
pp = pp.drop(columns=[c for c in ["opp", "team"] if c in pp.columns])
pp = pp.merge(out_team, on=["gid", "pid"], how="left", suffixes=("", "_out"))
if "home_out" in pp.columns:
    pp["home"] = pp["home_out"]
pp = pp.rename(columns={"home": "home_flag"})
# outcome_match check
oc_mismatch = int((~pp.outcome_match.astype(bool)).sum()) if "outcome_match" in pp.columns else None
log(f"fs player_points rows={len(pp)} games={pp.gid.nunique()} dates={pp.date_et.nunique()} "
    f"missing team={pp.team.isna().sum()} outcome_match_false={oc_mismatch} "
    f"vig_mean={pp.vig.mean():.4f} books_min={pp.books.min()}")
ok_pp = ((pp.actual.notna()) & pp.line.notna() & pp.over_dec.notna() & pp.under_dec.notna()
         & (pp.over_dec > 1.0) & (pp.under_dec > 1.0) & pp.vig.between(0.005, 0.30)
         & pp.p_over_novig.between(0.02, 0.98) & pp.team.notna())
pp = pp[ok_pp].copy()
# join team-game coach/team priors (long table) for own and opponent
tg_long = tg_prior[["gid", "team", "date_et", "coach_n_prior", "coach_pull_rate", "coach_pull_time",
                    "coach_down2_rate", "coach_en_for", "coach_en_ga", "coach_agg",
                    "team_n_prior", "team_pull_rate", "team_pull_time", "team_agg"]].copy()
own = tg_long.rename(columns={c: "own_" + c for c in tg_long.columns if c not in ("gid", "team", "date_et")})
opp = tg_long.rename(columns={"team": "opp", **{c: "opp_" + c for c in tg_long.columns if c not in ("gid", "team", "date_et")}})
pp = pp.merge(own, on=["gid", "team", "date_et"], how="left")
pp = pp.merge(opp, on=["gid", "opp", "date_et"], how="left")
# prior game points strictly earlier date
out_sorted = outcomes[["pid", "date_et", "gid", "y_points", "y_goals", "y_assists"]].copy()
out_sorted["date_i"] = pd.to_datetime(out_sorted["date_et"]).astype("int64")
out_sorted = out_sorted.sort_values(["date_i", "pid", "gid"])
pp["date_i"] = pd.to_datetime(pp["date_et"]).astype("int64")
pp_sorted = pp.sort_values(["date_i", "pid", "gid"])
prev = out_sorted[["pid", "date_i", "y_points", "gid"]].rename(
    columns={"y_points": "prev_pts", "gid": "prev_gid", "date_i": "prev_date_i"})
pp_sorted = pd.merge_asof(pp_sorted, prev, left_on="date_i", right_on="prev_date_i", by="pid",
                          direction="backward", allow_exact_matches=False)
pp = pp_sorted.copy()
pp["prev_pts_minus_line"] = pp.prev_pts - pp.line
pp["near_miss_cur"] = (np.abs(pp.actual - pp.line) == 0.5).astype(int)
pp["split"] = np.where(pp.date_et <= "2025-06-30", "fit",
              np.where(pp.date_et >= "2025-10-01", "oos", "other"))
log(f"player_points clean rows={len(pp)} games={pp.gid.nunique()} dates={pp.date_et.nunique()} "
    f"splits={pp.split.value_counts().to_dict()} lines={pp.line.value_counts().to_dict()} "
    f"missing coach={pp.own_coach_pull_rate.isna().sum()} prev_pts_na={pp.prev_pts.isna().sum()}")
pp.to_parquet(INP / "player_points_hist.parquet", index=False)

# --------------------------------------------------------------------------- 7. Kalshi F3 team totals panel
log("building Kalshi F3 KXNHLTOTAL real-ask panel")
f3p = pd.read_parquet(FB / "fbq_gfat_alt_totals_work/f3_panel.parquet")
f3t = f3p[(f3p.market == "total") & (f3p.sd.astype(str) <= CUTOFF)].copy()
f3t["gid"] = f3t["gid"].astype(str)
# validate outcomes against box
f3t = f3t.merge(box_schedule[["gid", "date_et", "home", "away", "total"]], on="gid", how="left")
out_mm = int((f3t.y_yes != (f3t.total > f3t.line).astype(float)).sum())
date_mm = int((f3t.sd != f3t.date_et).sum())
log(f"f3 total tickers={len(f3t)} games={f3t.gid.nunique()} dates={f3t.sd.nunique()} "
    f"outcome_mismatch={out_mm} date_mismatch={date_mm} missing_box={f3t.date_et.isna().sum()}")
# join game master features
f3t = f3t.merge(gm, on=["gid"], how="left", suffixes=("", "_gm"))
for c in list(f3t.columns):
    if c.endswith("_gm"):
        base = c[:-3]
        if base in f3t.columns:
            f3t[base] = f3t[base].fillna(f3t[c])
        else:
            f3t[base] = f3t[c]
        f3t = f3t.drop(columns=[c])
# valid asks/bids
f3t["yes_bid"] = pd.to_numeric(f3t.yb, errors="coerce")
f3t["yes_ask"] = pd.to_numeric(f3t.ya, errors="coerce")
f3t["no_bid"] = pd.to_numeric(f3t.nb, errors="coerce")
f3t["no_ask"] = pd.to_numeric(f3t.na, errors="coerce")
f3t["spread_yes"] = f3t.yes_ask - f3t.yes_bid
f3t["valid_yes"] = (f3t.yes_ask > 0.01) & (f3t.yes_ask < 0.99) & (f3t.yes_bid > 0) & (f3t.yes_bid < 1)
f3t["valid_no"] = (f3t.no_ask > 0.01) & (f3t.no_ask < 0.99) & (f3t.no_bid > 0) & (f3t.no_bid < 1)
f3t["mtt"] = pd.to_numeric(f3t.mtt, errors="coerce")
log(f"f3 total valid yes={int(f3t.valid_yes.sum())} no={int(f3t.valid_no.sum())} "
    f"mtt min={f3t.mtt.min():.2f} max={f3t.mtt.max():.1f} missing features home_team_pull_time={f3t.home_team_pull_time.isna().sum() if "home_team_pull_time" in f3t.columns else -1}")
f3t.to_parquet(INP / "f3_totals_panel.parquet", index=False)

# --------------------------------------------------------------------------- 8. Kalshi KXNHLPTS panel
log("building Kalshi KXNHLPTS real-ask panel (grading from outcomes/box)")
names = json.load(open(ROOT / "data/raw/nhl_names.json"))
# schedule lookup for gid from event suffix
alias = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL", "WAS": "WSH", "WIN": "WPG"}
pair_map = {}
for r in box_schedule.itertuples():
    pair_map[(r.date_et, r.home, r.away)] = r.gid
    pair_map[(r.date_et, r.away, r.home)] = r.gid


def find_gid(ds, suf):
    for cut in (2, 3):
        a, b = suf[:cut], suf[cut:]
        aa, bb = alias.get(a, a), alias.get(b, b)
        g = pair_map.get((ds, aa, bb)) or pair_map.get((ds, bb, aa))
        if g:
            return g
    return None


pts = pd.read_parquet(FB / "fbq_fs_20261228_0809_0007_v4_work/bundle/f3_nhl_pts.parquet")
pts = pts[pts.slate_date_et.astype(str) <= CUTOFF].copy().reset_index(drop=True)
parts = pts.ticker.str.split("-", expand=True)
pts["ev"] = parts[1]
pts["pc"] = parts[2]
pts["suf"] = pts["ev"].str[7:]
meta = pts[["ticker", "slate_date_et", "suf", "team"]].drop_duplicates("ticker").copy()
meta["gid"] = [find_gid(r.slate_date_et, r.suf) for r in meta.itertuples()]
pts = pts.merge(meta[["ticker", "gid"]], on="ticker", how="left")
pts["team_b"] = pts.team.map({"WAS": "WSH", "WIN": "WPG"}).fillna(pts.team)
# original f3_nhl_pts has team NaN for ~893 tickers; infer team from player-code prefix within the game pair
if pts.team_b.isna().any():
    _pair = gm[["gid", "home_team", "away_team"]].drop_duplicates("gid")
    pts = pts.merge(_pair, on="gid", how="left")
    _rev_alias = {v: k for k, v in alias.items()}
    def _infer_team(r):
        pc = str(r.pc)
        for cand in (r.home_team, r.away_team):
            if pd.isna(cand):
                continue
            shorts = [cand] + ([_rev_alias[cand]] if cand in _rev_alias else [])
            if any(pc.startswith(sh) for sh in shorts):
                return cand
        return np.nan
    _miss = pts.team_b.isna()
    pts.loc[_miss, "team_b"] = pts.loc[_miss].apply(_infer_team, axis=1)
    pts = pts.drop(columns=["home_team", "away_team"])
log(f"f3 pts rows={len(pts)} tickers={pts.ticker.nunique()} dates={pts.slate_date_et.nunique()} "
    f"missing_gid={pts.gid.isna().sum()}")

# rosters: outcomes for gids through Dec 22 (complete), box for remaining / missing outcomes
roster_out = outcomes[["gid", "pid", "team", "y_points"]].rename(columns={"y_points": "points"}).copy()
roster_out["sweater"] = ""
roster_out["name"] = roster_out.pid.map(names).fillna("")
roster_box = box_players[["gid", "pid", "team", "points", "sweater", "name"]].copy()
# prefer outcomes where available
roster = pd.concat([roster_out, roster_box], ignore_index=True).drop_duplicates(["gid", "pid"], keep="first")
# add box names/sweater to outcomes roster where pid matches (for sweater disambiguation)
box_meta = box_players.drop_duplicates("pid")[["pid", "sweater", "name"]].rename(columns={"sweater": "sweater_b", "name": "name_b"})
roster = roster.merge(box_meta, on="pid", how="left")
roster["sweater"] = roster["sweater"].replace("", np.nan).fillna(roster["sweater_b"]).fillna("")
roster["name"] = roster["name"].replace("", np.nan).fillna(roster["name_b"]).fillna("")
roster = roster.drop(columns=["sweater_b", "name_b"])
# roster name keys (last_norm, first initial)
def split_name(nm):
    nm = str(nm)
    if "." in nm:
        fi = nm.strip()[0].lower()
        last = norm_name(nm.split(".", 1)[1])
        return last, fi
    ps = nm.split()
    if len(ps) >= 2:
        return norm_name(" ".join(ps[1:])), ps[0][0].lower()
    return "", ""

ros_by_gid = {g: x for g, x in roster.groupby("gid")}
keys_by_gid = {}
sw_by_gid = {}
for g, rg in ros_by_gid.items():
    kd = {}
    sd = {}
    for x in rg.itertuples():
        ln, fi = split_name(x.name)
        if ln:
            kd[(ln, fi)] = (x.pid, x.team)
        sd[(str(x.sweater), x.team)] = x.pid
    keys_by_gid[g] = kd
    sw_by_gid[g] = sd
# global registry pid -> (last, fi) from nhl_names and box
reg = defaultdict(set)
for pid, full in names.items():
    ps = full.split()
    if len(ps) >= 2:
        reg[(norm_name(" ".join(ps[1:])), ps[0][0].lower())].add(pid)
for r in box_players.drop_duplicates("pid").itertuples():
    ln, fi = split_name(r.name)
    if ln:
        reg[(ln, fi)].add(r.pid)
# latest team per pid from outcomes and box
last_team = {}
for r in outcomes.sort_values("date_et").itertuples():
    last_team[r.pid] = r.team
for r in box_players.sort_values("date_et").itertuples():
    last_team[r.pid] = r.team

tm = pts.drop_duplicates("ticker")[["ticker", "gid", "team_b", "pc", "player"]].copy()
tm["digits"] = tm.pc.str.extract(r"(\d+)$")[0]
tm["base"] = tm.pc.str.replace(r"\d+$", "", regex=True).str.upper()
pid_list = []
src_list = []
for r in tm.itertuples():
    gid = r.gid
    team = r.team_b
    nums = str(r.digits) if pd.notna(r.digits) else ""
    rg = ros_by_gid.get(gid)
    pid = None
    src = ""
    if rg is not None and len(rg):
        # 1) sweater within team
        if nums and (nums, team) in sw_by_gid.get(gid, {}):
            pid = sw_by_gid[gid][(nums, team)]
            src = "sweater"
        # 2) roster name match from ticker player code
        if pid is None:
            for cut in (2, 3, 4):
                rem = r.base[cut:]
                if len(rem) < 2:
                    continue
                fi = rem[0].lower()
                ln = norm_name(rem[1:])
                got = keys_by_gid.get(gid, {}).get((ln, fi))
                if got is not None and got[1] == team:
                    pid = got[0]
                    src = "name_roster"
                    break
        # 2b) roster name match from full player display name
        if pid is None and pd.notna(r.player):
            ln, fi = split_name(r.player)
            got = keys_by_gid.get(gid, {}).get((ln, fi))
            if got is not None and got[1] == team:
                pid = got[0]
                src = "player_name_roster"
    # 3) global registry -> scratched/DNP if team matches
    if pid is None:
        found = set()
        for cut in (2, 3, 4):
            rem = r.base[cut:]
            if len(rem) < 2:
                continue
            fi = rem[0].lower()
            ln = norm_name(rem[1:])
            for p in reg.get((ln, fi), set()):
                if last_team.get(p) == team:
                    found.add(p)
        if len(found) == 1:
            pid = next(iter(found))
            src = "dnp_global"
    pid_list.append(pid)
    src_list.append(src)
tm["pid_map"] = pid_list
tm["pid_src"] = src_list
pts = pts.merge(tm[["ticker", "pid_map", "pid_src"]], on="ticker", how="left")
log(f"f3 pts pid mapping: {pts.drop_duplicates('ticker').pid_src.value_counts(dropna=False).to_dict()} "
    f"mapped_rows={pts.pid_map.notna().sum()}/{len(pts)}")

# attach points from roster
roster["key"] = roster.gid.astype(str) + "|" + roster.pid.astype(str)
rmap = roster.drop_duplicates("key").set_index("key")["points"]
pts["key"] = pts.gid.astype(str) + "|" + pts.pid_map.astype(str)
pts["points_roster"] = pts.key.map(rmap)
gids_with_roster = set(roster.gid.unique())
pts["actual_pts"] = np.where(pts.points_roster.notna(), pts.points_roster,
                     np.where(pts.gid.isin(gids_with_roster), 0.0, np.nan))
missing_games = pts[pts.actual_pts.isna()].gid.unique().tolist()
log(f"f3 pts actual missing rows={pts.actual_pts.isna().sum()} games={missing_games} "
    f"tickers={pts.loc[pts.actual_pts.isna(),'ticker'].nunique()}")
# validate vs existing settled result where available
val = pts[pts.result.isin(["yes", "no"]) & pts.actual_pts.notna()].copy()
val["y_existing"] = (val.result == "yes").astype(float)
val["y_grade"] = (val.actual_pts > val.line).astype(float)
agree = float((val.y_existing == val.y_grade).mean()) if len(val) else None
log(f"f3 pts grade agreement with settled result: n={len(val)} agree={agree} disagree={int((val.y_existing!=val.y_grade).sum())}")
if len(val):
    dis = val[val.y_existing != val.y_grade]
    if len(dis):
        log("grade disagreements sample: " + dis[["ticker", "line", "result", "actual_pts", "pid_map", "pid_src", "team_b"]].head(5).to_string().replace("\n", " | "))
pts["y_yes"] = np.where(pts.actual_pts.notna(), (pts.actual_pts > pts.line).astype(float), np.nan)
# side rows: keep both sides from original f3 pts
pts["ask"] = pd.to_numeric(pts["ask"], errors="coerce")
pts["bid"] = pd.to_numeric(pts["bid"], errors="coerce")
pts["hit"] = np.where(pts.side == "yes", pts.y_yes, 1.0 - pts.y_yes)
# join team features from long tg_prior (by gid, team_b)
tf = tg_prior[["gid", "team", "date_et", "pull_secs", "opp_pull_secs", "en_gf", "en_ga", "close_tot",
               "close_p_ml", "coach_n_prior", "coach_pull_rate", "coach_pull_time", "coach_down2_rate",
               "coach_agg", "team_n_prior", "team_pull_rate", "team_pull_time", "team_agg"]].copy()
own_tf = tf.rename(columns={"team": "team_b", **{c: "own_" + c for c in tf.columns if c not in ("gid", "team", "date_et")}})
opp_tf = tf.rename(columns={"team": "opp", **{c: "opp_" + c for c in tf.columns if c not in ("gid", "team", "date_et")}})
# rename slate date to date_et for feature merges
pts = pts.rename(columns={"slate_date_et": "date_et"})
pts = pts.merge(own_tf, on=["gid", "team_b", "date_et"], how="left")
# opp: opponent is the other team in master; get from gm home/away
gmap = gm[["gid", "home_team", "away_team"]].copy()
gmap["opp_for_team"] = None
# create long mapping team->opp
home_map = gm[["gid", "home_team", "away_team"]].rename(columns={"home_team": "team_b", "away_team": "opp"})
away_map = gm[["gid", "away_team", "home_team"]].rename(columns={"away_team": "team_b", "home_team": "opp"})
opp_map = pd.concat([home_map, away_map], ignore_index=True).drop_duplicates(["gid", "team_b"])
pts = pts.merge(opp_map, on=["gid", "team_b"], how="left")
pts = pts.merge(opp_tf, on=["gid", "opp", "date_et"], how="left")
# player prior features from nhl_feat (through Dec 22); carry-forward for Dec 26 via merge_asof
pf_cols = ["gid", "pid", "date_et", "point_rate60_prior", "point_rate60_prior3", "toi_prior",
           "toi_prior3", "pp_share_prior", "pp_share_prior3", "pp_unit_share_prior", "n_prior",
           "player_rest", "pos_D", "goal_rate60_prior", "assist_rate60_prior", "sog_rate60_prior",
           "custom_empty_net_pull_boost"]
pf_avail = [c for c in pf_cols if c in mf.columns]
pf = mf[pf_avail].copy()
pf["date_i"] = pd.to_datetime(pf["date_et"]).astype("int64")
carr = pf[["pid", "date_i"] + [c for c in pf_avail if c not in ("gid", "pid", "date_et")]].rename(
    columns={c: c + "_prior_cf" for c in pf_avail if c not in ("gid", "pid", "date_et")})
carr = carr.sort_values(["pid", "date_i"]).groupby("pid").tail(1)  # placeholder, replaced below with merge_asof
# proper strictly-prior merge_asof using all player-game rows
pts["pid_map"] = pts["pid_map"].astype(object)
pts["date_i"] = pd.to_datetime(pts["date_et"]).astype("int64")
exact_cols = [c for c in pf_avail if c not in ("gid", "pid", "date_et")]
pf_by_key = pf[["gid", "pid"] + exact_cols].copy()
pts = pts.merge(pf_by_key, left_on=["gid", "pid_map"], right_on=["gid", "pid"], how="left", suffixes=("", "_pfj"))
if "pid_pfj" in pts.columns:
    pts = pts.drop(columns=["pid_pfj", "pid"])
# strictly prior carry-forward for missing player features (Dec 26 / players absent from nhl_feat)
pf_hist = pf[["pid", "date_i"] + exact_cols].sort_values(["date_i", "pid"])
cf = pf_hist.rename(columns={"pid": "pid_map", **{c: c + "_cf" for c in exact_cols}})
cf["pid_map"] = cf["pid_map"].astype(str)
pts["pid_map"] = pts["pid_map"].astype(str).fillna("")
pts_sorted = pts.sort_values(["date_i", "pid_map"])
pts_sorted = pd.merge_asof(pts_sorted, cf, left_on="date_i", right_on="date_i", by="pid_map",
                           direction="backward", allow_exact_matches=False)
pts = pts_sorted.sort_values(["date_et", "ticker", "side"]).reset_index(drop=True)
for c in exact_cols:
    if c in pts.columns and c + "_cf" in pts.columns:
        pts[c] = pts[c].fillna(pts[c + "_cf"])
        pts = pts.drop(columns=[c + "_cf"])
    elif c + "_cf" in pts.columns:
        pts[c] = pts[c + "_cf"]
        pts = pts.drop(columns=[c + "_cf"])
# valid asks
pts["valid_ask"] = (pts.ask > 0.01) & (pts.ask < 0.99) & (pts.bid > 0) & (pts.bid < 1)
pts["spread"] = pts.ask - pts.bid
log(f"f3 pts final rows={len(pts)} tickers={pts.ticker.nunique()} dates={pts.date_et.nunique()} "
    f"games={pts.gid.nunique()} valid_ask={int(pts.valid_ask.sum())} "
    f"missing own coach={pts.own_coach_pull_rate.isna().sum()} missing own_team_pull_time={(pts.own_team_pull_time.isna().sum() if "own_team_pull_time" in pts.columns else -1)} "
    f"missing player prior={pts.toi_prior.isna().sum()}")
pts.to_parquet(INP / "f3_pts_panel.parquet", index=False)

# --------------------------------------------------------------------------- 9. mechanism player games
log("building player_games mechanism panel")
pg_cols = ["gid", "pid", "date_et", "season", "team", "opp", "home",
           "point_rate60_prior", "point_rate60_prior3", "toi_prior", "toi_prior3",
           "pp_share_prior", "pp_share_prior3", "pp_unit_share_prior", "n_prior", "player_rest", "pos_D"]
pg_feat = mf[[c for c in pg_cols if c in mf.columns]].copy()
pg = outcomes[["gid", "pid", "date_et", "season", "team", "opp", "y_goals", "y_assists", "y_points",
               "y_sog", "cur_toi", "cur_pp_toi", "cur_shifts"]].merge(
    pg_feat.drop(columns=[c for c in ["date_et", "season", "team", "opp"] if c in pg_feat.columns]),
    on=["gid", "pid"], how="left")
# actual team PBP pull flags merged (games through Dec 3)
pbp_flags = pbp[["gid", "team", "pulled_p3", "first_pull_rem_s", "pull_down2", "en_for", "en_against"]].copy()
pg = pg.merge(pbp_flags, on=["gid", "team"], how="left")
pg["split"] = np.where(pg.date_et <= "2025-06-30", "fit",
              np.where(pg.date_et >= "2025-10-01", "oos", "other"))
log(f"player_games {pg.shape} dates={pg.date_et.nunique()} games={pg.gid.nunique()} pbp_matched_games={pg.loc[pg.pulled_p3.notna(),'gid'].nunique()}")
pg.to_parquet(INP / "player_games.parquet", index=False)

# --------------------------------------------------------------------------- 10. coverage audit (F3 global + panels) + maker diagnostic
log("coverage audit")
coverage = {}
try:
    fs_logs = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")))
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit='300MB'; PRAGMA threads=2")
    arr = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in fs_logs) + "]"
    q = f"""
    SELECT count(*) rows, count(DISTINCT ticker) legs, count(DISTINCT game_key) gids,
     count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
     min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
     max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
    FROM read_parquet({arr}, union_by_name=True)
    WHERE CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-26'
    """
    qdf = con.execute(q).df().iloc[0].to_dict()
    coverage["quote_time_log_le_2026_12_26"] = {k: (str(v)[:10] if k in ("d0", "d1") and pd.notna(v) else
                                                    (int(v) if pd.notna(v) and k not in ("d0", "d1") else None))
                                                 for k, v in qdf.items()}
    q2 = f"""
    SELECT sport, count(*) rows, count(DISTINCT ticker) legs,
     count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
     min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
     max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
    FROM read_parquet({arr}, union_by_name=True)
    WHERE CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-26'
    GROUP BY 1 ORDER BY 2 DESC
    """
    q2df = con.execute(q2).df()
    coverage["quote_time_log_by_sport_le_cut"] = [
        {k: (str(v)[:10] if k in ("d0", "d1") and pd.notna(v) else (int(v) if hasattr(v, "__int__") and k in ("rows", "legs", "et_dates") else v))
         for k, v in r.items()} for r in q2df.to_dict("records")
    ]
    con.close()
except Exception as e:
    coverage["quote_time_log_error"] = str(e)
res_rows = 0
res_dates = set()
res_sports = defaultdict(int)
for line in open(ROOT / "research/forward_tracker/results.jsonl", encoding="utf-8"):
    line = line.strip()
    if not line:
        continue
    try:
        o = json.loads(line)
    except Exception:
        continue
    res_rows += 1
    tk = o.get("ticker", "")
    if tk.startswith("KXNHLPTS"):
        res_sports["KXNHLPTS"] += 1
    elif tk.startswith("KXNHLTOTAL"):
        res_sports["KXNHLTOTAL"] += 1
    elif tk.startswith("KXNHLSPREAD"):
        res_sports["KXNHLSPREAD"] += 1
    ts = o.get("settled") or o.get("fetched_at")
    if ts:
        try:
            dt = pd.Timestamp(ts).tz_convert("America/New_York").date().isoformat()
            if dt <= CUTOFF:
                res_dates.add(dt)
        except Exception:
            pass
coverage["results_jsonl_le_2026_12_26"] = {
    "n_rows_all": int(res_rows), "unique_settled_dates_le_cut": len(res_dates),
    "date_min": min(res_dates) if res_dates else None, "date_max": max(res_dates) if res_dates else None,
    "kxnhl_counts_all_dates": dict(res_sports),
}
qcut = coverage.get("quote_time_log_le_2026_12_26", {})
coverage["full_f3_coverage_gate"] = bool(
    (qcut.get("et_dates") or 0) >= 15 and (qcut.get("legs") or 0) >= 23000
    and res_rows >= 23000 and len(res_dates) >= 15
)
coverage["study_panels"] = {
    "f3_totals": {"tickers": int(len(f3t)), "games": int(f3t.gid.nunique()), "dates": int(f3t.sd.nunique()),
                  "date_min": str(f3t.sd.min()), "date_max": str(f3t.sd.max()),
                  "valid_yes": int(f3t.valid_yes.sum()), "valid_no": int(f3t.valid_no.sum()),
                  "outcome_mismatch_vs_box": int(out_mm), "date_mismatch_vs_box": int(date_mm),
                  "mtt_min": float(f3t.mtt.min()) if f3t.mtt.notna().any() else None,
                  "mtt_max": float(f3t.mtt.max()) if f3t.mtt.notna().any() else None},
    "f3_pts": {"rows": int(len(pts)), "tickers": int(pts.ticker.nunique()), "games": int(pts.gid.nunique()),
               "dates": int(pts.date_et.nunique()), "date_min": str(pts.date_et.min()), "date_max": str(pts.date_et.max()),
               "valid_ask": int(pts.valid_ask.sum()), "grade_agree_n": int(len(val)),
               "grade_agree_rate": agree, "actual_missing_rows": int(pts.actual_pts.isna().sum()),
               "actual_missing_games": missing_games},
    "hist_team_totals": {"rows": int(len(hist_tot)), "games": int(hist_tot.gid.nunique()),
                         "dates": int(hist_tot.date_et.nunique()),
                         "date_min": str(hist_tot.date_et.min()), "date_max": str(hist_tot.date_et.max()),
                         "sources": hist_tot.source.value_counts().to_dict(),
                         "splits": hist_tot.split.value_counts().to_dict(),
                         "push": int(hist_tot.push.sum())},
    "hist_player_points": {"rows": int(len(pp)), "games": int(pp.gid.nunique()), "dates": int(pp.date_et.nunique()),
                           "date_min": str(pp.date_et.min()), "date_max": str(pp.date_et.max()),
                           "splits": pp.split.value_counts().to_dict(),
                           "books_min": int(pp.books.min()), "vig_mean": float(pp.vig.mean()),
                           "outcome_mismatch_y_vs_flag": oc_mismatch},
    "pbp": {"games": int(pbp.gid.nunique()), "team_games": int(len(pbp)),
            "date_min": str(pbp.date.min()), "date_max": str(pbp.date.max()),
            "pull_rate": float(pbp.pulled_p3.mean()),
            "mean_first_pull_rem_pulled": float(pbp.loc[pbp.pulled_p3 == 1, "first_pull_rem_s"].mean()),
            "en_goals_total": int(pbp.en_for.sum() + pbp.en_against.sum()),
            "coach_na": int(pbp.coach.isna().sum()), "date_mismatch_vs_box": pbp_date_mismatch},
    "nhl_feat_outcomes": {"feat_rows": int(len(mf)), "outcomes_rows": int(len(outcomes)),
                          "games": int(outcomes.gid.nunique()), "date_min": str(outcomes.date_et.min()),
                          "date_max": str(outcomes.date_et.max()), "box_games": int(len(box_schedule)),
                          "box_complete_games": int(box_schedule.box_complete.sum()),
                          "box_et_mismatch": et_mismatch_box, "outcomes_total_vs_box_mismatch": tot_mismatch},
}
coverage["leakage_checks"] = {
    "strict_prior_coach_first_date_n_zero": int((first_date_prior.coach_n_prior == 0).sum()),
    "strict_prior_coach_first_date_rows": int(len(first_date_prior)),
    "pull_secs_corr_same_game_pull_time": float(leak[["pull_secs", "same_pull_time"]].corr().iloc[0, 1]),
    "pull_secs_corr_prior_team_pull_time": float(leak[["pull_secs", "team_pull_time"]].corr().iloc[0, 1]),
    "all_inputs_cutoff": CUTOFF,
    "no_sqlite_opened": True,
    "synthetic_ask_used": False,
}
coverage["maker_diagnostic"] = {}
try:
    ms = json.load(open(FB / "fbq_gfat_alt_totals_work/maker_sim.json"))
    coverage["maker_diagnostic"] = {
        "source": ms.get("source"), "simulator": ms.get("simulator"),
        "n_rows_nhl": ms.get("n_rows_nhl"), "nhl_series_counts": ms.get("nhl_series_counts"),
        "overlap_rows_nhl_total_panel": ms.get("overlap_rows_nhl_total_panel"),
        "maker_claim_allowed": ms.get("maker_claim_allowed"),
        "nhl_pts_fill_diagnostic_bid": ms.get("nhl_pts_fill_diagnostic_bid"),
        "note": ms.get("note"),
    }
except Exception as e:
    coverage["maker_diagnostic"] = {"error": str(e)}
json.dump(coverage, open(INP / "coverage_audit.json", "w"), indent=2, default=str)
log(f"coverage gate={coverage['full_f3_coverage_gate']} qcut={coverage.get('quote_time_log_le_2026_12_26')}")

# --------------------------------------------------------------------------- summary
summary = {
    "inputs_sizes": {p.name: int(p.stat().st_size) for p in sorted(INP.glob("*")) if p.is_file()},
    "panels": {k: v for k, v in coverage["study_panels"].items()},
    "leakage": coverage["leakage_checks"],
}
json.dump(summary, open(WORK / "prep_summary.json", "w"), indent=2, default=str)
log("DONE prep")
log("summary: " + json.dumps(summary, default=str)[:4000])
