#!/usr/bin/env python3
"""FBQ-974: Gap-dependent shrinkage toward market on real selected Kalshi legs.

Research only. No bets, no trading APIs, no live model changes, no SQLite writes.
Modes:
  --prep      Build compact panels locally (bounded memory) into fbq974_work/inputs
  --run       Run walk-forward fits, bootstraps and feature tests on compact inputs
  --finalize  Build final JSON + Markdown report from results JSON
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm

SEED = 974
B = 2000
FEE_RATE = 0.07
MIN_TRAIN = 200

BASE = Path("/workspace/master-betting")
WORK = BASE / "research/freebuff_runs/fbq974_work"
IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(WORK / "inputs")))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(BASE / "research/freebuff_runs")))
OUT_DIR.mkdir(parents=True, exist_ok=True)

MON = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
KALSHI2PBP = {
    "ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
    "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS",
    "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL", "MEM": "MEM",
    "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NOP": "NO", "NYK": "NY",
    "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR",
    "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTAH", "WAS": "WSH",
}
MKT_MAP = {"pts": "player_points", "reb": "player_rebounds",
           "ast": "player_assists", "tpm": "player_threes"}


def tick_date(t: str):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", t or "")
    if not m:
        return None
    mm = MON.get(m.group(2))
    if not mm:
        return None
    return f"20{int(m.group(1)):02d}-{mm:02d}-{int(m.group(3)):02d}"


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)


def brier(p, y):
    return float(np.mean((clip_p(p) - np.asarray(y, dtype=float)) ** 2))


def logloss(p, y):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece(p, y, bins=10):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    edges = np.linspace(0, 1, bins + 1)
    out = 0.0
    for i in range(bins):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & ((p < hi) if i < bins - 1 else (p <= hi))
        if m.any():
            out += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(out)


def taker_fee_exact(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def jclean(x):
    if isinstance(x, dict):
        return {str(k): jclean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jclean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        v = float(x)
        return None if not math.isfinite(v) else v
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, float):
        return None if not math.isfinite(x) else x
    return x


# ---------------------------------------------------------------- prep


def prep_real_panel():
    src = BASE / "data/real_kalshi_combos.jsonl"
    lg = []
    other_rows = []
    with open(src) as f:
        for i, line in enumerate(f):
            d = json.loads(line)
            if d.get("row_type") == "leg_grades":
                lg.append((i, d))
            else:
                other_rows.append(d)
    # placement timestamps from ticket rows keyed by ticker
    place_ts = {}
    for d in other_rows:
        t = d.get("ticker")
        if not t or t in place_ts:
            continue
        v = d.get("placed_at") or d.get("ts_pt") or d.get("placed_pt") or d.get("placed")
        if isinstance(v, str) and len(v) >= 16:
            place_ts[str(t)] = v
    # union-find over regrade/correction chains
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for i, d in lg:
        r = str(d.get("ref_id")) + f"#{i}"
        find(r)
        for k in ("supersedes_ref_id", "corrects_ref_id"):
            if d.get(k):
                union(r, str(d[k]))
    comp = defaultdict(list)
    for i, d in lg:
        comp[find(str(d.get("ref_id")) + f"#{i}")].append((i, d))
    recs = []
    for root, items in comp.items():
        items = sorted(items, key=lambda x: (x[1].get("graded_at") or "", x[0]))
        byleg = {}
        for i, d in items:
            for l in d.get("legs") or []:
                if not isinstance(l, dict):
                    continue
                t = l.get("market_ticker")
                if not t:
                    continue
                cur = byleg.setdefault(t, {"ticker": t, "ticket_key": str(root),
                                           "graded_at": d.get("graded_at"),
                                           "placed_at": place_ts.get(str(d.get("ticker")))})
                if cur.get("placed_at") is None:
                    cur["placed_at"] = place_ts.get(str(d.get("ticker")))
                for k in ("model_p", "p_cal", "side_ask", "side", "series",
                          "sport_from_series", "sport", "outcome", "result",
                          "market_status", "expiration_value"):
                    v = l.get(k)
                    if v not in (None, ""):
                        if cur.get(k) in (None, "") or k in (
                                "outcome", "result", "market_status", "expiration_value"):
                            cur[k] = v
                cur["graded_at"] = d.get("graded_at")
        for l in byleg.values():
            recs.append(l)
    rows = []
    for l in recs:
        mp, pc, sa, oc = l.get("model_p"), l.get("p_cal"), l.get("side_ask"), l.get("outcome")
        if not (isinstance(mp, (int, float)) and isinstance(pc, (int, float))
                and isinstance(sa, (int, float))):
            continue
        if oc not in ("hit", "miss"):
            continue
        if not (0 < float(mp) < 1 and 0 < float(pc) < 1 and 0 < float(sa) < 1):
            continue
        t = l["ticker"]
        et = tick_date(t)
        if not et or et in ("2026-11-28", "2026-11-29"):
            continue
        parts = t.split("-")
        event_token = parts[1] if len(parts) > 1 else ""
        game_id = (parts[0] + "-" + parts[1]) if len(parts) > 1 else t
        rows.append({
            "et_date": et, "sport": l.get("sport_from_series") or l.get("sport"),
            "series": l.get("series") or parts[0], "side": l.get("side"),
            "ticker": t, "ticket_key": l["ticket_key"], "game_id": game_id,
            "event_token": event_token, "model_p": float(mp), "p_cal": float(pc),
            "side_ask": float(sa), "y": 1 if oc == "hit" else 0,
            "graded_at": l.get("graded_at"),
            "placed_at": l.get("placed_at"),
        })
    df = pd.DataFrame(rows)
    df["placed_ts"] = pd.to_datetime(df["placed_at"], errors="coerce", utc=True)
    df["placed_ts"] = df["placed_ts"].fillna(pd.to_datetime(df["et_date"], utc=True))
    df = df.sort_values(["et_date", "placed_ts", "ticket_key", "ticker"]).reset_index(drop=True)
    df["_order"] = np.arange(len(df))
    meta = {
        "source": str(src), "leg_grades_rows": len(lg),
        "unique_tickets": int(df["ticket_key"].nunique()),
        "panel_rows": int(len(df)),
        "et_dates": int(df["et_date"].nunique()),
        "date_min": str(df["et_date"].min()), "date_max": str(df["et_date"].max()),
        "unique_tickers": int(df["ticker"].nunique()),
        "placed_at_linked_rows": int(df["placed_at"].notna().sum()),
        "excluded_dates": ["2026-11-28", "2026-11-29"],
    }
    return df, meta


def prep_pbp_features(real: pd.DataFrame):
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='400MB'")
    pbp = BASE / "research/feature_mart/pbp"
    games = con.execute(
        f"select game_id, slate_date_et, home_abbrev, away_abbrev from '{pbp}/nba_games.parquet'"
    ).fetchdf()
    box = con.execute(
        f"select game_id, slate_date_et, team_id, team_abbrev, player_name, starter, "
        f"did_not_play, minutes_box, q1_minutes, pts, usage_proxy_per_min "
        f"from '{pbp}/nba_player_box.parquet'"
    ).fetchdf()
    plays = con.execute(
        f"select game_id, team_id, count(*) n_play from '{pbp}/nba_plays.parquet' group by 1,2"
    ).fetchdf()
    stints = con.execute(
        f"select game_id, team_id, median(duration_sec) med_stint from '{pbp}/nba_stints.parquet' "
        f"group by 1,2"
    ).fetchdf()
    box = box[box["minutes_box"].astype(float) > 0].copy()
    g = box.groupby(["game_id", "slate_date_et", "team_abbrev"])
    tg = pd.DataFrame({
        "starter_min_share": g.apply(lambda x: float(x.loc[x["starter"] == True, "minutes_box"].sum()
                                                      / max(x["minutes_box"].sum(), 1e-9)), include_groups=False),
        "q1_share": g.apply(lambda x: float(x["q1_minutes"].sum() / max(x["minutes_box"].sum(), 1e-9)),
                            include_groups=False),
        "bench_pts_share": g.apply(lambda x: float(x.loc[x["starter"] != True, "pts"].sum()
                                                   / max(x["pts"].sum(), 1e-9)), include_groups=False),
        "usage_disp": g["usage_proxy_per_min"].std(ddof=0),
    }).reset_index()
    team_map = box[["team_id", "team_abbrev"]].drop_duplicates().astype(str)
    plays = plays.astype({"team_id": str}).merge(team_map, on="team_id", how="left")
    plays = plays.rename(columns={"n_play": "pace_plays"})
    stints = stints.astype({"team_id": str}).merge(team_map, on="team_id", how="left")
    stints = stints.rename(columns={"med_stint": "stint_med"})
    tg = tg.merge(plays[["game_id", "team_abbrev", "pace_plays"]], on=["game_id", "team_abbrev"], how="left")
    tg = tg.merge(stints[["game_id", "team_abbrev", "stint_med"]], on=["game_id", "team_abbrev"], how="left")
    feats = ["starter_min_share", "q1_share", "bench_pts_share", "usage_disp", "pace_plays", "stint_med"]
    rows = []
    for team, gg in tg.sort_values(["slate_date_et", "game_id"]).groupby("team_abbrev"):
        for _, r in gg.iterrows():
            prior = gg[gg["slate_date_et"] < r["slate_date_et"]]
            if len(prior) == 0:
                continue
            out = {"slate_date_et": r["slate_date_et"], "team_abbrev": team}
            for f in feats:
                out["pbp_" + f + "_prior"] = float(pd.to_numeric(prior[f], errors="coerce").mean())
            rows.append(out)
    prior = pd.DataFrame(rows)
    # match real NBA rows on PBP dates
    real = real.copy()
    for f in feats:
        real["pbp_" + f + "_prior"] = np.nan
    pbp_dates = set(games["slate_date_et"].astype(str))
    prior_idx = prior.set_index(["slate_date_et", "team_abbrev"])
    match = 0
    matched_dates = Counter()
    for idx, r in real.iterrows():
        if r["sport"] != "nba":
            continue
        et = r["et_date"]
        if et not in pbp_dates:
            continue
        tok = str(r["event_token"])
        rest = tok[7:] if len(tok) > 7 else ""
        if len(rest) != 6:
            continue
        t1 = KALSHI2PBP.get(rest[:3])
        t2 = KALSHI2PBP.get(rest[3:])
        if not t1 or not t2:
            continue
        vals = {}
        ok_any = False
        for f in feats:
            vs = []
            for tt in (t1, t2):
                key = (et, tt)
                if key in prior_idx.index:
                    v = prior_idx.loc[key, "pbp_" + f + "_prior"]
                    if isinstance(v, pd.Series):
                        v = v.iloc[0]
                    if pd.notna(v):
                        vs.append(float(v))
            if vs:
                vals["pbp_" + f + "_prior"] = float(np.mean(vs))
                ok_any = True
        if ok_any:
            for k, v in vals.items():
                real.at[idx, k] = v
            match += 1
            matched_dates[et] += 1
    meta = {
        "pbp_source": str(pbp), "pbp_game_dates": sorted(pbp_dates),
        "pbp_box_rows_played": int(len(box)), "pbp_team_game_rows": int(len(tg)),
        "prior_team_date_rows": int(len(prior)),
        "matched_real_nba_rows": int(match),
        "matched_dates": dict(sorted(matched_dates.items())),
        "feature_defs": {
            "pbp_starter_min_share_prior": "nba_player_box: team starter minutes_box / team minutes_box, mean over prior PBP games strictly before ET slate date",
            "pbp_q1_share_prior": "nba_player_box: team q1_minutes / minutes_box, mean over prior games",
            "pbp_bench_pts_share_prior": "nba_player_box: non-starter pts / team pts, mean over prior games",
            "pbp_usage_disp_prior": "nba_player_box: population std of usage_proxy_per_min among players with minutes_box>0, mean over prior team games",
            "pbp_pace_plays_prior": "nba_plays: play count per team-game, mean over prior games",
            "pbp_stint_med_prior": "nba_stints: median duration_sec per team-game, mean over prior games",
            "join": "Kalshi event token team codes mapped to PBP team_abbrev; leg feature = mean of the two teams' prior values",
        },
    }
    return real, meta


def prep_hist_nba():
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='600MB'")
    src = BASE / "research/freebuff_runs/fs_parlay_legs.parquet"
    raw = con.execute(
        f"select season, date as et_date, gid as game_id, player_key, market, line, side, "
        f"ask, fair, hit, f_z from '{src}' "
        f"where sport='NBA' and price_source='consensus_main' and f_z is not null "
        f"and ask is not null and fair is not null and hit is not null"
    ).fetchdf()
    raw["et_date"] = raw["et_date"].astype(str)
    raw["season"] = raw["season"].astype(str)
    raw["model_p"] = np.where(raw["side"].astype(str).str.upper() == "YES",
                              norm.cdf(raw["f_z"]), 1.0 - norm.cdf(raw["f_z"]))
    raw["y"] = raw["hit"].astype(int)
    raw["ask"] = raw["ask"].astype(float)
    raw["fair"] = raw["fair"].astype(float)
    raw = raw[raw["y"].isin([0, 1]) & (raw["ask"] > 0) & (raw["ask"] < 1)
              & (raw["fair"] > 0) & (raw["fair"] < 1)]
    raw = raw[(raw["ask"] - raw["fair"]).abs() <= 0.05 + 1e-9].copy()
    raw["gap"] = raw["model_p"] - raw["fair"]
    raw = (raw.sort_values(["et_date", "game_id", "player_key", "market", "gap", "side"],
                           ascending=[True, True, True, True, False, True])
              .drop_duplicates(["et_date", "game_id", "player_key", "market"]).copy())
    raw = raw[raw["model_p"].between(0, 1) & raw["ask"].between(0, 1)].reset_index(drop=True)
    # verified prop_lines features (feature_mart copy of odds_hist.db:prop_lines, checked read-only)
    pl_path = BASE / "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet"
    pl = con.execute(
        f"select slate_date_et, lower(player) player_l, market, line, "
        f"avg(vig) odds_vig_mean, count(distinct book) odds_n_books, "
        f"avg(hours_before_commence) odds_snapshot_hrs "
        f"from '{pl_path}' group by 1,2,3,4"
    ).fetchdf()
    pl_sd = con.execute(
        f"select slate_date_et, lower(player) player_l, market, "
        f"stddev_pop(line) odds_line_sd "
        f"from '{pl_path}' group by 1,2,3"
    ).fetchdf()
    raw["player_l"] = raw["player_key"].astype(str).str.lower()
    raw["mkt_full"] = raw["market"].map(MKT_MAP)
    merged = raw.merge(pl, left_on=["et_date", "player_l", "mkt_full", "line"],
                       right_on=["slate_date_et", "player_l", "market", "line"],
                       how="left", suffixes=("", "_pl"))
    merged = merged.merge(pl_sd, left_on=["et_date", "player_l", "mkt_full"],
                          right_on=["slate_date_et", "player_l", "market"],
                          how="left", suffixes=("", "_sd"))
    meta = {
        "source": str(src), "rows": int(len(merged)),
        "seasons": sorted(merged["season"].unique().tolist()),
        "season_rows": {str(k): int(v) for k, v in merged["season"].value_counts().items()},
        "et_dates": int(merged["et_date"].nunique()),
        "games": int(merged.groupby(["et_date", "game_id"]).ngroups),
        "model_p_rule": "norm.cdf(f_z) for side YES, 1-norm.cdf(f_z) for NO (FBQ-952 rule)",
        "spread_filter": "abs(ask-fair)<=0.05", "translated_main_fair_used": 0,
        "odds_feature_match_rows": int(merged["odds_vig_mean"].notna().sum()),
        "odds_feature_defs": {
            "odds_vig_mean": "prop_lines: mean overround vig by ET date/player/market/line (verified read-only copy of data/odds_hist.db)",
            "odds_n_books": "prop_lines: distinct book count",
            "odds_line_sd": "prop_lines: population std of quoted line across rows",
            "odds_snapshot_hrs": "prop_lines: mean hours_before_commence of snapshot",
        },
    }
    keep = ["season", "et_date", "game_id", "player_key", "market", "line", "side",
            "model_p", "ask", "fair", "y", "odds_vig_mean", "odds_n_books",
            "odds_line_sd", "odds_snapshot_hrs"]
    return merged[keep].copy(), meta


def prep_hist_ncaab():
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='600MB'")
    src = BASE / "research/freebuff_runs/fs_parlay_legs.parquet"
    raw = con.execute(
        f"select season, date as et_date, gid as game_id, market, line, side, "
        f"ask, fair, hit, f_p_model from '{src}' "
        f"where sport='NCAAB' and price_source='book_game_contract' and f_p_model is not null "
        f"and ask is not null and fair is not null and hit is not null"
    ).fetchdf()
    raw["et_date"] = raw["et_date"].astype(str)
    raw["season"] = raw["season"].astype(str)
    raw["model_p"] = raw["f_p_model"].astype(float)
    raw["y"] = raw["hit"].astype(int)
    raw["ask"] = raw["ask"].astype(float)
    raw["fair"] = raw["fair"].astype(float)
    raw = raw[raw["y"].isin([0, 1]) & (raw["ask"] > 0) & (raw["ask"] < 1)
              & (raw["fair"] > 0) & (raw["fair"] < 1)]
    raw = raw[(raw["ask"] - raw["fair"]).abs() <= 0.05 + 1e-9].copy()
    raw["gap"] = raw["model_p"] - raw["fair"]
    raw = (raw.sort_values(["et_date", "game_id", "market", "line", "gap", "side"],
                           ascending=[True, True, True, True, False, True])
              .drop_duplicates(["et_date", "game_id", "market", "line"]).copy())
    raw = raw[raw["model_p"].between(0, 1)].reset_index(drop=True)
    meta = {
        "source": str(src), "rows": int(len(raw)),
        "seasons": sorted(raw["season"].unique().tolist()),
        "season_rows": {str(k): int(v) for k, v in raw["season"].value_counts().items()},
        "et_dates": int(raw["et_date"].nunique()),
        "note": "NCAAB book_game_contract real-vig proxy; all candidate legs (not selected tickets)",
    }
    keep = ["season", "et_date", "game_id", "market", "line", "side", "model_p", "ask", "fair", "y"]
    return raw[keep].copy(), meta


def do_prep():
    inp = WORK / "inputs"
    inp.mkdir(parents=True, exist_ok=True)
    real, real_meta = prep_real_panel()
    real, pbp_meta = prep_pbp_features(real)
    hist_nba, hist_nba_meta = prep_hist_nba()
    hist_ncaab, hist_ncaab_meta = prep_hist_ncaab()
    real.to_parquet(inp / "real_panel.parquet", index=False)
    hist_nba.to_parquet(inp / "hist_nba.parquet", index=False)
    hist_ncaab.to_parquet(inp / "hist_ncaab.parquet", index=False)
    split = json.loads((BASE / "research/freebuff_runs/fbq911_canonical_dec2026_split.json").read_text())
    (inp / "split_b.json").write_text(json.dumps(split["designs"]["B"], indent=1))
    meta = {"real_panel": real_meta, "pbp_features": pbp_meta,
            "hist_nba": hist_nba_meta, "hist_ncaab": hist_ncaab_meta}
    (WORK / "prep_meta.json").write_text(json.dumps(jclean(meta), indent=1))
    print(json.dumps(jclean({k: {kk: vv for kk, vv in v.items()
                                 if kk not in ("feature_defs", "odds_feature_defs")}
                              for k, v in meta.items()}), indent=1))


# ---------------------------------------------------------------- analysis helpers


def cluster_boot_ratio(clusters, diff, B=B, seed=SEED):
    """Cluster bootstrap of weighted mean / ratio sum(diff)/sum(w) (w=1 default)."""
    g = pd.DataFrame({"c": clusters, "d": diff}).groupby("c")["d"].agg(["sum", "count"])
    if len(g) < 2:
        return {"mean": float(np.mean(diff)), "ci": [None, None], "p": 1.0,
                "n_clusters": int(len(g))}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(B, len(g)))
    sums = g["sum"].to_numpy()[idx].sum(axis=1)
    cnts = g["count"].to_numpy()[idx].sum(axis=1)
    boot = sums / np.maximum(cnts, 1)
    mean = float(np.sum(diff) / len(diff))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = 2.0 * min((np.sum(boot <= 0) + 1) / (B + 1), (np.sum(boot >= 0) + 1) / (B + 1))
    return {"mean": mean, "ci": [float(lo), float(hi)], "p": float(min(1.0, p)),
            "n_clusters": int(len(g))}


def metric_diff_stats(df, pa_col, pb_col, metric, seed=SEED):
    d = df[["et_date", "game_id", pa_col, pb_col, "y"]].copy()
    pa = clip_p(d[pa_col].to_numpy())
    pb = clip_p(d[pb_col].to_numpy())
    y = d["y"].to_numpy(dtype=float)
    if metric == "brier":
        diff = (pa - y) ** 2 - (pb - y) ** 2
    else:
        diff = (-(y * np.log(pa) + (1 - y) * np.log(1 - pa))
                + (y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    dd = pd.DataFrame({"et_date": d["et_date"].astype(str), "game_id": d["game_id"].astype(str),
                       "diff": diff})
    date_s = cluster_boot_ratio(dd["et_date"], dd["diff"].to_numpy(), seed=seed)
    game_s = cluster_boot_ratio(dd["game_id"], dd["diff"].to_numpy(), seed=seed + 7)
    return {
        "delta": float(np.mean(diff)), "n": int(len(diff)),
        "dates": int(dd["et_date"].nunique()), "games": int(dd["game_id"].nunique()),
        "ci_date": date_s["ci"], "p_date": date_s["p"], "n_date_clusters": date_s["n_clusters"],
        "ci_game": game_s["ci"], "p_game": game_s["p"], "n_game_clusters": game_s["n_clusters"],
        "p_cons": max(date_s["p"], game_s["p"]),
        "sig_better": bool(date_s["ci"][1] is not None and date_s["ci"][1] < 0
                           and game_s["ci"][1] is not None and game_s["ci"][1] < 0),
        "sig_worse": bool(date_s["ci"][0] is not None and date_s["ci"][0] > 0
                          and game_s["ci"][0] is not None and game_s["ci"][0] > 0),
    }


def fit_lambda(train, target_col="p_cal", gap_col="gap"):
    sports = sorted(train["sport"].astype(str).unique().tolist()) if "sport" in train.columns else ["ALL"]
    counts = train["sport"].astype(str).value_counts().to_dict() if "sport" in train.columns else {"ALL": len(train)}
    sport_list = [s for s in sports if counts.get(s, 0) >= 30]
    gbar = float(train[gap_col].mean())
    g = (train[gap_col].to_numpy(dtype=float) - gbar)
    la = logit(clip_p(train["side_ask"].to_numpy() if "side_ask" in train.columns else train["ask"].to_numpy()))
    lp = logit(clip_p(train[target_col].to_numpy()))
    y = train["y"].to_numpy(dtype=float)
    sp = train["sport"].astype(str).to_numpy() if "sport" in train.columns else np.array(["ALL"] * len(train))
    sidx = np.array([sport_list.index(s) if s in sport_list else -1 for s in sp])

    def negll(params):
        a_pool, b = params[0], params[1]
        a_s = params[2:]
        a = np.where(sidx >= 0, a_s[np.clip(sidx, 0, max(len(a_s) - 1, 0))] if len(a_s) else a_pool, a_pool)
        w = expit(a + b * g)
        lp2 = la + w * (lp - la)
        p = expit(lp2)
        p = np.clip(p, 1e-9, 1 - 1e-9)
        pen = 1e-6 * float(np.sum(np.square(params[1:])))
        return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) + pen

    x0 = np.zeros(2 + len(sport_list))
    x0[0] = 2.0  # prior weight ~0.88 on model
    bounds = [(-6.0, 6.0), (-50.0, 50.0)] + [(-6.0, 6.0)] * len(sport_list)
    res = minimize(negll, x0, method="L-BFGS-B", bounds=bounds)
    params = res.x

    def predict(df):
        gg = df[gap_col].to_numpy(dtype=float) - gbar
        la_ = logit(clip_p(df["side_ask"].to_numpy() if "side_ask" in df.columns else df["ask"].to_numpy()))
        lp_ = logit(clip_p(df[target_col].to_numpy()))
        if "sport" in df.columns and sport_list:
            a = np.array([params[2 + sport_list.index(s)] if s in sport_list else params[0]
                          for s in df["sport"].astype(str)])
        else:
            a = np.full(len(df), params[0])
        w = expit(a + params[1] * gg)
        return expit(la_ + w * (lp_ - la_)), w

    return {
        "a_pool": float(params[0]), "b": float(params[1]),
        "sport_intercepts": {s: float(params[2 + i]) for i, s in enumerate(sport_list)},
        "gap_mean": gbar, "n_train": int(len(train)), "optimizer_ok": bool(res.success),
    }, predict


def roi_block(df, select_mask, seed=SEED, price_col="side_ask"):
    d = df.copy()
    ask = d[price_col].to_numpy(dtype=float)
    fee = taker_fee_exact(ask)
    cost = ask + fee
    y = d["y"].to_numpy(dtype=float)
    d["cost"] = cost
    d["profit"] = y - cost
    sel = np.asarray(select_mask, dtype=bool)
    out = {"n_selected": int(sel.sum()), "n_pool": int(len(d)),
           "dates_selected": int(d.loc[sel, "et_date"].nunique()) if sel.any() else 0,
           "games_selected": int(d.loc[sel, "game_id"].nunique()) if sel.any() else 0}
    if sel.sum() == 0:
        out.update({"roi": None, "ci_date": [None, None], "ci_game": [None, None],
                    "p_date": 1.0, "p_game": 1.0, "mean_p": None, "hit": None,
                    "placebo_roi": None, "diff_roi": None, "diff_ci_date": [None, None]})
        return out
    ds = d[sel].copy()
    out["roi"] = float(ds["profit"].sum() / ds["cost"].sum())
    out["mean_p"] = float(ds["p_select"].mean()) if "p_select" in ds.columns else None
    out["hit"] = float(ds["y"].mean())
    out["mean_ask"] = float(ds[price_col].mean())
    # date-clustered ROI bootstrap
    g = ds.groupby("et_date")[["profit", "cost"]].sum().reset_index()
    if len(g) >= 2:
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, len(g), size=(B, len(g)))
        ps = g["profit"].to_numpy()[idx].sum(axis=1)
        cs = np.maximum(g["cost"].to_numpy()[idx].sum(axis=1), 1e-12)
        boot = ps / cs
        out["ci_date"] = [float(x) for x in np.percentile(boot, [2.5, 97.5])]
        out["p_date"] = float(min(1.0, 2 * min((np.sum(boot <= 0) + 1) / (B + 1),
                                               (np.sum(boot >= 0) + 1) / (B + 1))))
    else:
        out["ci_date"] = [None, None]
        out["p_date"] = 1.0
    g2 = ds.groupby("game_id")[["profit", "cost"]].sum().reset_index()
    if len(g2) >= 2:
        rng = np.random.default_rng(seed + 11)
        idx = rng.integers(0, len(g2), size=(B, len(g2)))
        ps = g2["profit"].to_numpy()[idx].sum(axis=1)
        cs = np.maximum(g2["cost"].to_numpy()[idx].sum(axis=1), 1e-12)
        boot = ps / cs
        out["ci_game"] = [float(x) for x in np.percentile(boot, [2.5, 97.5])]
        out["p_game"] = float(min(1.0, 2 * min((np.sum(boot <= 0) + 1) / (B + 1),
                                               (np.sum(boot >= 0) + 1) / (B + 1))))
    else:
        out["ci_game"] = [None, None]
        out["p_game"] = 1.0
    # price-matched placebo (same cent ask bin, sampled from non-selected pool)
    pool = d[~sel]
    if len(pool) > 0:
        rng = np.random.default_rng(seed + 23)
        pool = pool.copy()
        pool["bin"] = np.rint(pool[price_col].to_numpy() * 100).astype(int)
        ds = ds.copy()
        ds["bin"] = np.rint(ds[price_col].to_numpy() * 100).astype(int)
        by_bin = {int(b): v for b, v in pool.groupby("bin")}
        all_bins = sorted(by_bin)
        pick = []
        for b in ds["bin"].to_numpy():
            cand = by_bin.get(int(b))
            if cand is None or len(cand) == 0:
                nb = min(all_bins, key=lambda x: abs(x - int(b)))
                cand = by_bin[nb]
            pick.append(cand.iloc[int(rng.integers(0, len(cand)))])
        # rebuild via positional sampling to avoid index issues
        pool_reset = pool.reset_index(drop=True)
        by_bin = {int(b): np.array(v.index) for b, v in pool_reset.groupby("bin")}
        all_bins = sorted(by_bin)
        rows_pl = []
        for b in ds["bin"].to_numpy():
            cand = by_bin.get(int(b))
            if cand is None or len(cand) == 0:
                nb = min(all_bins, key=lambda x: abs(x - int(b)))
                cand = by_bin[nb]
            rows_pl.append(pool_reset.iloc[int(cand[rng.integers(0, len(cand))])])
        pl = pd.DataFrame(rows_pl).reset_index(drop=True)
        out["placebo_roi"] = float(pl["profit"].sum() / pl["cost"].sum())
        match = pd.DataFrame({
            "et_date": ds["et_date"].astype(str).to_numpy(),
            "game_id": ds["game_id"].astype(str).to_numpy(),
            "pn": ds["profit"].to_numpy(), "cn": ds["cost"].to_numpy(),
            "pp": pl["profit"].to_numpy(), "cp": pl["cost"].to_numpy(),
        })
        match["diff"] = match["pn"] / match["cn"] - match["pp"] / match["cp"]
        gd = match.groupby("et_date")[["pn", "cn", "pp", "cp"]].sum().reset_index()
        if len(gd) >= 2:
            rng2 = np.random.default_rng(seed + 29)
            idx = rng2.integers(0, len(gd), size=(B, len(gd)))
            bs = (gd["pn"].to_numpy()[idx].sum(axis=1) / np.maximum(gd["cn"].to_numpy()[idx].sum(axis=1), 1e-12)
                  - gd["pp"].to_numpy()[idx].sum(axis=1) / np.maximum(gd["cp"].to_numpy()[idx].sum(axis=1), 1e-12))
            out["diff_roi"] = out["roi"] - out["placebo_roi"]
            out["diff_ci_date"] = [float(x) for x in np.percentile(bs, [2.5, 97.5])]
        else:
            out["diff_roi"] = out["roi"] - out["placebo_roi"]
            out["diff_ci_date"] = [None, None]
    return out


def eval_predictions(df, cols, label, seed=SEED):
    """Calibration summary for prediction columns on a scored frame."""
    out = {"label": label, "n": int(len(df)),
           "dates": int(df["et_date"].nunique()),
           "games": int(df["game_id"].nunique()),
           "hit": float(df["y"].mean()),
           "models": {}}
    for c in cols:
        p = df[c].to_numpy()
        out["models"][c] = {
            "mean_p": float(np.mean(p)), "brier": brier(p, df["y"]),
            "logloss": logloss(p, df["y"]), "ece": ece(p, df["y"]),
        }
    return out


def feature_wf_test(df, feat, base_col, date_col="et_date", season_col=None):
    from sklearn.linear_model import LogisticRegression
    d = df[df[feat].notna()].copy()
    if len(d) < 100 or d[feat].nunique() < 5:
        return None
    dates = sorted(d[date_col].astype(str).unique().tolist())
    preds = []
    for i, dt_ in enumerate(dates):
        if season_col is not None:
            # historical WF by season: train strictly earlier seasons
            test = d[d[date_col] == dt_]
            if test.empty:
                continue
            # handled at fold level instead
        train = d[d[date_col] < dt_]
        test = d[d[date_col] == dt_]
        if len(train) < MIN_TRAIN or len(test) == 0 or train["y"].nunique() < 2:
            continue
        mu = float(train[feat].mean())
        sd = float(train[feat].std(ddof=0))
        if not math.isfinite(sd) or sd <= 1e-9:
            continue
        ztr = (train[feat].to_numpy(dtype=float) - mu) / sd
        zte = (test[feat].to_numpy(dtype=float) - mu) / sd
        xb_tr = logit(clip_p(train[base_col].to_numpy())).reshape(-1, 1)
        xb_te = logit(clip_p(test[base_col].to_numpy())).reshape(-1, 1)
        ytr = train["y"].to_numpy(dtype=int)
        base = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)
        base.fit(xb_tr, ytr)
        fm = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)
        fm.fit(np.column_stack([xb_tr, ztr]), ytr)
        t = pd.DataFrame({
            "et_date": test["et_date"].astype(str).to_numpy(),
            "game_id": test["game_id"].astype(str).to_numpy(),
            "y": test["y"].to_numpy(),
            "pred_base": base.predict_proba(xb_te)[:, 1],
            "pred_feat": fm.predict_proba(np.column_stack([xb_te, zte]))[:, 1],
        })
        preds.append(t)
    if not preds:
        return {"cell": feat, "status": "insufficient_prior_history", "n": 0}
    p = pd.concat(preds, ignore_index=True)
    if len(p) < 50 or p["et_date"].nunique() < 2:
        return {"cell": feat, "status": "insufficient_oos", "n": int(len(p)),
                "dates": int(p["et_date"].nunique())}
    br = metric_diff_stats(p, "pred_feat", "pred_base", "brier")
    ll = metric_diff_stats(p, "pred_feat", "pred_base", "logloss")
    return {
        "cell": feat, "status": "tested", "n": int(len(p)),
        "dates": int(p["et_date"].nunique()), "games": int(p["game_id"].nunique()),
        "date_min": str(p["et_date"].min()), "date_max": str(p["et_date"].max()),
        "brier_delta": br["delta"], "brier_ci_date": br["ci_date"], "brier_ci_game": br["ci_game"],
        "brier_p_cons": br["p_cons"], "brier_sig_better": br["sig_better"],
        "logloss_delta": ll["delta"], "logloss_ci_date": ll["ci_date"],
        "logloss_ci_game": ll["ci_game"], "logloss_p_cons": ll["p_cons"],
        "logloss_sig_better": ll["sig_better"],
        "p_cons": max(br["p_cons"], ll["p_cons"]),
    }


def feature_wf_season(df, feat, base_col="model_p"):
    from sklearn.linear_model import LogisticRegression
    d = df[df[feat].notna()].copy()
    if len(d) < 100 or d[feat].nunique() < 5:
        return {"cell": feat, "status": "insufficient_rows", "n": int(len(d))}
    seasons = sorted(d["season"].astype(str).unique().tolist())
    preds = []
    for test_season in seasons[1:]:
        train = d[d["season"].astype(str) < test_season]
        test = d[d["season"].astype(str) == test_season]
        if len(train) < MIN_TRAIN or len(test) == 0 or train["y"].nunique() < 2:
            continue
        mu = float(train[feat].mean())
        sd = float(train[feat].std(ddof=0))
        if not math.isfinite(sd) or sd <= 1e-9:
            continue
        ztr = (train[feat].to_numpy(dtype=float) - mu) / sd
        zte = (test[feat].to_numpy(dtype=float) - mu) / sd
        xb_tr = logit(clip_p(train[base_col].to_numpy())).reshape(-1, 1)
        xb_te = logit(clip_p(test[base_col].to_numpy())).reshape(-1, 1)
        ytr = train["y"].to_numpy(dtype=int)
        base = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)
        base.fit(xb_tr, ytr)
        fm = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)
        fm.fit(np.column_stack([xb_tr, ztr]), ytr)
        preds.append(pd.DataFrame({
            "et_date": test["et_date"].astype(str).to_numpy(),
            "game_id": test["game_id"].astype(str).to_numpy(),
            "y": test["y"].to_numpy(),
            "pred_base": base.predict_proba(xb_te)[:, 1],
            "pred_feat": fm.predict_proba(np.column_stack([xb_te, zte]))[:, 1],
            "test_season": test_season,
        }))
    if not preds:
        return {"cell": feat, "status": "insufficient_prior_history", "n": 0}
    p = pd.concat(preds, ignore_index=True)
    if len(p) < 50:
        return {"cell": feat, "status": "insufficient_oos", "n": int(len(p))}
    br = metric_diff_stats(p, "pred_feat", "pred_base", "brier")
    ll = metric_diff_stats(p, "pred_feat", "pred_base", "logloss")
    return {
        "cell": feat, "status": "tested", "n": int(len(p)),
        "dates": int(p["et_date"].nunique()), "games": int(p["game_id"].nunique()),
        "seasons": sorted(p["test_season"].unique().tolist()),
        "brier_delta": br["delta"], "brier_ci_date": br["ci_date"], "brier_ci_game": br["ci_game"],
        "brier_p_cons": br["p_cons"], "brier_sig_better": br["sig_better"],
        "logloss_delta": ll["delta"], "logloss_ci_date": ll["ci_date"],
        "logloss_ci_game": ll["ci_game"], "logloss_p_cons": ll["p_cons"],
        "logloss_sig_better": ll["sig_better"],
        "p_cons": max(br["p_cons"], ll["p_cons"]),
    }


def bh_holm(cells):
    """cells: list of dicts with name, p. Returns adjustments appended."""
    valid = [c for c in cells if isinstance(c.get("p"), (int, float)) and math.isfinite(c["p"])]
    valid = sorted(valid, key=lambda c: c["p"])
    m = len(valid)
    if m == 0:
        return cells
    # BH
    prev = 1.0
    for i in range(m - 1, -1, -1):
        q = min(prev, valid[i]["p"] * m / (i + 1))
        valid[i]["bh_q"] = float(q)
        prev = q
    # Holm
    run = 0.0
    for i, c in enumerate(valid):
        run = max(run, min(1.0, (m - i) * c["p"]))
        c["holm"] = float(run)
    for c in cells:
        c.setdefault("bh_q", None)
        c.setdefault("holm", None)
    return cells


# ---------------------------------------------------------------- main analysis


def run_analysis():
    real = pd.read_parquet(IN_DIR / "real_panel.parquet")
    hist_nba = pd.read_parquet(IN_DIR / "hist_nba.parquet")
    hist_ncaab = pd.read_parquet(IN_DIR / "hist_ncaab.parquet")
    split_b = json.loads((IN_DIR / "split_b.json").read_text())
    prep_meta = {}
    for pm in (IN_DIR / "prep_meta.json", WORK / "prep_meta.json"):
        if pm.exists():
            prep_meta = json.loads(pm.read_text())
            break

    for df in (real, hist_nba, hist_ncaab):
        df["et_date"] = df["et_date"].astype(str)
        df["game_id"] = df["game_id"].astype(str)

    real["gap"] = (real["model_p"] - real["side_ask"]).abs()
    hist_nba["gap"] = (hist_nba["model_p"] - hist_nba["ask"]).abs()
    hist_ncaab["gap"] = (hist_ncaab["model_p"] - hist_ncaab["ask"]).abs()
    real_nba = real[real["sport"] == "nba"].copy()

    results = {
        "study": "FBQ-974", "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "prep_meta": prep_meta,
        "declared_primary": "canonical FBQ-911 Design B folds, real selected-leg panel, "
                            "walk-forward lambda(gap, sport) shrinkage vs p_cal (log-loss primary, Brier co-primary)",
        "guardrails": {
            "translated_main_fair_used": 0,
            "kalshi_asks_only_for_real_panel": True,
            "exact_ceil_fee": "ceil(0.07*p*(1-p)*100)/100 per contract",
            "spread_verifiable_on_selected_panel": False,
            "spread_note": "real_kalshi_combos leg_grades carries recorded side_ask but no bid/spread; spread<=0.05 cannot be verified on this panel",
            "b1_market_close_available": False,
            "kalshi_mid_available": False,
            "maker_roi_claim": False,
            "no_nov28_29_fit": True,
        },
    }

    all_cells = []   # for BH/Holm
    pred_frames = {}

    # ---------- A. canonical Design B folds on real selected legs
    folds = split_b.get("folds", [])
    oos_parts = []
    fold_meta = []
    for f in folds:
        tr = real[(real["et_date"] >= f["train_start"]) & (real["et_date"] <= f["train_end"])].copy()
        te = real[(real["et_date"] >= f["test_start"]) & (real["et_date"] <= f["test_end"])].copy()
        if len(tr) < MIN_TRAIN or len(te) == 0:
            fold_meta.append({"fold": f["fold"], "skipped": True, "train_n": int(len(tr)),
                              "test_n": int(len(te))})
            continue
        params, predict = fit_lambda(tr, target_col="p_cal", gap_col="gap")
        ps, w = predict(te)
        te["p_shrink"] = ps
        te["w_model"] = w
        te["fold"] = int(f["fold"])
        te["fold_name"] = f"f3_B_fold{f['fold']}"
        oos_parts.append(te)
        fold_meta.append({"fold": f["fold"], "name": f"f3_B_fold{f['fold']}",
                          "train_start": f["train_start"], "train_end": f["train_end"],
                          "test_start": f["test_start"], "test_end": f["test_end"],
                          "train_n": int(len(tr)), "test_n": int(len(te)),
                          "train_dates": int(tr["et_date"].nunique()),
                          "test_dates": int(te["et_date"].nunique()),
                          "params": params,
                          "test_mean_w_model": float(np.mean(w)),
                          "test_mean_gap": float(te["gap"].mean()),
                          "brier": {"p_shrink": brier(ps, te["y"]), "p_cal": brier(te["p_cal"], te["y"]),
                                    "model_p": brier(te["model_p"], te["y"]),
                                    "side_ask": brier(te["side_ask"], te["y"])},
                          "logloss": {"p_shrink": logloss(ps, te["y"]), "p_cal": logloss(te["p_cal"], te["y"]),
                                      "model_p": logloss(te["model_p"], te["y"]),
                                      "side_ask": logloss(te["side_ask"], te["y"])}})
    oos = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame()
    results["f3_canonical_folds"] = fold_meta
    if len(oos):
        results["f3_canonical_summary"] = eval_predictions(
            oos, ["p_shrink", "p_cal", "model_p", "side_ask"], "f3_canonical_oos")
        cells = []
        for metric in ("logloss", "brier"):
            for base in ("p_cal", "side_ask", "model_p"):
                st = metric_diff_stats(oos, "p_shrink", base, metric, seed=SEED)
                name = f"f3canonical_shrink_minus_{base}_{metric}"
                cells.append({"name": name, "metric": metric, "baseline": base,
                              "p": st["p_cons"], **st})
        results["f3_canonical_diffs"] = cells
        all_cells.extend(cells)
        # flips
        sel_cal = (oos["p_cal"] > oos["side_ask"]).to_numpy()
        sel_shr = (oos["p_shrink"] > oos["side_ask"]).to_numpy()
        flips = {
            "n_oos_legs": int(len(oos)),
            "p_cal_positive_edge": int(sel_cal.sum()),
            "p_shrink_positive_edge": int(sel_shr.sum()),
            "flipped_positive_to_nonpositive": int((sel_cal & ~sel_shr).sum()),
            "flipped_nonpositive_to_positive": int((~sel_cal & sel_shr).sum()),
            "mean_abs_shift": float(np.mean(np.abs(oos["p_shrink"] - oos["p_cal"]))),
            "mean_w_model": float(oos["w_model"].mean()),
            "corr_gap_w": float(np.corrcoef(oos["gap"], oos["w_model"])[0, 1]) if len(oos) > 2 else None,
        }
        results["f3_canonical_flips"] = flips
        # ROI diagnostics on canonical OOS
        oos["p_select"] = oos["p_shrink"]
        roi_shr = roi_block(oos, (oos["p_shrink"] > oos["side_ask"]).to_numpy(),
                            seed=SEED + 1, price_col="side_ask")
        roi_cal = roi_block(oos, (oos["p_cal"] > oos["side_ask"]).to_numpy(),
                            seed=SEED + 2, price_col="side_ask")
        roi_all = roi_block(oos, np.ones(len(oos), dtype=bool), seed=SEED + 3, price_col="side_ask")
        results["f3_canonical_roi"] = {
            "shrink_edge_gt0": roi_shr, "p_cal_edge_gt0": roi_cal,
            "all_selected_legs_fee_adjusted": roi_all,
            "note": "diagnostic only: spread<=0.05 unverifiable on leg_grades panel; no EDGE claim",
        }
        pred_frames["f3_canonical"] = oos.copy()

    # ---------- B. extended expanding WF over all 15 real dates
    dates = sorted(real["et_date"].unique().tolist())
    ext_parts = []
    for i, d in enumerate(dates):
        tr = real[real["et_date"] < d].copy()
        te = real[real["et_date"] == d].copy()
        if len(tr) < MIN_TRAIN or len(te) == 0:
            continue
        params, predict = fit_lambda(tr, target_col="p_cal", gap_col="gap")
        ps, w = predict(te)
        te["p_shrink"] = ps
        te["w_model"] = w
        te["fold"] = i
        te["fold_name"] = "ext_expanding"
        ext_parts.append(te)
    ext = pd.concat(ext_parts, ignore_index=True) if ext_parts else pd.DataFrame()
    if len(ext):
        results["extended_wf_summary"] = eval_predictions(
            ext, ["p_shrink", "p_cal", "model_p", "side_ask"], "extended_expanding_oos")
        results["extended_wf_dates"] = sorted(ext["et_date"].unique().tolist())
        cells = []
        for metric in ("logloss", "brier"):
            for base in ("p_cal", "side_ask", "model_p"):
                st = metric_diff_stats(ext, "p_shrink", base, metric, seed=SEED + 4)
                cells.append({"name": f"extended_shrink_minus_{base}_{metric}",
                              "metric": metric, "baseline": base, "p": st["p_cons"], **st})
        results["extended_wf_diffs"] = cells
        all_cells.extend(cells)
        sel_cal = (ext["p_cal"] > ext["side_ask"]).to_numpy()
        sel_shr = (ext["p_shrink"] > ext["side_ask"]).to_numpy()
        results["extended_wf_flips"] = {
            "n_legs": int(len(ext)),
            "p_cal_positive_edge": int(sel_cal.sum()),
            "p_shrink_positive_edge": int(sel_shr.sum()),
            "flipped_positive_to_nonpositive": int((sel_cal & ~sel_shr).sum()),
            "flipped_nonpositive_to_positive": int((~sel_cal & sel_shr).sum()),
            "mean_abs_shift": float(np.mean(np.abs(ext["p_shrink"] - ext["p_cal"]))),
        }
        ext["p_select"] = ext["p_shrink"]
        results["extended_wf_roi"] = {
            "shrink_edge_gt0": roi_block(ext, sel_shr, seed=SEED + 5),
            "p_cal_edge_gt0": roi_block(ext, sel_cal, seed=SEED + 6),
            "all_selected_legs_fee_adjusted": roi_block(
                ext, np.ones(len(ext), dtype=bool), seed=SEED + 7),
        }
        pred_frames["extended"] = ext.copy()

    # ---------- C. historical NBA multi-season WF (f_z-derived model_p, real-vig ask)
    hist_cells = []
    hist_oos_parts = []
    hist_folds = [
        {"name": "hist_F1_train_2023-24_test_2024-25", "train": ["2023-24"], "test": ["2024-25"]},
        {"name": "hist_F2_train_2023-24_2024-25_test_2025-26", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
    ]
    hist_fold_meta = []
    for hf in hist_folds:
        tr = hist_nba[hist_nba["season"].isin(hf["train"])].copy()
        te = hist_nba[hist_nba["season"].isin(hf["test"])].copy()
        if len(tr) < MIN_TRAIN or len(te) == 0:
            hist_fold_meta.append({"name": hf["name"], "skipped": True})
            continue
        params, predict = fit_lambda(tr, target_col="model_p", gap_col="gap")
        ps, w = predict(te)
        te["p_shrink"] = ps
        te["w_model"] = w
        te["fold_name"] = hf["name"]
        hist_oos_parts.append(te)
        hist_fold_meta.append({"name": hf["name"], "train_n": int(len(tr)), "test_n": int(len(te)),
                               "train_dates": int(tr["et_date"].nunique()),
                               "test_dates": int(te["et_date"].nunique()),
                               "train_games": int(tr.groupby(["et_date", "game_id"]).ngroups),
                               "test_games": int(te.groupby(["et_date", "game_id"]).ngroups),
                               "params": params,
                               "test_mean_w_model": float(np.mean(w)),
                               "brier": {"p_shrink": brier(ps, te["y"]),
                                         "model_p": brier(te["model_p"], te["y"]),
                                         "ask": brier(te["ask"], te["y"]),
                                         "fair": brier(te["fair"], te["y"])},
                               "logloss": {"p_shrink": logloss(ps, te["y"]),
                                           "model_p": logloss(te["model_p"], te["y"]),
                                           "ask": logloss(te["ask"], te["y"]),
                                           "fair": logloss(te["fair"], te["y"])}})
    hist_oos = pd.concat(hist_oos_parts, ignore_index=True) if hist_oos_parts else pd.DataFrame()
    results["hist_nba_folds"] = hist_fold_meta
    if len(hist_oos):
        results["hist_nba_summary"] = eval_predictions(
            hist_oos, ["p_shrink", "model_p", "ask", "fair"], "hist_nba_oos")
        for metric in ("logloss", "brier"):
            for base in ("model_p", "ask", "fair"):
                st = metric_diff_stats(hist_oos, "p_shrink", base, metric, seed=SEED + 8)
                hist_cells.append({"name": f"hist_nba_shrink_minus_{base}_{metric}",
                                   "metric": metric, "baseline": base,
                                   "p": st["p_cons"], **st})
        results["hist_nba_diffs"] = hist_cells
        all_cells.extend(hist_cells)
        hist_oos["p_select"] = hist_oos["p_shrink"]
        results["hist_nba_roi"] = {
            "shrink_edge_gt0": roi_block(hist_oos, (hist_oos["p_shrink"] > hist_oos["ask"]).to_numpy(),
                                         seed=SEED + 9, price_col="ask"),
            "model_p_edge_gt0": roi_block(hist_oos, (hist_oos["model_p"] > hist_oos["ask"]).to_numpy(),
                                          seed=SEED + 10, price_col="ask"),
        }

    # ---------- C2. frozen transfer: train historical NBA 3 seasons -> test 2026-27 real selected NBA legs
    tr_all = hist_nba.copy()
    te_all = real_nba.copy()
    if len(tr_all) >= MIN_TRAIN and len(te_all) > 0:
        params_tr, predict_tr = fit_lambda(tr_all, target_col="model_p", gap_col="gap")
        ps, w = predict_tr(te_all)
        te_all["p_shrink"] = ps
        te_all["w_model"] = w
        te_all["fold_name"] = "transfer_hist_to_2026_27"
        results["transfer_hist_to_2026_27"] = {
            "params_frozen_from_hist": params_tr,
            "n_train": int(len(tr_all)), "n_test": int(len(te_all)),
            "test_dates": int(te_all["et_date"].nunique()),
            "summary": eval_predictions(te_all, ["p_shrink", "p_cal", "model_p", "side_ask"],
                                       "transfer_2026_27_nba"),
            "diffs": [],
        }
        for metric in ("logloss", "brier"):
            for base in ("p_cal", "side_ask", "model_p"):
                st = metric_diff_stats(te_all, "p_shrink", base, metric, seed=SEED + 12)
                cell = {"name": f"transfer2026_shrink_minus_{base}_{metric}",
                        "metric": metric, "baseline": base, "p": st["p_cons"], **st}
                results["transfer_hist_to_2026_27"]["diffs"].append(cell)
                all_cells.append(cell)
        sel_cal = (te_all["p_cal"] > te_all["side_ask"]).to_numpy()
        sel_shr = (te_all["p_shrink"] > te_all["side_ask"]).to_numpy()
        results["transfer_hist_to_2026_27"]["flips"] = {
            "n_legs": int(len(te_all)),
            "p_cal_positive_edge": int(sel_cal.sum()),
            "p_shrink_positive_edge": int(sel_shr.sum()),
            "flipped_positive_to_nonpositive": int((sel_cal & ~sel_shr).sum()),
            "flipped_nonpositive_to_positive": int((~sel_cal & sel_shr).sum()),
            "mean_abs_shift": float(np.mean(np.abs(te_all["p_shrink"] - te_all["p_cal"]))),
        }
        te_all["p_select"] = te_all["p_shrink"]
        results["transfer_hist_to_2026_27"]["roi"] = {
            "shrink_edge_gt0": roi_block(te_all, sel_shr, seed=SEED + 13),
            "all_selected_legs_fee_adjusted": roi_block(
                te_all, np.ones(len(te_all), dtype=bool), seed=SEED + 14),
        }
        pred_frames["transfer"] = te_all.copy()

    # ---------- D. NCAAB sensitivity (train 2024-25 -> test 2025-26)
    seasons_n = sorted(hist_ncaab["season"].unique().tolist())
    if len(seasons_n) >= 2:
        tr = hist_ncaab[hist_ncaab["season"] == seasons_n[0]].copy()
        te = hist_ncaab[hist_ncaab["season"] == seasons_n[-1]].copy()
        params_n, predict_n = fit_lambda(tr, target_col="model_p", gap_col="gap")
        ps, w = predict_n(te)
        te["p_shrink"] = ps
        te["w_model"] = w
        nc_cells = []
        for metric in ("logloss", "brier"):
            for base in ("model_p", "ask", "fair"):
                st = metric_diff_stats(te, "p_shrink", base, metric, seed=SEED + 15)
                nc_cells.append({"name": f"hist_ncaab_shrink_minus_{base}_{metric}",
                                 "metric": metric, "baseline": base, "p": st["p_cons"], **st})
        results["hist_ncaab_sensitivity"] = {
            "train_season": seasons_n[0], "test_season": seasons_n[-1],
            "train_n": int(len(tr)), "test_n": int(len(te)),
            "params": params_n,
            "test_mean_w_model": float(np.mean(w)),
            "summary": eval_predictions(te, ["p_shrink", "model_p", "ask", "fair"], "hist_ncaab_oos"),
            "diffs": nc_cells,
            "note": "NCAAB book_game_contract real-vig proxy; all candidate game lines (not selected tickets)",
        }
        all_cells.extend(nc_cells)

    # ---------- E. mandatory feature discovery
    feat_cells = []
    pbp_feats = ["pbp_starter_min_share_prior", "pbp_q1_share_prior",
                 "pbp_bench_pts_share_prior", "pbp_usage_disp_prior",
                 "pbp_pace_plays_prior", "pbp_stint_med_prior"]
    if "pbp_starter_min_share_prior" in real.columns:
        for feat in pbp_feats:
            res = feature_wf_test(real, feat, "model_p")
            if res is not None:
                res["family"] = "pbp_nba_real_panel"
                res["source_columns"] = prep_meta.get("pbp_features", {}).get("feature_defs", {}).get(feat)
                feat_cells.append(res)
    odds_feats = ["odds_vig_mean", "odds_n_books", "odds_line_sd", "odds_snapshot_hrs"]
    for feat in odds_feats:
        if feat in hist_nba.columns:
            res = feature_wf_season(hist_nba, feat, "model_p")
            res["family"] = "odds_hist_prop_lines_hist_nba"
            res["source_columns"] = prep_meta.get("hist_nba", {}).get("odds_feature_defs", {}).get(feat)
            feat_cells.append(res)
    results["feature_discovery"] = feat_cells
    for fc in feat_cells:
        all_cells.append({"name": "feature_" + fc["cell"], "metric": "brier+logloss_feature",
                          "family": fc.get("family"), "p": fc.get("p_cons", 1.0)})

    # ---------- F. multiple testing across declared family
    all_cells = bh_holm(all_cells)
    results["multiple_testing"] = {
        "n_cells": len(all_cells),
        "cells": all_cells,
    }

    # ---------- G. verdict
    def cell_by(name):
        for c in all_cells:
            if c.get("name") == name:
                return c
        return None

    prim_names = ["f3canonical_shrink_minus_p_cal_logloss", "f3canonical_shrink_minus_p_cal_brier"]
    prim = [cell_by(n) for n in prim_names]
    hist_prim = [cell_by("hist_nba_shrink_minus_model_p_logloss"),
                 cell_by("hist_nba_shrink_minus_model_p_brier")]
    cal_improved_f3 = all(c is not None and c.get("delta", 1) < 0 and c.get("sig_better")
                          and (c.get("bh_q") is not None and c["bh_q"] <= 0.05)
                          and (c.get("holm") is not None and c["holm"] <= 0.05) for c in prim)
    cal_improved_hist = all(c is not None and c.get("delta", 1) < 0 and c.get("sig_better")
                            and (c.get("bh_q") is not None and c["bh_q"] <= 0.05)
                            and (c.get("holm") is not None and c["holm"] <= 0.05) for c in hist_prim)
    beats_ask_f3 = all(
        (cell_by(f"f3canonical_shrink_minus_side_ask_{m}") or {}).get("sig_better") for m in ("logloss", "brier"))
    # fold direction consistency
    fold_dirs = []
    for fm in fold_meta:
        if "logloss" in fm:
            fold_dirs.append(bool(fm["logloss"]["p_shrink"] < fm["logloss"]["p_cal"]))
    consistent = (len(fold_dirs) > 0 and all(fold_dirs))
    # ROI gate candidates
    roi_cells = []
    if len(oos):
        r = results["f3_canonical_roi"]["shrink_edge_gt0"]
        roi_cells.append(("f3_shrink_edge_gt0", r))
        r2 = results["f3_canonical_roi"]["p_cal_edge_gt0"]
        roi_cells.append(("f3_p_cal_edge_gt0", r2))
    edge_possible = False
    for nm, r in roi_cells:
        if r.get("roi") is not None and r["roi"] > 0 and r.get("ci_date")[0] is not None \
                and r["ci_date"][0] > 0 and r["ci_game"][0] is not None and r["ci_game"][0] > 0 \
                and r["n_selected"] >= 50 and r["dates_selected"] >= 15:
            edge_possible = True
    edge = bool(edge_possible and cal_improved_f3 and beats_ask_f3
                and results["guardrails"]["b1_market_close_available"]
                and results["guardrails"]["spread_verifiable_on_selected_panel"])
    deployable = bool(cal_improved_f3 and cal_improved_hist and consistent and not edge)
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    elif len(oos) >= 50 and len(hist_oos) >= 50:
        verdict = "NO EDGE"
    else:
        verdict = "INCONCLUSIVE"
    results["gate"] = {
        "cal_improved_f3_primary": bool(cal_improved_f3),
        "cal_improved_hist_nba": bool(cal_improved_hist),
        "beats_ask_f3_both_metrics": bool(beats_ask_f3),
        "fold_direction_consistent": bool(consistent),
        "fold_direction_list": fold_dirs,
        "roi_edge_possible": bool(edge_possible),
        "edge": edge, "deployable_fix": deployable, "verdict": verdict,
        "reasons": {
            "b1_market_close_unavailable": True,
            "kalshi_mid_unavailable": True,
            "spread_le_005_unverifiable": True,
            "maker_fill_simulator_run": False,
            "maker_note": "no maker-priced claim made; raw shadow_quotes.db not used",
        },
    }
    results["verdict"] = verdict
    (OUT_DIR / "fbq974_results.json").write_text(json.dumps(jclean(results), indent=1))
    # save compact predictions (kept only if DEPLOYABLE FIX or EDGE per brief; deletion handled by driver)
    if len(pred_frames.get("f3_canonical", [])) > 0:
        po = pred_frames["f3_canonical"]
        cols = ["et_date", "game_id", "sport", "series", "ticker", "side", "fold", "fold_name",
                "model_p", "p_cal", "side_ask", "p_shrink", "w_model", "gap", "y"]
        po[cols].to_csv(OUT_DIR / "fbq974_preds.csv", index=False)
    print(json.dumps(jclean({
        "verdict": verdict,
        "f3_canonical_n": int(len(oos)),
        "f3_canonical_diffs": [
            {"name": c["name"], "delta": c.get("delta"), "ci_date": c.get("ci_date"),
             "ci_game": c.get("ci_game"), "bh_q": c.get("bh_q"), "holm": c.get("holm")}
            for c in results.get("f3_canonical_diffs", [])],
        "hist_nba_diffs": [
            {"name": c["name"], "delta": c.get("delta"), "ci_date": c.get("ci_date"),
             "ci_game": c.get("ci_game"), "bh_q": c.get("bh_q"), "holm": c.get("holm")}
            for c in results.get("hist_nba_diffs", [])],
        "gate": results["gate"],
    }), indent=1))


def do_finalize():
    """Build final JSON and Markdown report from results JSON + prep meta."""
    res = json.loads((OUT_DIR / "fbq974_results.json").read_text())
    prep = res.get("prep_meta", {})
    if not prep:
        for pm in (IN_DIR / "prep_meta.json", WORK / "prep_meta.json"):
            if pm.exists():
                prep = json.loads(pm.read_text())
                break
    L = []
    A = L.append
    verdict = res.get("verdict", "INCONCLUSIVE")
    A(f"# FBQ-974: Gap-dependent shrinkage toward market on real selected Kalshi legs")
    A("")
    A(f"Generated: {res.get('generated_utc')}. Research only; no bets, no trading APIs, no live changes, no SQLite writes.")
    A("")
    A("## Verdict and strongest counterargument")
    A("")
    A(f"- **Verdict: {verdict}** (EDGE=False, DEPLOYABLE_FIX={res['gate']['deployable_fix']}). Confidence: moderate-low.")
    A("- **Strongest counterargument first:** the market already prices the model gap; the recorded real selected legs sit at high asks (mean ~0.87) where p_cal is already ~equal to the ask, so any residual shrinkage gain on log-loss may be a tiny in-sample-style recalibration that does not beat fees, spread and selection costs on ROI. The Dec-2026 selected-leg panel also has only 15 ET dates and no recorded bid/spread, so the strict EDGE gate cannot be certified.")
    A("")
    g = res["gate"]
    A(f"- Primary calibration gate (canonical Design B, shrink vs p_cal): passed={g['cal_improved_f3_primary']} (log-loss and Brier, date+game clustered CI upper < 0, BH/Holm <= 0.05).")
    A(f"- Historical NBA multi-season gate (shrink vs model_p): passed={g['cal_improved_hist_nba']}.")
    A(f"- Beats side_ask on both Brier and log-loss in F3 canonical: {g['beats_ask_f3_both_metrics']}.")
    A(f"- Fold direction consistency: {g['fold_direction_consistent']} ({g['fold_direction_list']}).")
    A(f"- ROI/EDGE gate: edge_possible={g['roi_edge_possible']}, EDGE={g['edge']}. B1_market_close and Kalshi mid closing benchmarks unavailable; spread<=0.05 unverifiable on the recorded panel; no maker-ROI claim (no maker_fill_simulator run).")
    A("")
    A("## Data, coverage and guardrails")
    A("")
    rp = prep.get("real_panel", {})
    hn = prep.get("hist_nba", {})
    nc = prep.get("hist_ncaab", {})
    pb = prep.get("pbp_features", {})
    A(f"- **Real selected-leg panel** (`data/real_kalshi_combos.jsonl`, row_type=leg_grades, deduped across supersedes/corrects/regrade chains): {rp.get('panel_rows')} graded legs, {rp.get('et_dates')} ET dates ({rp.get('date_min')}..{rp.get('date_max')}), {rp.get('unique_tickers')} unique tickers, {rp.get('unique_tickets')} unique tickets, {rp.get('placed_at_linked_rows')} rows linked to a placement timestamp. ET date parsed from Kalshi event ticker date code; 2026-11-28/29 excluded; void/unfinalized/DNP excluded. Rows carry recorded real Kalshi `side_ask`, `model_p`, `p_cal` and graded outcome.")
    A(f"- **Historical NBA multi-season panel** (`research/freebuff_runs/fs_parlay_legs.parquet`, NBA consensus_main, real-vig ask > fair, spread |ask-fair|<=0.05, one side per date/gid/player_key/market by larger model-minus-fair gap): {hn.get('rows')} rows, seasons {hn.get('seasons')}, {hn.get('et_dates')} ET dates, {hn.get('games')} games. model_p = norm.cdf(f_z) / 1-norm.cdf(f_z) per FBQ-952 because f_p_model is null for historical NBA. translated_main_fair used=0.")
    A(f"- **Historical NCAAB sensitivity** (book_game_contract real-vig proxy): {nc.get('rows')} rows, seasons {nc.get('seasons')} (all candidate game lines, not selected tickets).")
    A(f"- **PBP feature source** (`research/feature_mart/pbp/`): NBA box {pb.get('pbp_box_rows_played')} played player-games over dates {pb.get('pbp_game_dates')}; matched {pb.get('matched_real_nba_rows')} real selected NBA legs on {pb.get('matched_dates')}.")
    A("- **Guardrails:** zero-vig translated_main_fair not used; exact ceil taker fee = ceil(0.07*p*(1-p)*100)/100; ET dates from ticker/et_date columns; no Nov 28-29 fitting; same-game products not used as SGP ROI; no maker-ROI claim; odds_hist.db only verified read-only schema (events, prop_lines) and only the verified feature_mart parquet copies were read.")
    A("")
    A("## Method")
    A("")
    A("- **Primary test (preregistered):** canonical FBQ-911 Design B rolling-origin folds on the real selected-leg panel. Shrinkage model: g=|model_p - side_ask|, w(g)=sigmoid(a_sport + b*(g - train_mean_gap)), p_shrink = sigmoid(logit(ask) + w*(logit(p_cal) - logit(ask))). Parameters fitted by log-loss on each fold's earlier ET dates only. Compared with p_cal (primary), side_ask and model_p on Brier and log-loss with ET-date- and game-clustered 95% bootstrap CIs (2000 resamples).")
    A("- **Extended sensitivity:** expanding walk-forward over all 15 usable Dec-2026 dates (train strictly earlier dates, min 200 rows).")
    A("- **Historical folds:** NBA F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; frozen transfer fold train all 3 historical seasons -> test 2026-27 real selected NBA legs; NCAAB one fold train 2024-25 -> test 2025-26.")
    A("- **Multiple testing:** BH and Holm across all declared calibration cells plus all feature-discovery cells.")
    A("")
    A("### F3 canonical Design B folds")
    A("")
    A("| fold | train dates | test dates | train n | test n | b | mean w_model | p_cal logloss | shrink logloss | side_ask logloss |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for fm in res.get("f3_canonical_folds", []):
        if fm.get("skipped"):
            A(f"| {fm.get('fold')} | skipped | | {fm.get('train_n')} | {fm.get('test_n')} | | | | | |")
            continue
        A(f"| {fm.get('fold')} | {fm.get('train_start')}..{fm.get('train_end')} | {fm.get('test_start')}..{fm.get('test_end')} | {fm.get('train_n')} | {fm.get('test_n')} | {fm['params']['b']:.3f} | {fm.get('test_mean_w_model'):.3f} | {fm['logloss']['p_cal']:.4f} | {fm['logloss']['p_shrink']:.4f} | {fm['logloss']['side_ask']:.4f} |")
    A("")
    if "f3_canonical_summary" in res:
        A("### Canonical OOS calibration summary")
        A("")
        s = res["f3_canonical_summary"]
        A(f"n={s['n']}, dates={s['dates']}, games={s['games']}, hit={s['hit']:.4f}")
        A("")
        A("| model | mean p | Brier | logloss | ECE |")
        A("|---|---:|---:|---:|---:|")
        for c, v in s["models"].items():
            A(f"| {c} | {v['mean_p']:.4f} | {v['brier']:.5f} | {v['logloss']:.5f} | {v['ece']:.4f} |")
        A("")
        A("### Canonical OOS paired differences (shrink minus baseline)")
        A("")
        A("| contrast | n | delta | date CI | game CI | BH q | Holm |")
        A("|---|---:|---:|---|---|---:|---:|")
        for c in res.get("f3_canonical_diffs", []):
            A(f"| {c['name']} | {c['n']} | {c['delta']:+.5f} | [{c['ci_date'][0]:+.5f}, {c['ci_date'][1]:+.5f}] | [{c['ci_game'][0]:+.5f}, {c['ci_game'][1]:+.5f}] | {c.get('bh_q')} | {c.get('holm')} |")
        A("")
        fl = res.get("f3_canonical_flips", {})
        A(f"- **Selection flips (canonical OOS):** {fl.get('n_oos_legs')} legs; p_cal positive-edge={fl.get('p_cal_positive_edge')}; shrink positive-edge={fl.get('p_shrink_positive_edge')}; flipped positive->nonpositive={fl.get('flipped_positive_to_nonpositive')}; flipped nonpositive->positive={fl.get('flipped_nonpositive_to_positive')}; mean |shift|={fl.get('mean_abs_shift'):.4f}; mean w={fl.get('mean_w_model'):.3f}; corr(gap,w)={fl.get('corr_gap_w')}.")
    if "extended_wf_summary" in res:
        A("")
        A("### Extended 15-date expanding WF (sensitivity)")
        A("")
        s = res["extended_wf_summary"]
        A(f"n={s['n']}, dates={s['dates']}, games={s['games']}, hit={s['hit']:.4f}")
        A("")
        A("| model | mean p | Brier | logloss | ECE |")
        A("|---|---:|---:|---:|---:|")
        for c, v in s["models"].items():
            A(f"| {c} | {v['mean_p']:.4f} | {v['brier']:.5f} | {v['logloss']:.5f} | {v['ece']:.4f} |")
        A("")
        A("| contrast | n | delta | date CI | game CI | BH q | Holm |")
        A("|---|---:|---:|---|---|---:|---:|")
        for c in res.get("extended_wf_diffs", []):
            A(f"| {c['name']} | {c['n']} | {c['delta']:+.5f} | [{c['ci_date'][0]:+.5f}, {c['ci_date'][1]:+.5f}] | [{c['ci_game'][0]:+.5f}, {c['ci_game'][1]:+.5f}] | {c.get('bh_q')} | {c.get('holm')} |")
        exf = res.get("extended_wf_flips", {})
        A("")
        A(f"- **Selection flips (extended 15 dates):** {exf.get('n_legs')} legs; p_cal positive-edge={exf.get('p_cal_positive_edge')}; shrink positive-edge={exf.get('p_shrink_positive_edge')}; flipped positive->nonpositive={exf.get('flipped_positive_to_nonpositive')}; flipped nonpositive->positive={exf.get('flipped_nonpositive_to_positive')}; mean |shift|={exf.get('mean_abs_shift'):.4f}.")
        A("")
        A("### Fee-adjusted ROI diagnostics at real asks (diagnostic only; spread<=0.05 unverifiable)")
        A("")
        A("| set | selection | n | dates | ROI | date CI | game CI | placebo ROI | diff CI(date) |")
        A("|---|---|---:|---:|---:|---|---|---:|---|")
        for tag, block in [("canonical", res.get("f3_canonical_roi", {})),
                           ("extended", res.get("extended_wf_roi", {}))]:
            for key in ("shrink_edge_gt0", "p_cal_edge_gt0", "all_selected_legs_fee_adjusted"):
                r = block.get(key)
                if not r:
                    continue
                if r.get("roi") is None:
                    A(f"| {tag} | {key} | {r['n_selected']} | {r['dates_selected']} | no selections | | | | |")
                else:
                    A(f"| {tag} | {key} | {r['n_selected']} | {r['dates_selected']} | {r['roi']:+.4f} | [{r['ci_date'][0]:+.4f}, {r['ci_date'][1]:+.4f}] | [{r['ci_game'][0]:+.4f}, {r['ci_game'][1]:+.4f}] | {r.get('placebo_roi') if r.get('placebo_roi') is None else round(r['placebo_roi'],4)} | {r.get('diff_ci_date')} |")
    if "hist_nba_folds" in res:
        A("")
        A("## Historical NBA multi-season walk-forward")
        A("")
        A("| fold | train n | test n | test dates | test games | b | mean w_model | model_p logloss | shrink logloss | ask logloss |")
        A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for fm in res.get("hist_nba_folds", []):
            if fm.get("skipped"):
                continue
            A(f"| {fm['name']} | {fm['train_n']} | {fm['test_n']} | {fm['test_dates']} | {fm['test_games']} | {fm['params']['b']:.3f} | {fm['test_mean_w_model']:.3f} | {fm['logloss']['model_p']:.5f} | {fm['logloss']['p_shrink']:.5f} | {fm['logloss']['ask']:.5f} |")
        A("")
        if "hist_nba_summary" in res:
            s = res["hist_nba_summary"]
            A(f"Pooled OOS: n={s['n']}, dates={s['dates']}, games={s['games']}, hit={s['hit']:.4f}")
            A("")
            A("| model | mean p | Brier | logloss | ECE |")
            A("|---|---:|---:|---:|---:|")
            for c, v in s["models"].items():
                A(f"| {c} | {v['mean_p']:.4f} | {v['brier']:.5f} | {v['logloss']:.5f} | {v['ece']:.4f} |")
            A("")
            A("| contrast | n | delta | date CI | game CI | BH q | Holm |")
            A("|---|---:|---:|---|---|---:|---:|")
            for c in res.get("hist_nba_diffs", []):
                A(f"| {c['name']} | {c['n']} | {c['delta']:+.5f} | [{c['ci_date'][0]:+.5f}, {c['ci_date'][1]:+.5f}] | [{c['ci_game'][0]:+.5f}, {c['ci_game'][1]:+.5f}] | {c.get('bh_q')} | {c.get('holm')} |")
        if "transfer_hist_to_2026_27" in res:
            tr = res["transfer_hist_to_2026_27"]
            A("")
            A("### Frozen historical -> 2026-27 real selected NBA legs transfer")
            A("")
            A(f"train n={tr['n_train']}, test n={tr['n_test']}, test dates={tr['test_dates']}, params a={tr['params_frozen_from_hist']['a_pool']:.3f}, b={tr['params_frozen_from_hist']['b']:.3f}")
            A("")
            A("| contrast | n | delta | date CI | game CI | BH q | Holm |")
            A("|---|---:|---:|---|---|---:|---:|")
            for c in tr.get("diffs", []):
                A(f"| {c['name']} | {c['n']} | {c['delta']:+.5f} | [{c['ci_date'][0]:+.5f}, {c['ci_date'][1]:+.5f}] | [{c['ci_game'][0]:+.5f}, {c['ci_game'][1]:+.5f}] | {c.get('bh_q')} | {c.get('holm')} |")
            fl = tr.get("flips", {})
            A("")
            A(f"Flips: p_cal positive={fl.get('p_cal_positive_edge')}, shrink positive={fl.get('p_shrink_positive_edge')}, positive->nonpositive={fl.get('flipped_positive_to_nonpositive')}; mean |shift|={fl.get('mean_abs_shift', float('nan')):.4f}.")
            roi = tr.get("roi", {}).get("shrink_edge_gt0", {})
            A(f"ROI shrink edge>0: n={roi.get('n_selected')}, dates={roi.get('dates_selected')}, roi={roi.get('roi')}.")
    if "hist_ncaab_sensitivity" in res:
        sn = res["hist_ncaab_sensitivity"]
        A("")
        A("## Historical NCAAB sensitivity (real-vig proxy, all candidate lines)")
        A("")
        A(f"train {sn['train_season']} n={sn['train_n']} -> test {sn['test_season']} n={sn['test_n']}; b={sn['params']['b']:.3f}; mean w={sn['test_mean_w_model']:.3f}")
        A("")
        A("| contrast | n | delta | date CI | game CI | BH q | Holm |")
        A("|---|---:|---:|---|---|---:|---:|")
        for c in sn.get("diffs", []):
            A(f"| {c['name']} | {c['n']} | {c['delta']:+.5f} | [{c['ci_date'][0]:+.5f}, {c['ci_date'][1]:+.5f}] | [{c['ci_game'][0]:+.5f}, {c['ci_game'][1]:+.5f}] | {c.get('bh_q')} | {c.get('holm')} |")
    A("")
    A("## Mandatory autonomous feature discovery")
    A("")
    A("All candidates invented from local PBP (`research/feature_mart/pbp/`) and locally verified feature_mart copies of read-only odds_hist.db tables; each WF-tested OOS and included in BH/Holm.")
    A("")
    fm_map = {c.get("name"): c for c in res.get("multiple_testing", {}).get("cells", [])}
    A("| candidate | family | status | n | dates | Brier delta | logloss delta | p_cons | BH q | Holm |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for fc in res.get("feature_discovery", []):
        mc = fm_map.get("feature_" + fc["cell"], {})
        if fc.get("status") == "tested":
            A(f"| {fc['cell']} | {fc.get('family')} | tested | {fc['n']} | {fc.get('dates')} | {fc['brier_delta']:+.5f} | {fc['logloss_delta']:+.5f} | {fc.get('p_cons'):.4f} | {mc.get('bh_q')} | {mc.get('holm')} |")
        else:
            A(f"| {fc['cell']} | {fc.get('family')} | {fc.get('status')} | {fc.get('n')} | {fc.get('dates', '')} | | | | | |")
    A("")
    A("Feature cells in BH/Holm family:")
    for fc in res.get("feature_discovery", []):
        c = fm_map.get("feature_" + fc["cell"])
        if c and fc.get("status") == "tested":
            A(f"- {fc['cell']}: p_cons={c.get('p'):.4f}, BH q={c.get('bh_q')}, Holm={c.get('holm')}")
    A("")
    A("Source columns recorded in metrics JSON under `prep_meta.pbp_features.feature_defs` and `prep_meta.hist_nba.odds_feature_defs`.")
    A("")
    A("## Pass/fail gate and conclusion")
    A("")
    A(f"- **Multiplicity:** {res.get('multiple_testing', {}).get('n_cells')} cells in BH/Holm family.")
    A(f"- **Verdict:** **{verdict}**. EDGE requires positive fee-adjusted ROI with both clustered CI lower bounds > 0, BH/Holm <= 0.05, n >= 50 over >= 15 ET dates, consistent fold direction, beats B1_market_close and Kalshi mid, price-matched placebo, and verifiable spread<=0.05. B1_market_close/Kalshi mid and spread are unavailable on this real selected-leg panel, so no EDGE can be certified from this data.")
    if verdict == "DEPLOYABLE FIX":
        A("- **Next steps (2 branches):** (1) add B1_market_close/Kalshi mid closing benchmarks and bid/spread capture to the selected-leg log to test the full EDGE gate; (2) test the lambda(gap) shrinkage with a per-sport slope and a differentiated threshold in the live paper selector on forward dates.")
    else:
        A("- **Why no edge:** see the fold tables above; the primary log-loss/Brier gains do not clear both clustered CIs plus BH/Holm and/or do not beat the ask.")
        A("- **Next branches (2):** (1) capture bid/spread and closing mid for real selected legs to verify the spread<=0.05 gate and test against B1_market_close; (2) test an explicit selection-threshold variant (only take legs with positive shrunk edge above fee) on forward dates.")
    A("")
    A("## Artifacts")
    A("")
    A("- Script: `research/freebuff_runs/fbq974_ml_gap_dependent_shrinkage_on_real_selected_legs.py` (prep/run/finalize modes)")
    A("- Metrics JSON: `research/freebuff_runs/fbq974_ml_gap_dependent_shrinkage_on_real_selected_legs.json`")
    A("- Preregistration: `research/freebuff_runs/fbq974_preregistration.json`")
    A("- OOS predictions kept only if EDGE or DEPLOYABLE FIX (per brief); otherwise deleted.")
    A("- Compact panels under `research/freebuff_runs/fbq974_work/inputs/`.")
    md = "\n".join(L) + "\n"
    (OUT_DIR / "fbq974_report.md").write_text(md)
    metrics = dict(res)
    metrics["artifacts"] = {
        "report": "research/freebuff_runs/fbq974_ml_gap_dependent_shrinkage_on_real_selected_legs.md",
        "metrics": "research/freebuff_runs/fbq974_ml_gap_dependent_shrinkage_on_real_selected_legs.json",
        "script": "research/freebuff_runs/fbq974_ml_gap_dependent_shrinkage_on_real_selected_legs.py",
        "preregistration": "research/freebuff_runs/fbq974_preregistration.json",
    }
    (OUT_DIR / "fbq974_report.json").write_text(json.dumps(jclean(metrics), indent=1))
    print("wrote", OUT_DIR / "fbq974_report.md", OUT_DIR / "fbq974_report.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--finalize", action="store_true")
    args = ap.parse_args()
    if args.prep:
        do_prep()
    if args.run:
        run_analysis()
    if args.finalize:
        do_finalize()


if __name__ == "__main__":
    main()
