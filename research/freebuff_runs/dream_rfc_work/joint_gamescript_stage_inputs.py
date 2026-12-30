#!/usr/bin/env python3
"""Stage compact read-only inputs for RFC-DREAM-20261229-01 joint game-script prototype.

Reads only existing derived files (parquet/pkl disallowed -> parquet only; no SQLite).
Streams quote_time_log snapshot files one at a time to keep local RAM low.
Writes only under research/freebuff_runs/dream_rfc_work/joint_sim_work/inputs/.
"""
from __future__ import annotations

import glob
import json
import os
import re
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
WORK = FR / "dream_rfc_work/joint_sim_work"
IN = WORK / "inputs"
IN.mkdir(parents=True, exist_ok=True)
MAX_DATE = "2026-12-26"
MIN_DATE = "2026-12-03"
SERIES = {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"}
T0 = time.time()


def log(*a):
    print("[stage %5.1fs]" % (time.time() - T0), *a, flush=True)


def norm_name(s) -> str:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def stage_f3():
    log("reading _fbq711_work/f3_panel.parquet")
    f = pd.read_parquet(FR / "_fbq711_work/f3_panel.parquet")
    f["side"] = f["side"].astype(str).str.lower()
    f["ticker"] = f["ticker"].astype(str)
    f["date"] = f["date"].astype(str)
    nba = f[(f["sport"].astype(str).str.upper() == "NBA") & (f["series"].astype(str).isin(SERIES))].copy()
    nba = nba[(nba["date"] >= MIN_DATE) & (nba["date"] <= MAX_DATE)].copy()
    nba = nba[nba["hit"].isin([0, 1]) & nba["fair"].between(0, 1)].copy()
    nba["snap_key"] = nba["ticker"] + "|" + nba["side"] + "|" + pd.to_datetime(nba["snapshot_ts_utc"], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%S%z")
    nba["k"] = nba["snap_key"]
    log("nba prop side rows", len(nba), "tickers", nba["ticker"].nunique(), "dates", nba["date"].nunique())

    # --- stream quote_time_log snapshots for exact 711 snapshot features
    target = set(nba["snap_key"].unique())
    tick_set = set(nba["ticker"].unique())
    want = ["ticker", "side", "snapshot_ts_utc", "model_p", "model_p_raw", "proj_minutes",
            "injury_status", "player", "team", "game_key", "game_id", "minutes_to_tip",
            "yes_p_raw", "main_line_rank"]
    rows = []
    qdir = ROOT / "research/model_continuous/quote_time_log/log"
    bins = sorted(set(pd.to_datetime(nba["snapshot_ts_utc"], utc=True).dt.floor("10min").dt.strftime("snap_%Y%m%dT%H%MZ")))
    scanned = 0
    for b in bins:
        fp = qdir / (b + ".parquet")
        if not fp.exists():
            continue
        try:
            d = pd.read_parquet(fp, columns=want)
        except Exception:
            d = pd.read_parquet(fp)
            d = d[[c for c in want if c in d.columns]].copy()
        scanned += 1
        d["ticker"] = d["ticker"].astype(str)
        d["side"] = d["side"].astype(str).str.lower()
        d = d[d["ticker"].isin(tick_set) & d["side"].isin(["yes", "no"])].copy()
        if len(d) == 0:
            continue
        d["k"] = d["ticker"] + "|" + d["side"] + "|" + pd.to_datetime(d["snapshot_ts_utc"], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%S%z")
        d = d[d["k"].isin(target)].copy()
        if len(d):
            rows.append(d)
    q = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=want + ["k"])
    if len(q):
        q = q.drop_duplicates("k").rename(columns={
            "model_p": "model_p_live", "model_p_raw": "model_p_live_raw",
            "minutes_to_tip": "minutes_to_tip_q", "player": "player_q",
            "team": "team_q", "game_key": "game_key_q", "game_id": "game_id_q",
            "snapshot_ts_utc": "snapshot_ts_utc_q"})
        keep = ["k", "model_p_live", "model_p_live_raw", "proj_minutes", "injury_status", "player_q",
                "team_q", "game_key_q", "game_id_q", "minutes_to_tip_q", "yes_p_raw", "main_line_rank"]
        q = q[[c for c in keep if c in q.columns]].copy()
    log("quote snapshot rows matched", len(q), "of", len(target), "unique keys; files scanned", scanned)
    m = nba.merge(q, on="k", how="left")

    # --- pid mapping: fbq795 ticker->pid, fallback pid_names by normalized player
    f795 = pd.read_parquet(FR / "fbq795_work/f3_panel.parquet", columns=["ticker", "pid", "player", "team", "gid", "injury_status"])
    f795 = f795.drop_duplicates("ticker")
    m = m.merge(f795.rename(columns={"pid": "pid795", "player": "player795", "team": "team795",
                                     "gid": "gid795", "injury_status": "inj795"}),
                on="ticker", how="left")
    pidn = pd.read_parquet(FR / "fbq795_work/pid_names.parquet")
    pidn["nn"] = pidn["nm"].map(norm_name)
    name2pid = pidn.drop_duplicates("nn").set_index("nn")["pid"].to_dict()
    m["player_best"] = m["player_q"].fillna(m["player795"]).fillna(m["player"])
    m["nn"] = m["player_best"].map(norm_name)
    m["pid"] = m["pid795"].astype(str).where(m["pid795"].notna() & (m["pid795"].astype(str) != "nan"), m["nn"].map(name2pid))
    m["pid"] = m["pid"].astype(str)
    m["team_best"] = m["team_q"].fillna(m["team795"]).astype(str)
    m["game_id"] = m["game_id_q"].astype(str).where(m["game_id_q"].notna(), m["gid795"].astype(str))
    m["game_key_best"] = m["game_key_q"].astype(str).where(m["game_key_q"].notna(), m["game_key"].astype(str))

    # --- game context
    g = pd.read_parquet(ROOT / "research/matchup_features/cos095b_impact/cache/games.parquet",
                        columns=["gid", "date", "season", "home", "away", "hs", "aws", "spread_home", "total"])
    g["gid"] = g["gid"].astype(str)
    g2 = g.drop_duplicates("gid")
    m = m.merge(g2.rename(columns={"gid": "game_id", "date": "game_date", "season": "game_season",
                                   "home": "home_team", "away": "away_team", "hs": "home_score",
                                   "aws": "away_score"}),
                on="game_id", how="left")
    m["is_home"] = (m["team_best"].astype(str) == m["home_team"].astype(str)).astype(float)
    m.loc[m["home_team"].isna(), "is_home"] = np.nan
    m["exp_home_margin"] = -pd.to_numeric(m["spread_home"], errors="coerce")
    m["exp_team_margin"] = np.where(m["is_home"] == 1, m["exp_home_margin"], -m["exp_home_margin"])
    log("coverage pid", float((m["pid"] != "None").mean()), "proj_min", float(m["proj_minutes"].notna().mean()),
        "injury", float(m["injury_status"].notna().mean()), "model_p", float(m["model_p_live"].notna().mean()),
        "spread", float(m["spread_home"].notna().mean()), "total", float(m["total"].notna().mean()),
        "same_date", float((m["game_date"].astype(str) == m["date"].astype(str)).mean()))

    keep = ["ticker", "side", "sport", "series", "market_type", "game_key_best", "player_best", "team_best", "pid",
            "line", "bid", "ask", "mid", "fair", "hit", "y_yes", "date", "mt", "spread", "fee", "cost",
            "snapshot_ts_utc", "game_id", "game_date", "game_season", "home_team", "away_team",
            "home_score", "away_score", "spread_home", "total", "is_home", "exp_home_margin", "exp_team_margin",
            "proj_minutes", "injury_status", "model_p_live", "model_p_live_raw", "minutes_to_tip_q", "yes_p_raw",
            "main_line_rank"]
    keep = [c for c in keep if c in m.columns]
    out = m[keep].rename(columns={"game_key_best": "game_key", "player_best": "player", "team_best": "team"}).copy()
    for c in ["line", "bid", "ask", "mid", "fair", "hit", "y_yes", "mt", "spread", "fee", "cost", "spread_home",
              "total", "proj_minutes", "model_p_live", "model_p_live_raw", "exp_home_margin", "exp_team_margin"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out.to_parquet(IN / "f3_legs.parquet", index=False)
    log("wrote f3_legs", out.shape)
    return {"f3_rows": int(len(out)), "f3_tickers": int(out["ticker"].nunique()),
            "f3_dates": int(out["date"].nunique()), "f3_date_min": str(out["date"].min()),
            "f3_date_max": str(out["date"].max()),
            "quote_snapshot_matched": int(len(q)),
            "pid_missing": int((out["pid"].isin(["None", "nan", ""]) | out["pid"].isna()).sum()),
            "proj_minutes_missing": int(out["proj_minutes"].isna().sum()),
            "model_p_live_missing": int(out["model_p_live"].isna().sum()),
            "spread_missing": int(out["spread_home"].isna().sum()),
            "game_date_match_frac": float((out["game_date"].astype(str) == out["date"].astype(str)).mean()),
            "is_home_nan": int(out["is_home"].isna().sum())}


def stage_hist():
    cols = ["gid", "pid", "date_et", "season", "market", "player", "team", "opp", "line", "actual", "over",
            "nv_over", "n_prior", "mean_stat", "med_stat", "sd_stat", "cv", "z_mean", "min_mean", "min_sd",
            "pct_min24", "pct_min20", "p_min_lt24", "p_min_lt20", "prior_over_main", "home", "rest_days", "b2b",
            "three_in_four", "rest_adv", "margin_actual", "blowout_sens", "dvp_stat", "t_pace", "ot_pace",
            "pace_game", "spread_proxy_home", "blowout_proxy", "blowout_rate_prior", "t_net_rtg", "ot_net_rtg",
            "t_blowout_game", "t_garbage_game", "starter_pf", "posg_pf", "arch_pf", "p_pf36", "pf_actual",
            "min_actual", "alt_line_yes_1", "hit_yes_1", "alt_line_yes_2", "hit_yes_2", "alt_line_yes_3",
            "hit_yes_3", "alt_line_yes_4", "hit_yes_4", "alt_line_yes_5", "hit_yes_5", "alt_line_yes_6",
            "hit_yes_6", "alt_line_no_1", "hit_no_1", "alt_line_no_2", "hit_no_2", "alt_line_no_3", "hit_no_3",
            "alt_line_no_4", "hit_no_4", "alt_line_no_5", "hit_no_5", "alt_line_no_6", "hit_no_6"]
    fs = pd.read_parquet(ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet", columns=cols)
    fs["gid"] = fs["gid"].astype(str)
    fs["pid"] = fs["pid"].astype(str)
    fs["date_et"] = fs["date_et"].astype(str)
    fs = fs[fs["date_et"] <= "2026-12-02"].copy()
    fs.to_parquet(IN / "hist_props.parquet", index=False)
    log("wrote hist_props", fs.shape, "seasons", fs["season"].value_counts().to_dict(),
        "dates", fs["date_et"].min(), fs["date_et"].max())

    g = pd.read_parquet(ROOT / "research/matchup_features/cos095b_impact/cache/games.parquet",
                        columns=["gid", "date", "season", "home", "away", "hs", "aws", "spread_home", "total"])
    g["gid"] = g["gid"].astype(str)
    g["date"] = g["date"].astype(str)
    gh = g[(g["date"] <= "2026-12-02") & g["hs"].notna() & g["spread_home"].notna()].copy()
    gh.to_parquet(IN / "hist_games.parquet", index=False)
    log("wrote hist_games", gh.shape, "date", gh["date"].min(), gh["date"].max())

    b = pd.read_parquet(FR / "fbq793_work/inputs/box_all.parquet",
                        columns=["season", "gid", "date_et", "pid", "team", "opp", "posg", "starter", "dnp",
                                 "min", "pts", "reb", "ast", "tpm", "fga", "fta", "oreb", "tov", "pf", "pm"])
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str)
    b = b[b["date_et"] <= "2026-12-23"].copy()
    b.to_parquet(IN / "box_player.parquet", index=False)
    log("wrote box_player", b.shape, "date", b["date_et"].min(), b["date_et"].max(),
        "seasons", b["season"].value_counts().to_dict())
    return {"hist_props_rows": int(len(fs)), "hist_props_dates": int(fs["date_et"].nunique()),
            "hist_props_seasons": fs["season"].value_counts().to_dict(),
            "hist_games_rows": int(len(gh)), "box_player_rows": int(len(b)),
            "box_player_date_max": str(b["date_et"].max())}


def main():
    meta = {"generated_utc": pd.Timestamp.utcnow().isoformat(), "max_eval_date": MAX_DATE}
    meta.update(stage_f3())
    meta.update(stage_hist())
    with open(WORK / "stage_meta.json", "w") as fh:
        json.dump(meta, fh, indent=2, default=str)
    log("DONE", json.dumps(meta, default=str)[:800])


if __name__ == "__main__":
    main()
